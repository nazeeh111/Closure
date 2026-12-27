"""Validated observation plans and idempotent, append-only, local campaign storage."""

from __future__ import annotations

import json
import math
import re
import sqlite3
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from .geometry import CARRIERS, Site
from .inputs import stamp, utc
from .radio import Reading

FORMAT = "closure/1"
APP_ID = 0x434C4F53
STATUS = {
    "ok",
    "gap",
    "weak",
    "split",
    "edge",
    "clipped",
    "silent",
    "frozen",
    "leakage",
    "timing",
    "unlocked",
}


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def decode(body):
    def unique(items):
        if len(dict(items)) != len(items):
            raise ValueError("duplicate JSON key")
        return dict(items)

    return json.loads(body, object_pairs_hook=unique)


def exact(obj, fields):
    if type(obj) is not dict or set(obj) != set(fields.split()):
        raise ValueError("wrong fields, expected " + fields)


def number(value, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError(f"number outside [{lo},{hi}]")


def name(s):
    if type(s) is not str or not re.fullmatch("[A-Za-z0-9_-]{1,48}", s):
        raise ValueError("use a short alphanumeric label with optional hyphens or underscores")


def integer(n, lo, hi):
    if type(n) is not int or not lo <= n <= hi:
        raise ValueError(f"integer outside [{lo},{hi}]")


class Plan:
    """A finite, immutable-in-use UTC schedule. Unknown keys are not extensions."""

    def __init__(self, obj):
        exact(obj, "format id start_utc seconds epochs origin paths search")
        if obj["format"] != FORMAT:
            raise ValueError("unsupported plan version")
        obj = deepcopy(obj)
        name(obj["id"])
        self.start = utc(obj["start_utc"])
        self.seconds = obj["seconds"]
        self.epochs = obj["epochs"]
        integer(self.seconds, 10, 300)
        integer(self.epochs, 1, 10080)
        self.stop = self.start + self.epochs * self.seconds
        if self.start % self.seconds:
            raise ValueError("start must align to the UTC grid")
        self.origin = Site.grid(obj["origin"])
        self.paths = obj["paths"]
        if type(self.paths) is not dict or not 1 <= len(self.paths) <= 256:
            raise ValueError("need 1 to 256 paths")
        seen = set()
        grids = {}
        clocks = {}
        for k, p in self.paths.items():
            name(k)
            exact(p, "station grid clock error beacon carrier_hz port floor_hz delay_s gain")
            sta, clock, tx, hz, port = (
                p[k] for k in ("station", "clock", "beacon", "carrier_hz", "port")
            )
            name(sta)
            name(clock)
            Site.grid(p["grid"])
            if grids.setdefault(sta, p["grid"]) != p["grid"]:
                raise ValueError("one location per station")
            if (
                p["error"] not in ("fractional", "affine")
                or clocks.setdefault((sta, clock), p["error"]) != p["error"]
            ):
                raise ValueError("one error model per clock")
            integer(hz, 100_000, 30_000_000)
            if tx != "REF" and hz not in CARRIERS.get(tx, ()):
                raise ValueError("unknown beacon or carrier")
            if port not in ("I", "+", "-") or (tx == "REF" and port != "I"):
                raise ValueError("invalid port")
            number(p["floor_hz"], 0.000001, 5)
            number(p["delay_s"], -3600, 3600)
            number(p["gain"], 0, 10)
            if (tx == "REF") != (p["gain"] == 0):
                raise ValueError("only a local pilot can have zero sky response")
            key = (sta, clock, tx, hz, port)
            if key in seen:
                raise ValueError("duplicate receiver input")
            seen.add(key)
        self.search = obj["search"]
        exact(self.search, "period_min speed_m_s azimuth_deg height_km hops")
        for k, lo, hi in [
            ("period_min", 4 * self.seconds / 60, 480),
            ("speed_m_s", 30, 3000),
            ("azimuth_deg", 0, 359.9999),
            ("height_km", 80, 600),
            ("hops", 1, 4),
        ]:
            v = self.search[k]
            if type(v) is not list or not 1 <= len(v) <= 128:
                raise ValueError("invalid search grid")
            for x in v:
                (integer if k == "hops" else number)(x, lo, hi)
            if len(set(v)) != len(v):
                raise ValueError("duplicate candidate")
        if math.prod(len(v) for v in self.search.values()) > 20000:
            raise ValueError("search grid too large")
        self._obj = obj
        self.digest = sha256(encode(obj).encode()).hexdigest()

    @property
    def obj(self):
        """A draft the operator can edit without changing this plan's digest or roster."""
        return deepcopy(self._obj)

    @classmethod
    def load(cls, path):
        return cls(decode(Path(path).read_text()))

    def packet(self, key, t, r: Reading, timing_s):
        if timing_s > self.seconds * 0.1:
            r = Reading(None, None, "timing")
        row = {
            "format": FORMAT,
            "plan": self.digest,
            "path": key,
            "utc": stamp(t),
            "time_error_s": timing_s,
            **asdict(r),
        }
        self.validate(row)
        return row

    def validate(self, row):
        exact(row, "format plan path utc hz sigma_hz status snr_db rival_hz time_error_s")
        if row["format"] != FORMAT or row["plan"] != self.digest or row["path"] not in self.paths:
            raise ValueError("wrong campaign or path")
        t = utc(row["utc"])
        if (
            stamp(t) != row["utc"]
            or not self.start <= t < self.stop
            or (t - self.start) % self.seconds
        ):
            raise ValueError("timestamp outside scheduled epoch")
        number(row["time_error_s"], 0, 86400)
        if row["status"] not in STATUS:
            raise ValueError("unknown status")
        if row["status"] == "ok":
            number(row["hz"], -10, 10)
            number(row["sigma_hz"], 1e-9, 10)
            if row["time_error_s"] > self.seconds * 0.1:
                raise ValueError("time uncertainty exceeds 10 percent of cadence")
        elif row["hz"] is not None or row["sigma_hz"] is not None:
            raise ValueError("failed frame must withhold measurement")
        if row["snr_db"] is not None:
            number(row["snr_db"], -500, 500)
        if row["rival_hz"] is not None:
            number(row["rival_hz"], -10, 10)
        return t


@contextmanager
def database(path, plan, *, create=False):
    """Reject unrelated or future databases before applying any schema or data writes."""
    file = Path(path).resolve()
    if not file.exists() and not create:
        raise ValueError("campaign database does not exist")
    conn = sqlite3.connect(
        file.as_uri() + ("?mode=rwc" if create else "?mode=ro"), uri=True, timeout=10
    )
    try:
        conn.execute("BEGIN IMMEDIATE" if create else "BEGIN")
        app = conn.execute("PRAGMA application_id").fetchone()[0]
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        tables = {row[0] for row in conn.execute("select name from sqlite_master")}
        if not tables and not app and not version and create:
            conn.execute(f"PRAGMA application_id={APP_ID}")
            conn.execute("PRAGMA user_version=1")
            conn.execute("CREATE TABLE config(digest TEXT NOT NULL)")
            conn.execute("INSERT INTO config VALUES (?)", (plan.digest,))
            conn.execute(
                "CREATE TABLE observations(utc INTEGER, path TEXT, body TEXT NOT NULL, PRIMARY KEY(utc,path)) WITHOUT ROWID"
            )
        elif app != APP_ID or version != 1 or tables != {"config", "observations"}:
            raise ValueError("foreign or unsupported database")
        if conn.execute("SELECT digest FROM config").fetchall() != [(plan.digest,)]:
            raise ValueError("campaign digest mismatch")
        yield conn
        conn.commit()
    finally:
        conn.close()


def collect(path, plan, rows):
    batch = []
    for row in rows:
        t = plan.validate(row)
        batch.append((t, row["path"], encode(row)))
    if not batch:
        raise ValueError("no packets")
    n = 0
    with database(path, plan, create=True) as db:
        for t, k, body in batch:
            old = db.execute(
                "SELECT body FROM observations WHERE utc=? AND path=?", (t, k)
            ).fetchone()
            if old is None:
                db.execute("INSERT INTO observations VALUES(?,?,?)", (t, k, body))
                n += 1
            elif old[0] != body:
                raise ValueError(f"conflicting packet for {k} at {stamp(t)}")
        total = db.execute("SELECT count(*) FROM observations").fetchone()[0]
    return {"added": n, "duplicates": len(batch) - n, "total": total, "plan": plan.digest}


def read(path, plan, *, keys=None, start=None, stop=None):
    """Restrict station and UTC ranges in SQLite, before deserializing packets."""
    keys = tuple(plan.paths if keys is None else keys)
    if not keys or not set(keys) <= plan.paths.keys():
        raise ValueError("invalid selected paths")
    lower = plan.start if start is None else start
    upper = plan.stop if stop is None else stop
    placeholders = ",".join("?" for _ in keys)
    statement = (
        "SELECT utc,path,body FROM observations WHERE utc>=? AND utc<? "
        f"AND path IN ({placeholders}) ORDER BY utc,path"
    )
    with database(path, plan) as db:
        for t, k, body in db.execute(statement, (lower, upper, *keys)):
            row = decode(body)
            if plan.validate(row) != t or row["path"] != k:
                raise ValueError("invalid stored packet")
            yield row
