"""Explore echo multipliers, arbitrary bad points and bounded channel bias."""

from __future__ import annotations

import csv
import io
import json
import re
from fractions import Fraction as F
from pathlib import Path

from . import echo_order, return_gap
from .mixture import encode
from .trace_field import canonical, digest, keep

TABLE = ("frequency_mhz", "early_gap_km", "late_gap_km")
SWEEP = ("frequency_mhz", "range_km", "polarization", "amplitude")
DEMO = b"""frequency_mhz,early_gap_km,late_gap_km
3.0,5,5
3.2,6,7
3.4,7,9
3.6,14,-10
3.8,8,11
4.0,20,?
4.4,7,?
"""


def number(v):
    if not re.fullmatch(r"[+-]?(?:[0-9]{1,7})(?:\.[0-9]{1,9})?", v):
        raise ValueError("use a decimal number with up to nine fractional digits")
    return F(v)


def exact_int(v, scale):
    w = number(v) * scale
    if w.denominator != 1:
        raise ValueError("frequency, range or amplitude has excess precision")
    return int(w)


def register(subs):
    p = subs.add_parser(
        "ladder",
        help="bound the multiplier of a polarisation gap and choose the next echo",
        description="Infer every compatible multiplier with missing observations and calibration drift. Omitting the file runs a synthetic example.",
    )
    p.add_argument("file", nargs="?", type=Path, help="gap CSV or two-channel sweep CSV")
    p.add_argument(
        "--error", help="allowed error in each late gap in km, default 2 on demo and 10 otherwise"
    )
    p.add_argument("--rate", help="maximum channel bias change in km per MHz, default 0")
    p.add_argument(
        "--drop", type=int, help="maximum bad measured frequencies, default floor(30 percent)"
    )
    p.add_argument("--compare", help="two candidate multipliers, default 1,2")
    p.add_argument("--out", type=Path, help="save exact results and witnesses")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--predict", type=Path, help="record a test using one unmeasured frequency")
    group.add_argument("--reveal", type=Path, help="verify the stated plan, then open --reading")
    p.add_argument("--reading", type=Path, help="text file with one signed late gap in km")
    p.add_argument("--sha256", help="independent expected prediction digest")


def parse(raw):
    """The first input describes a reduced table or raw two-channel echoes."""
    if not raw or len(raw) > 2 << 20:
        raise ValueError("use a nonempty file up to two MiB")
    try:
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        keys = tuple(next(rows, ()))
        if keys not in (TABLE, SWEEP):
            raise ValueError("expected " + ",".join(TABLE) + " or " + ",".join(SWEEP))
        points = []
        direct = {}
        for r in rows:
            if not r:
                continue
            if len(r) != len(keys):
                raise ValueError(f"check columns in row {rows.line_num}")
            r = [v.strip() for v in r]
            f = number(r[0])
            if not 0 < f <= 100:
                raise ValueError("frequency must be in (0,100] MHz")
            if keys == TABLE:
                if f in direct:
                    raise ValueError("duplicate gap frequency")
                direct[f] = number(r[1]), None if r[2] == "?" else number(r[2])
            else:
                point = tuple(
                    exact_int(q, s) for q, s in zip(r, (1000000, 1000, 1, 1000), strict=True)
                )
                if point[2] not in (-90, 90):
                    raise ValueError("use polarization labels +90 and -90")
                points.append(point)
            if len(points) > 40000 or len(direct) > 256:
                raise ValueError("use at most 40000 detections or 256 gap rows")
    except csv.Error as exc:
        raise ValueError("invalid CSV") from exc
    if keys == SWEEP:
        early = return_gap.sweep(points, return_gap.LOW)
        request = return_gap.predict(early)
        measured = {
            f: y
            for f, x, y in return_gap.observations(
                request, return_gap.sweep(points, return_gap.HIGH)
            )
        }
        direct = {
            F(f, 1000000): (F(x, 4000), F(measured[f], 4000) if f in measured else None)
            for f, x in request
        }
        if len(direct) > 256:
            raise ValueError("select a smaller sweep with up to 256 issued frequencies")
    seen = [(f, x, y) for f, (x, y) in sorted(direct.items()) if y is not None]
    unknown = [(f, x) for f, (x, y) in sorted(direct.items()) if y is None]
    if not seen:
        raise ValueError("no measured gaps to analyze")
    if len(unknown) > 32 and len(seen) > 64:
        raise ValueError("select up to 32 candidate observations for a large table")
    return seen, unknown


def distance(first, second):
    return min(max(F(0), x - b, a - y) for a, b in first for x, y in second)


def analyze(raw, *, error, rate, drop=None, models=(F(1), F(2))):
    rows, extra = parse(raw)
    if drop is None:
        drop = 3 * len(rows) // 10
    if type(drop) is not int or not 0 <= drop < len(rows):
        raise ValueError("keep one or more measured rows")
    if len(models) != 2 or models[0] == models[1] or any(not 0 <= g <= 4 for g in models):
        raise ValueError("compare two different multipliers in [0,4]")
    k = len(rows) - drop
    fits = [echo_order.explain(rows, m, error=error, rate=rate) for m in models]
    slopes = echo_order.intervals(rows, k, error=error, rate=rate)
    choices = []
    if all(v["maximum"] >= k for v in fits):
        for f, x in extra:
            y = [echo_order.replies(rows, k, m, f, x, error=error, rate=rate) for m in models]
            choices.append(
                {"mhz": f, "early_km": x, "possible_km": y, "separation_km": distance(*y)}
            )
    best = max((v["separation_km"] for v in choices), default=0)
    return {
        "schema": "closure-return-plan/1",
        "input": digest(raw),
        "measured": len(rows),
        "pending": len(extra),
        "keep": k,
        "models": list(models),
        "drop": drop,
        "error_km": error,
        "rate_km_mhz": rate,
        "fits": fits,
        "multipliers": slopes,
        "options": choices,
        "ask": [z["mhz"] for z in choices if z["separation_km"] == best and best > 0],
    }


def _get(path, limit):
    if not path.is_file():
        raise ValueError("regular file required")
    with path.open("rb") as h:
        raw = h.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("empty or oversized input")
    return raw


def _intervals(spans):
    return ", ".join(f"[{a}, {b}]" if a != b else str(a) for a, b in spans) or "none"


def _show(q):
    print(f"Keep at least {q['keep']} of {q['measured']} observations with a free offset.")
    print("Compatible multipliers from 0 through 4  ", _intervals(q["multipliers"]))
    for m, v in zip(q["models"], q["fits"], strict=True):
        print(f"Multiplier {m}   at most {v['maximum']} observations can fit.")
    if q["ask"]:
        first = next(z for z in q["options"] if z["mhz"] == q["ask"][0])
        print(f"Measure the late gap at {float(first['mhz']):g} MHz.")
        for m, values in zip(q["models"], first["possible_km"], strict=True):
            print(f"  Multiplier {m}   {_intervals(values)} km")
        return first
    if q["pending"]:
        print(
            "No pending reading guarantees separation of these two surviving models."
            if q["options"]
            else "At least one of the two comparison models is already excluded."
        )
    return None


def _save(path, report):
    raw = canonical(encode(report))
    print("Saved" if keep(path, raw) else "Verified", path)
    print("SHA-256 ", digest(raw))


def run(a):
    raw = _get(a.file, 2 << 20) if a.file else DEMO
    if not a.file:
        print("Synthetic paired-gap exercise")
    if a.predict and a.out or (a.reading or a.sha256 is not None) and not a.reveal:
        raise ValueError("use --predict alone or --reveal with --reading")
    if a.reveal:
        if not a.reading or any(z is not None for z in (a.error, a.rate, a.drop, a.compare)):
            raise ValueError("the saved plan fixes all settings. Supply --reading")
        initial = _get(a.reveal, 2 << 20)
        if a.sha256 is not None and digest(initial) != a.sha256.lower():
            raise ValueError("prediction digest changed")
        try:
            q = json.loads(initial)
            e = F(*q["error_km"])
            drift = F(*q["rate_km_mhz"])
            drop = q["drop"]
            models = tuple(F(*v) for v in q["models"])
        except (ValueError, TypeError, KeyError, RecursionError, ZeroDivisionError) as err:
            raise ValueError("invalid saved plan") from err
    else:
        e = number(a.error if a.error is not None else ("10" if a.file else "2"))
        drift = number(a.rate if a.rate is not None else "0")
        drop = a.drop
        models = tuple(
            number(z) for z in (a.compare if a.compare is not None else "1,2").split(",")
        )
    report = analyze(raw, error=e, rate=drift, drop=drop, models=models)
    if a.reveal and canonical(encode(report)) != initial:
        raise ValueError("plan or input changed")
    first = _show(report)
    if (a.predict or a.reveal) and first is None:
        raise ValueError("no separating reading to request")
    if a.reveal:
        value = number(_get(a.reading, 64).decode("ascii").strip())
        selected = [
            g
            for g, spans in zip(models, first["possible_km"], strict=True)
            if any(x <= value <= y for x, y in spans)
        ]
        print(
            f"Measured gap {value} km. Remaining compared multipliers  ",
            ", ".join(map(str, selected)) or "none",
        )
        if not a.sha256:
            print("Only the local regeneration was checked.")
        report = {
            "schema": "closure-return-reveal/1",
            "plan": digest(initial),
            "mhz": first["mhz"],
            "gap_km": value,
            "surviving": selected,
        }
    if a.predict or a.out:
        _save(a.predict or a.out, report)
