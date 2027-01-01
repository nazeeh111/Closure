"""Register 022. Predict disjoint inter-receiver differences at new carrier frequencies."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction as F
from itertools import combinations
from statistics import median

from closure import frequency_law as law

from . import data, field_archive

PLAN = data.EVIDENCE / "transfer-prediction.json"
RECEIPT = data.EVIDENCE / "transfer-readback.json"
ISSUE = data.EVIDENCE / "transfer-issued.json"
SECOND = data.EVIDENCE / "transfer-issued-readback.json"
OUTCOME = data.EVIDENCE / "transfer-outcome.json"
INPUTS = (
    "experiments/TRANSFER.md",
    "experiments/burst.json",
    "experiments/transfer_study.py",
    "experiments/data.py",
    "experiments/field_archive.py",
    "src/closure/frequency_law.py",
)
SPEC = json.loads((data.HERE / "burst.json").read_bytes())
UNIT = {3: 35701, 7: 70401, 10: 101402, 18: 181061, 21: 210961, 24: 249261, 28: 281261, 50: 502945}
DONOR = 140971
BANDS = {str(v) for v in (*UNIT, 14)}
TAG = "predictions-022"
NEXT = "predictions-022a"


def check_public(local=False):
    if local:
        check_public()
        field_archive.check(NEXT, SECOND, [PLAN, RECEIPT, ISSUE], [OUTCOME], INPUTS)
    else:
        field_archive.check(TAG, RECEIPT, [PLAN], [ISSUE, OUTCOME], INPUTS)


def records(path, pilot):
    if not pilot:
        check_public()
    with path.open() as h:
        for r in csv.DictReader(h):
            day = r["time"][:10]
            if not "2023-02-01" <= day < ("2023-02-08" if pilot else "2023-02-16"):
                continue
            if r["code"] != "1" or r["band"] not in BANDS:
                continue
            when = datetime.fromisoformat(r["time"])
            t = int((when - datetime(2023, 2, 1)).total_seconds() // 60)
            if when.second or when.microsecond or t % 2 or not r["tx_sign"] or not r["rx_sign"]:
                raise ValueError("invalid burst labels or timing")
            yield (t, int(r["band"]), r["tx_sign"]), r["rx_sign"], r


def layout(path, pilot):
    """Only the donor frequency may be inspected. No other frequencies enter."""
    rows = defaultdict(dict)
    repeats = 0
    for key, i, r in records(path, pilot):
        if i in rows[key]:
            rows[key][i] = None
            repeats += 1
        else:
            rows[key][i] = int(r["frequency"]) if key[1] == 14 else True
    grid = defaultdict(dict)
    for (t, b, k), v in rows.items():
        grid[t][b, k] = {r: f for r, f in v.items() if f is not None}
    return grid, repeats


def eligible(t, b, stations, previous):
    options = []
    s = F(UNIT[b], DONOR)
    for pair in combinations(sorted(stations), 2):
        if pair not in previous:
            continue
        last, contrast = previous[pair]
        if t - last > 60:
            continue
        d = abs(contrast)
        models = law.forecasts(d, s)
        if law.distance(models) <= 0:
            continue
        options.append((d, last, pair, contrast, models))
    if not options:
        return None
    d, last, pair, contrast, models = max(options)
    return {
        "pair": pair,
        "sign": 1 if contrast > 0 else -1,
        "donor_twice": int(2 * d),
        "age": t - last,
        "models": models,
    }


def choose(grid, pilot):
    previous = {}
    picked = []
    first = set()
    daily = set()
    available = 0
    for t, rows in sorted(grid.items()):
        coheard = defaultdict(list)
        for (b, x), row in sorted(rows.items()):
            if b == 14:
                for i, j in combinations(sorted(row), 2):
                    coheard[i, j].append(F(row[i] - row[j]))
                continue
            if t < (2880 if pilot else 10080) or len(row) < 2:
                continue
            available += 1
            item = eligible(t, b, row, previous)
            if item:
                pair = item["pair"]
                key = t // 1440, b, pair
                item.update(
                    key=(t, b, x),
                    day=t // 1440 + 1,
                    band=b,
                    primary=pair not in first,
                    daily=key not in daily,
                )
                first.add(pair)
                daily.add(key)
                picked.append(item)
        for pair, v in coheard.items():
            previous[pair] = t, median(v)
    return picked, available


def forecast(path, pilot):
    grid, repeats = layout(path, pilot)
    items, total = choose(grid, pilot)
    rows = [
        {k: r[k] for k in ("day", "band", "primary", "daily", "donor_twice", "age", "models")}
        for r in items
    ]
    return {
        "schema": "closure-transfer-issue/1",
        "archive": data.digest(path),
        "frequencies_100hz": {str(k): v for k, v in UNIT.items()},
        "reference_100hz": DONOR,
        "eligible_bursts": total,
        "repeated_keys": repeats,
        "rows": rows,
    }, items


def answers(path, pilot, items):
    if not pilot:
        check_public(True)
    targets = {r["key"]: r["pair"] for r in items}
    z = defaultdict(dict)
    for key, i, row in records(path, pilot):
        if key in targets and i in targets[key]:
            if i in z[key]:
                raise ValueError("repeated target")
            z[key][i] = int(row["frequency"])
    results = []
    for item in items:
        a, b = item["pair"]
        report = z[item["key"]]
        raw = (report[a] - report[b]) * item["sign"]
        results.append(law.classify(item["models"], raw))
    return results


def tally(data):
    labels = Counter(v for item, v in data)
    return {"n": len(data), **{k: labels[k] for k in (*law.MODELS, "outside")}}


def alone(g):
    return (
        5 * g["scaled"] >= 3 * g["n"] and 5 * (g["scaled"] - max(g["fixed"], g["zero"])) >= g["n"]
    )


def evaluate(items, labels):
    full = list(zip(items, labels, strict=True))
    if "overlap" in labels:
        raise ArithmeticError("ambiguous test")
    summary = {}
    for key, select in (
        ("all", full),
        ("daily", [z for z in full if z[0]["daily"]]),
        ("primary", [z for z in full if z[0]["primary"]]),
    ):
        by = {str(b): tally([(r, y) for r, y in select if r["band"] == b]) for b in sorted(UNIT)}
        summary[key] = {"counts": tally(select), "bands": by}
    primary = [z for z in full if z[0]["primary"]]
    receivers = {i for r, y in primary for i in r["pair"]}
    total = summary["primary"]["counts"]
    trimmed = [tally([(r, y) for r, y in primary if i not in r["pair"]]) for i in sorted(receivers)]
    conditions = {
        "pooled": alone(total),
        "leave_one": all(
            p["n"] and 2 * p["scaled"] >= p["n"] and p["scaled"] > max(p["zero"], p["fixed"])
            for p in trimmed
        ),
    }
    enough = (
        len(primary) >= 16
        and len(receivers) >= 9
        and sum(r["n"] >= 3 for r in summary["primary"]["bands"].values()) >= 2
    )
    return {
        "schema": "closure-transfer-score/1",
        "results": summary,
        "receivers": len(receivers),
        "removal_outcomes": sorted(
            trimmed, key=lambda q: (q["n"], q["scaled"], q["fixed"], q["zero"])
        ),
        "criteria": conditions,
        "decision": ("pass" if all(conditions.values()) else "fail") if enough else "insufficient",
        "replies": labels,
    }


def pilot(*, offline):
    p = field_archive.source(SPEC, offline)
    f, m = forecast(p, True)
    answer = evaluate(m, answers(p, True, m))
    return {
        "scores": answer["results"],
        "bursts": f["eligible_bursts"],
        "receivers": answer["receivers"],
    }


def plan(*, offline):
    a = pilot(offline=offline)
    return {
        "schema": "closure-transfer-plan/1",
        "inputs": field_archive.inputs(INPUTS),
        "development": a,
        "archive": data.digest(field_archive.source(SPEC, True)),
        "held": "8–15 February 2023, non-14 target differences only",
    }


def issue(*, offline):
    check_public()
    p = field_archive.source(SPEC, offline)
    if json.loads(PLAN.read_bytes())["archive"] != data.digest(p):
        raise ValueError("source changed")
    return forecast(p, False)[0]


def score(*, offline):
    check_public(True)
    p = field_archive.source(SPEC, offline)
    f, items = forecast(p, False)
    if ISSUE.read_bytes() != data.canonical(f).encode():
        raise ValueError("issued values changed")
    answer = evaluate(items, answers(p, False, items))
    answer["issued"] = data.digest(ISSUE)
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["pilot", "plan", "issue", "reveal"])
    parser.add_argument("--offline", action="store_true")
    a = parser.parse_args()
    if a.phase == "issue":
        q = issue(offline=a.offline)
        data.write(ISSUE, q)
        print(
            "all",
            len(q["rows"]),
            "daily",
            sum(v["daily"] for v in q["rows"]),
            "primary",
            sum(v["primary"] for v in q["rows"]),
        )
        return
    if a.phase == "reveal":
        q = score(offline=a.offline)
        data.write(OUTCOME, q)
        print(q["decision"], q["criteria"], q["receivers"])
        z = q["results"]
    elif a.phase == "plan":
        q = plan(offline=a.offline)
        data.write(PLAN, q)
        z = q["development"]["scores"]
    else:
        z = pilot(offline=a.offline)["scores"]
    for k, p in z.items():
        print(k, p["counts"], flush=True)


if __name__ == "__main__":
    main()
