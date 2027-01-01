"""Audit 022 independently with integer arithmetic and no Closure imports."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
RAW = BASE / "work/data/data_feb2023_vk6.csv"
E = BASE / "evidence"
NOMINAL = {
    3: 35701,
    7: 70401,
    10: 101402,
    18: 181061,
    21: 210961,
    24: 249261,
    28: 281261,
    50: 502945,
}


def require(value):
    if not value:
        raise ValueError("frequency-law check failed")


def read(name):
    return json.loads((E / f"transfer-{name}.json").read_bytes())


def inputs():
    published = read("issued")
    result = read("outcome")
    receipt = read("issued-readback")["files"]
    require(sha256(RAW.read_bytes()).hexdigest() == published["archive"])
    require(
        sha256((E / "transfer-issued.json").read_bytes()).hexdigest()
        == result["issued"]
        == receipt["evidence/transfer-issued.json"]
    )
    require(
        published["frequencies_100hz"] == {str(b): v for b, v in NOMINAL.items()}
        and published["reference_100hz"] == 140971
    )
    return published, result


def grid():
    bursts = defaultdict(dict)
    duplicates = 0
    with RAW.open() as h:
        for row in csv.reader(h):
            if not "2023-02-01" <= row[1][:10] < "2023-02-16" or row[19] != "1":
                continue
            band = int(row[2])
            if band not in NOMINAL and band != 14:
                continue
            day = int(row[1][8:10])
            t = 1440 * (day - 1) + int(row[1][11:13]) * 60 + int(row[1][14:16])
            key = (t, band, row[7])
            cell = bursts[key]
            if row[3] in cell:
                duplicates += 1
                cell[row[3]] = None
            else:
                cell[row[3]] = row
    return {k: {r: v for r, v in b.items() if v is not None} for k, b in bursts.items()}, duplicates


def bounds(twice, f):
    models = {}
    for k, n in (("scaled", f), ("fixed", 140971), ("zero", 0)):
        a = ((twice - 2) * n + 281941) // 281942 - 1
        b = (twice + 2) * n // 281942 + 1
        models[k] = [a, b]
    return models


def measurements():
    """Only read frequencies of selected non-donor pairs after checking the receipts."""
    forecast, results = inputs()
    table, duplicates = grid()
    require(duplicates == forecast["repeated_keys"])
    history = defaultdict(lambda: defaultdict(list))
    for (t, b, _x), rows in table.items():
        if b == 14:
            for a, c in combinations(sorted(rows), 2):
                history[a, c][t].append(int(rows[a][14]) - int(rows[c][14]))
    daily = set()
    primary = set()
    offset = 0
    usable = 0
    for (t, b, _x), reported in sorted(table.items()):
        if b == 14 or t < 7 * 1440 or len(reported) < 2:
            continue
        usable += 1
        candidates = {}
        for a, c in combinations(sorted(reported), 2):
            previous = history[a, c]
            for age in range(2, 61, 2):
                if t - age in previous:
                    vals = sorted(previous[t - age])
                    d = vals[len(vals) // 2] + vals[(len(vals) - 1) // 2]
                    limits = bounds(abs(d), NOMINAL[b])
                    allowed = [set(range(low, hi + 1)) for low, hi in limits.values()]
                    if sum(map(len, allowed)) == len(set.union(*allowed)):
                        candidates[abs(d), -age, a, c] = (d, limits)
                    break
        if not candidates:
            continue
        key = max(candidates)
        magnitude, age, a, c = key
        d, limits = candidates[key]
        day = 1 + t // 1440
        pair = a, c
        in_day = day, b, a, c
        row = forecast["rows"][offset]
        require(
            row
            == {
                "day": day,
                "band": b,
                "age": -age,
                "primary": pair not in primary,
                "daily": in_day not in daily,
                "models": limits,
                "donor_twice": magnitude,
            }
        )
        daily.add(in_day)
        primary.add(pair)
        i, j = (a, c) if d > 0 else (c, a)
        signal = int(reported[i][14]) - int(reported[j][14])
        label = next(
            (k for k, (left, right) in limits.items() if left <= signal <= right), "outside"
        )
        require(results["replies"][offset] == label)
        yield offset, row, (i, j), signal, label
        offset += 1
    require(usable == forecast["eligible_bursts"])
    require(offset == len(forecast["rows"]) == len(results["replies"]))


def summarize(cases):
    bins = Counter(x[-1] for x in cases)
    return {
        "n": len(cases),
        "scaled": bins["scaled"],
        "fixed": bins["fixed"],
        "zero": bins["zero"],
        "outside": bins["outside"],
    }


def audit():
    results = read("outcome")
    all_rows = list(measurements())
    main = [z for z in all_rows if z[1]["primary"]]
    daily = [z for z in all_rows if z[1]["daily"]]
    for key, sample in [("all", all_rows), ("primary", main), ("daily", daily)]:
        report = results["results"][key]
        require(report["counts"] == summarize(sample))
        for b, z in report["bands"].items():
            require(summarize([v for v in sample if v[1]["band"] == int(b)]) == z)
    ids = {i for r in main for i in r[2]}
    require(len(ids) == results["receivers"])
    counts = summarize(main)
    meet = 100 * counts["scaled"] >= 60 * len(main) and all(
        100 * (counts["scaled"] - counts[k]) >= 20 * len(main) for k in ("fixed", "zero")
    )
    drops = [summarize([v for v in main if i not in v[2]]) for i in ids]
    require(
        Counter(tuple(sorted(s.items())) for s in drops)
        == Counter(tuple(sorted(s.items())) for s in results["removal_outcomes"])
    )
    other = all(
        r["scaled"] > max(r["fixed"], r["zero"]) and 2 * r["scaled"] >= r["n"] for r in drops
    )
    enough = (
        len(main) >= 16
        and len(ids) >= 9
        and sum(n >= 3 for n in Counter(v[1]["band"] for v in main).values()) >= 2
    )
    require(enough and results["decision"] == ("pass" if other and meet else "fail"))
    worst = min(drops, key=lambda v: v["scaled"] / v["n"])
    return {
        "schema": "closure-transfer-audit/1",
        "decision": results["decision"],
        "issued": len(all_rows),
        "pairs": len(main),
        "receivers": len(ids),
        "weakest": [worst["scaled"], worst["n"]],
        "least_margin": min(r["scaled"] - max(r["zero"], r["fixed"]) for r in drops),
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
