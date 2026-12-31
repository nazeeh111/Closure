"""Reproducible one-station issue and reveal for new, partially observed sweeps."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from . import ionogram, trace_budget, trace_io, trace_panel, trace_time
from . import trace_forecast as tf

PLAN = "closure-ionogram-issue/1"
SCORE = "closure-ionogram-score/1"
LABEL = {-1: "decrease", 0: "unresolved", 1: "increase"}


def canonical(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def keep(path, body):
    """Create once or verify an identical earlier product."""
    out = Path(path)
    if out.exists():
        if not out.is_file() or out.stat().st_size != len(body) or out.read_bytes() != body:
            raise ValueError(f"{out.name} exists with different data. Choose another output")
        return False
    with out.open("xb") as stream:
        stream.write(body)
    return True


def _window(records, start, days):
    def assigned(t):
        at = t.replace(minute=0, second=0, microsecond=0)
        j = round((t - at).total_seconds() / 900)
        slot = at + timedelta(seconds=900 * j)
        return slot.date() if abs((slot - t).total_seconds()) <= tf.OFFSET else None

    eligible = [day for t in records if (day := assigned(t)) is not None]
    if not eligible:
        raise ValueError("no scans within three minutes of a UTC quarter hour")
    first = min(eligible) if start is None else date.fromisoformat(start)
    n = (max(eligible) - first).days + 1 if days is None else days
    if type(n) is not int or not 1 <= n <= 32:
        raise ValueError("choose 1 to 32 UTC days with --start and --days")
    if not tf.grid(records, first, n):
        raise ValueError("no scans within three minutes of a UTC quarter hour in this window")
    return first, n


def issue(source, *, start=None, days=None, split=False, polarization="O"):
    """Freeze the schedule, all decisions including abstentions and source byte identity."""
    if type(split) is not bool:
        raise ValueError("split must be true or false")
    site, records = source.read("signs", polarization)
    first, n = _window(records, start, days)
    decisions = tf.issue(records, first, n)
    return {
        "schema": PLAN,
        "station": site,
        "start": first.isoformat(),
        "days": n,
        "polarization": polarization,
        "source": source.identity(),
        "split": split,
        "decisions": decisions,
    }


def _load(plan, sha256):
    if sha256 is not None and (
        not re.fullmatch("[0-9a-fA-F]{64}", sha256) or digest(plan) != sha256.lower()
    ):
        raise ValueError("forecast digest differs from the expected SHA-256")
    if len(plan) > 16 * 1024**2:
        raise ValueError("forecast file too large")
    try:
        info = json.loads(plan)
    except (ValueError, RecursionError) as err:
        raise ValueError("invalid forecast JSON") from err
    if not isinstance(info, dict) or info.get("schema") != PLAN:
        raise ValueError("use the forecast JSON made by closure ionogram --predict")
    return info


def verify(source, plan, sha256=None):
    info = _load(plan, sha256)
    if info.get("source") != source.identity():
        raise ValueError("forecast source changed. Use the original sign file or directory")
    regenerated = issue(
        source,
        start=info.get("start"),
        days=info.get("days"),
        split=info.get("split"),
        polarization=info.get("polarization"),
    )
    if canonical(regenerated) != plan:
        raise ValueError("saved forecasts do not match the original sign pass")
    return regenerated


def _align(records, forecast, first, n):
    """Exact source timestamp where specified. Use the registered grid for future-only slots."""
    nearest = tf.grid(records, first, n)
    used = {}
    mismatch = []
    for row in forecast:
        j = row["slot"]
        if row["read_utc"]:
            required = ionogram.timestamp(row["read_utc"])
            if required in records:
                used[required] = records[required]
            elif j in nearest:
                mismatch.append(j)
        elif j in nearest:
            t, values = nearest[j]
            used[t] = values
    return used, mismatch


def reveal(path, plan, *, sha256=None, ranges=None):
    """Check the receipt then open held ranges, optionally from a separate file."""
    info = _load(plan, sha256)
    if bool(info.get("split")) != (ranges is not None):
        raise ValueError(
            "a --split plan requires --ranges with both endpoint scans. A combined plan uses its original file"
        )
    source = trace_io.snapshot(path)
    q = verify(source, plan, sha256)
    observations = source if ranges is None else trace_io.snapshot(ranges)
    site, measurements = observations.read("ranges", q["polarization"])
    if site != q["station"]:
        raise ValueError("range station differs from the forecast station")
    first = date.fromisoformat(q["start"])
    days = q["days"]
    rows = q["decisions"]
    used, rejected = _align(measurements, rows, first, days)
    score = tf.score_local(rows, used, first, days)
    orientation = trace_time.contrast(rows, used, first, days)
    return {
        "schema": SCORE,
        "forecast_sha256": digest(plan),
        "station": site,
        "start": q["start"],
        "days": days,
        "polarization": q["polarization"],
        "ranges": observations.identity(),
        "mismatched_slots": rejected,
        "local": score,
        "orientation": orientation,
    }


def sweep(source, plan, stamp):
    t = ionogram.timestamp(
        stamp if re.search(r":\d\d:\d\d", stamp) else stamp.removesuffix("Z") + ":00Z"
    )
    first = date.fromisoformat(plan["start"])
    slots = tf.grid(source.read("signs", plan["polarization"])[1], first, plan["days"])
    dt = (t - datetime.combine(first, datetime.min.time(), tzinfo=UTC)).total_seconds()
    i = round(dt / 900)
    if dt != i * 900 or i not in slots:
        raise ValueError("choose an available UTC quarter hour, such as 2025-09-03T03:00Z")
    if not slots[i][1]:
        raise ValueError("no signs at that time")
    return slots[i][1]


def status(q):
    if not q["supported"]:
        return "insufficient support"
    return "pass" if q["pass"] else "miss"


def evaluate_panel(hz, known, wrong=0):
    record = trace_panel.probe(hz, known, wrong)
    if len(known) == len(hz) and trace_panel.supported(known):
        where = trace_panel.shortest(known, wrong)
        if where is not None:
            record["shortest"] = [[f, known[f]] for f in where]
            record["stop_at"] = trace_panel.stop_at(known, wrong)
            record["faults"] = trace_panel.faults(known)
    return {
        "schema": "closure-sweep/1",
        "frequencies_hz": sorted(hz),
        "given": [[k, known[k]] for k in sorted(known)],
        "wrong": wrong,
        **record,
    }


def sensitivity(score, changes):
    return trace_budget.stability(score["local"]["rows"], budget=changes)
