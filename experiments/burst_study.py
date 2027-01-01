"""Register 021. Predict whole-Hz WSPR readings at previously masked links."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime

from closure import burst

from . import data, field_archive

PLAN = data.EVIDENCE / "burst-prediction.json"
RECEIPT = data.EVIDENCE / "burst-readback.json"
ISSUE = data.EVIDENCE / "burst-issued.json"
SECOND = data.EVIDENCE / "burst-issued-readback.json"
OUTCOME = data.EVIDENCE / "burst-outcome.json"
INPUTS = (
    "experiments/BURST.md",
    "experiments/burst.json",
    "experiments/burst_study.py",
    "experiments/data.py",
    "experiments/field_archive.py",
    "src/closure/burst.py",
    "src/closure/mesh.py",
)
SPEC = json.loads((data.HERE / "burst.json").read_bytes())
BASE = datetime(2023, 2, 1)
START = 10080
PLAN_TAG = "predictions-021"
ISSUE_TAG = "predictions-021a"
METRICS = ("loop", "fresh", "last", "static", "raw", "newest")
OFFSET = 14097000
COLUMNS = (
    "day",
    "stratum",
    "peers",
    "paths",
    "age",
    "fresh_peers",
    "static_peers",
    "match_peers",
    "updated",
    "frozen",
    *METRICS,
    "low",
    "high",
)


def check_public(local=False):
    if local:
        check_public(False)
        field_archive.check(ISSUE_TAG, SECOND, [PLAN, RECEIPT, ISSUE], [OUTCOME], INPUTS)
    else:
        field_archive.check(PLAN_TAG, RECEIPT, [PLAN], [ISSUE, OUTCOME], INPUTS)


def _reader(path, development):
    with path.open() as h:
        for row in csv.DictReader(h):
            day = row["time"][:10]
            if not "2023-02-01" <= day < ("2023-02-08" if development else "2023-02-16"):
                continue
            if row["band"] != "14" or row["code"] != "1":
                continue
            t = datetime.fromisoformat(row["time"])
            minute, seconds = divmod(int((t - BASE).total_seconds()), 60)
            if seconds or t.microsecond or minute % 2 or not row["tx_sign"] or not row["rx_sign"]:
                raise ValueError("unexpected slot or blank radio label")
            yield minute, (row["tx_sign"], row["rx_sign"]), row


def schedule(path, development):
    # First pass never inspects a frequency field. Duplicate keys are
    # discarded as a group regardless of whether their values agree.
    times = defaultdict(Counter)
    for minute, key, _ in _reader(path, development):
        times[minute][key] += 1
    training = 2880 if development else START
    known = {}
    held = {}
    duplicates = 0
    for minute, counts in sorted(times.items()):
        available = {k for k, n in counts.items() if n == 1}
        duplicates += sum(v for v in counts.values() if v > 1)
        choice = burst.choose(minute, available) if minute >= training else None
        if choice:
            available.remove(choice[1])
            held[minute] = choice
        known[minute] = available
    return known, held, duplicates


def unmasked(path, development, known):
    table = defaultdict(dict)
    for minute, key, row in _reader(path, development):
        if key in known[minute]:
            table[minute][key] = int(row["frequency"]) - OFFSET
    if not all(table[t].keys() == keys for t, keys in known.items()):
        raise ValueError("missing calibration reports")
    return table


def predict(path, development):
    known, held, duplicates = schedule(path, development)
    observed = unmasked(path, development, known)
    outputs = []
    tracker = burst.Tracker()
    training = 2880 if development else START
    for t in known:
        if t in held:
            mode, key = held[t]
            r = tracker.estimate(t, observed[t], key)
            if bool(r["paths"]) != (mode == "loop"):
                raise ArithmeticError("wrong stratum")
            r.update(day=t // 1440 + 1, stratum=mode)
            outputs.append([r[k] for k in COLUMNS])
        tracker.add(t, observed[t], train=t < training)
    return {
        "schema": "closure-burst-predictions/1",
        "archive": data.digest(path),
        "offset_hz": OFFSET,
        "columns": list(COLUMNS),
        "rows": outputs,
        "duplicates": duplicates,
        "training": sum(len(keys) for t, keys in known.items() if t < training),
        "evaluation": sum(len(keys) for t, keys in known.items() if t >= training) + len(held),
        "slots": sum(t >= training for t in known),
    }


def readings(path, development):
    if not development:
        check_public(True)
    _, held, _ = schedule(path, development)
    values = {}
    for minute, key, row in _reader(path, development):
        if minute in held and key == held[minute][1]:
            values[minute] = int(row["frequency"]) - OFFSET
    if values.keys() != held.keys():
        raise ValueError("unexpected target count")
    return [values[t] for t in sorted(held)]


def tally(rows, mode):
    n = len(rows)
    methods = METRICS if mode == "loop" else METRICS[1:]
    output = {
        "n": n,
        "hits": {},
        "fallback": {k: sum(r[k] == 0 for r, y in rows) for k in ("fresh_peers", "static_peers")},
    }
    for key in methods:
        output["hits"][key] = sum(abs(r[key] - y) <= 1 for r, y in rows)
    matches = [(r, y) for r, y in rows if r["match_peers"]]
    output["matched"] = {
        "n": len(matches),
        **{k: sum(abs(r[k] - y) <= 1 for r, y in matches) for k in ("updated", "frozen")},
    }
    if mode == "loop":
        output.update(
            contained=sum(r["low"] is not None and r["low"] <= y <= r["high"] for r, y in rows),
            contradictions=sum(r["low"] is None for r, y in rows),
            widths={
                str(k): v
                for k, v in sorted(
                    Counter(r["high"] - r["low"] for r, y in rows if r["low"] is not None).items()
                )
            },
        )
    return output


def evaluate(forecast, truth):
    if forecast["columns"] != list(COLUMNS):
        raise ValueError("changed prediction layout")
    groups = defaultdict(list)
    for values, answer in zip(forecast["rows"], truth, strict=True):
        row = dict(zip(COLUMNS, values, strict=True))
        groups[row["stratum"]].append((row, answer))
    results = {}
    for mode, rows in sorted(groups.items()):
        total = tally(rows, mode)
        h = total["hits"]
        n = len(rows)
        day = {
            str(d): tally([(r, y) for r, y in rows if r["day"] == d], mode)
            for d in sorted({r["day"] for r, y in rows})
        }
        if mode == "loop":
            enough = n >= 250 and sum(item["n"] >= 20 for item in day.values()) >= 5
            conditions = {
                "within_one": 100 * h["loop"] >= 95 * n,
                "over_raw": 100 * (h["loop"] - h["raw"]) >= 20 * n,
                "over_static": h["loop"] > h["static"],
                "interval": 100 * total["contained"] >= 99 * n,
            }
        else:
            enough = n >= 500 and sum(item["n"] >= 25 for item in day.values()) >= 5
            conditions = {
                "within_one": 100 * h["fresh"] >= 85 * n,
                "over_raw": 100 * (h["fresh"] - h["raw"]) >= 20 * n,
                "over_static": 100 * (h["fresh"] - h["static"]) >= 2 * n,
                "over_last": h["fresh"] > h["last"],
            }
        results[mode] = {
            "all": total,
            "day": day,
            "criteria": conditions,
            "decision": ("pass" if all(conditions.values()) else "fail")
            if enough
            else "insufficient",
        }
    if set(results) != {"loop", "history"}:
        raise ValueError("missing test stratum")
    t = results["history"]
    m = t["all"]["matched"]
    days = [d["matched"] for d in t["day"].values()]
    enough = m["n"] >= 350 and sum(day["n"] >= 20 for day in days) >= 5
    checks = {
        "two_points": 100 * (m["updated"] - m["frozen"]) >= 2 * m["n"],
        "five_days": sum(day["updated"] > day["frozen"] for day in days) >= 5,
    }
    return {
        "schema": "closure-burst-results/1",
        "tests": results,
        "matched_history": {
            "criteria": checks,
            "decision": ("pass" if all(checks.values()) else "fail") if enough else "insufficient",
        },
    }


def pilot(*, offline):
    p = field_archive.source(SPEC, offline)
    q = predict(p, True)
    return evaluate(q, readings(p, True))


def plan(*, offline):
    return {
        "schema": "closure-burst-study/1",
        "inputs": field_archive.inputs(INPUTS),
        "development": pilot(offline=offline),
        "archive": data.digest(field_archive.source(SPEC, True)),
        "month": "2023-02",
        "training_days": [1, 7],
        "test_days": [8, 15],
        "slots": "14 MHz, code 1",
        "targets": ["loop", "history"],
        "reserve": "other bands, 16 February, signal-to-noise and drift fields",
    }


def issue(*, offline):
    check_public()
    p = field_archive.source(SPEC, offline)
    if json.loads(PLAN.read_bytes())["archive"] != data.digest(p):
        raise ValueError("source changed")
    return predict(p, False)


def score(*, offline):
    check_public(True)
    q = issue(offline=offline)
    if data.canonical(q).encode() != ISSUE.read_bytes():
        raise ValueError("changed predictions")
    v = evaluate(q, readings(field_archive.source(SPEC, True), False))
    v["issued"] = data.digest(ISSUE)
    return v


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["pilot", "plan", "issue", "reveal"])
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()
    if a.phase == "pilot":
        v = pilot(offline=a.offline)
    elif a.phase == "plan":
        q = plan(offline=a.offline)
        data.write(PLAN, q)
        v = q["development"]
    elif a.phase == "issue":
        q = issue(offline=a.offline)
        data.write(ISSUE, q)
        print(Counter(r[1] for r in q["rows"]))
        print({k: q[k] for k in ("training", "evaluation", "duplicates", "slots")})
        return
    else:
        v = score(offline=a.offline)
        data.write(OUTCOME, v)
    for k, w in v["tests"].items():
        print(k, w["decision"], w["criteria"], w["all"], flush=True)
    print(v["matched_history"], flush=True)


if __name__ == "__main__":
    main()
