"""Rebuild register 020 with the standard library, then price a decisive recovery."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from itertools import product
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
E = BASE / "evidence"
D = BASE / "work" / "data"
WINTERS = (2018, 2019, 2020, 2021)


def require(value):
    if not value:
        raise ValueError("season check failed")


def load(name):
    return json.loads((E / f"season-{name}.json").read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def middle(values):
    s = sorted(values)
    return (s[len(s) // 2] + s[(len(s) - 1) // 2]) / 2


def direction(x):
    return 0 if not x else (1 if x > 0 else -1)


def raw_signs(plan, results):
    cells = defaultdict(dict)
    for name, sha in plan["radars"].items():
        path = D / name
        require(digest(path) == sha)
        site = name.rsplit("_", 1)[-1].split(".")[0]
        with path.open() as h:
            for r in csv.DictReader(line for line in h if line[0] != "#"):
                if r["good_period"] != "True" or float(r["reject_code"]):
                    continue
                day = r["datetime_ut"][:10]
                start = r["datetime_ut"][11:19]
                if start not in ("14:00:00", "16:00:00", "18:00:00", "20:00:00"):
                    continue
                cells[day][site + "-" + start[:2]] = [
                    Fraction(r[k]) for k in ("meanSubIntSpect_by_rtiCnt", "orig_rti_fraction")
                ]
    intervals = []
    candidates = 0
    for year in WINTERS:
        block = date(year, 11, 1)
        stop = date(year + 1, 5, 1)
        while block < stop:
            for j in range(14):
                first = block + timedelta(j)
                last = first + timedelta(14)
                if last >= stop:
                    break
                a, b = map(str, (first, last))
                if {a, b} & {"2021-01-11", "2021-11-03", "2021-12-09"}:
                    continue
                candidates += 1
                z = sorted(cells[a].keys() & cells[b].keys())
                if len(z) < 3 or len({k[:3] for k in z}) < 2:
                    continue
                delta = [middle(cells[b][k][l] - cells[a][k][l] for k in z) for l in range(2)]
                intervals.append(
                    {
                        "first": a,
                        "second": b,
                        "winter": year,
                        "cells": z,
                        "radar": direction(delta[0]),
                        "coverage": direction(delta[1]),
                        "difference": list(map(str, delta)),
                    }
                )
            block += timedelta(28)
    require(intervals == plan["pairs"] and candidates == plan["calendar_pairs"])
    needed = {r[k] for r in intervals for k in ("first", "second")}
    path = D / "20160101-20160101_allSinFits.csv"
    require(digest(path) == results["archive"])
    fitted = {}
    with path.open() as h:
        for row in csv.reader(h):
            if row[0] in needed and row[8] == "True":
                require(row[0] not in fitted)
                fitted[row[0]] = abs(Fraction(row[2]))
    require(sorted(needed - set(fitted)) == results["missing_days"])
    return {
        j: direction(fitted[r["second"]] - fitted[r["first"]])
        for j, r in enumerate(intervals)
        if {r["first"], r["second"]} <= fitted.keys()
    }


def points(rows):
    n = len(rows)

    def count(i, polarity=1):
        return sum(0.5 if not z else int(z == polarity * t[i]) for t in rows for z in [t[2]])

    return {
        "radar": count(0),
        "coverage": count(1),
        "reverse_coverage": count(1, -1),
        "earlier": sum(1 if z < 0 else 0.5 if not z else 0 for _, _, z in rows),
        "later": n - sum(1 if z < 0 else 0.5 if not z else 0 for _, _, z in rows),
    }


def criteria(n, s):
    return {
        "55_percent": 100 * s["radar"] >= 55 * n,
        "three_points": 100 * (s["radar"] - max(s["earlier"], s["later"])) >= 3 * n,
        "coverage": s["radar"] > max(s["coverage"], s["reverse_coverage"]),
    }


def partition(rows, stamp):
    s = points(rows)
    require(
        stamp
        == {
            "n": len(rows),
            "points": s,
            "criteria": criteria(len(rows), s),
            "joint": [[*k, v] for k, v in sorted(Counter(rows).items())],
        }
    )
    return {
        "agree": [sum(a == z for a, c, z in rows if a == -c), sum(a == -c for a, c, z in rows)],
        "differ": [sum(a == z for a, c, z in rows if a == c), sum(a == c for a, c, z in rows)],
    }


def recovery(seen, missing):
    """Best and worst completions, and cheapest favorable or adverse certificates.

    No issued radar ties occur here. Matching the radar rule maximizes every
    pass margin, even against the controls that also match. Opposing it
    minimizes every margin. A tied response lies between those extremes.
    """
    bins = defaultdict(list)
    for index, a, c, days in missing:
        require(abs(a) == 1 and abs(c) == 1 and len(days) in (1, 2))
        bins[a, c].append((len(days), index, days))
    types = sorted(bins)
    buckets = [sorted(bins[k]) for k in types]
    n = len(seen) + len(missing)
    opts = {"pass": None, "fail": None}
    counts = {"pass": 0, "fail": 0}
    for numbers in product(*(range(len(b) + 1) for b in buckets)):
        rows = seen[:]
        for (a, c), b, k in zip(types, buckets, numbers, strict=True):
            rows.extend([(a, c, a)] * k + [(a, c, -a)] * (len(b) - k))
        s = points(rows)
        good = all(criteria(n, s).values())
        name = "pass" if good else "fail"
        counts[name] += 1
        # Number of matches represents either observed favorable answers or
        # the unrecovered answers, depending on the verdict being forced.
        obs = sorted(
            r for b, k in zip(buckets, numbers, strict=True) for r in b[: k if good else len(b) - k]
        )
        picked = [v for _, v, _ in obs]
        key = (sum(t for t, _, _ in obs), len(obs), picked)
        if opts[name] is None or key < opts[name][0]:
            opts[name] = (
                key,
                {
                    "days": key[0],
                    "pairs": len(picked),
                    "indices": picked,
                    "dates": sorted(d for _, _, dd in obs for d in dd),
                    "boundary": s,
                },
            )
    return {
        "grouped_binary_assignments": counts,
        "best_case": {k: v[1] if v else None for k, v in opts.items()},
    }


def audit(*, raw=False):
    plan, results = load("prediction"), load("outcome")
    require(
        digest(E / "season-prediction.json")
        == results["forecast"]
        == load("readback")["files"]["evidence/season-prediction.json"]
    )
    dates = results["missing_days"]
    pairs = plan["pairs"]
    obs = {r["index"]: r["observed"] for r in results["measured"]}
    if raw:
        require(obs == raw_signs(plan, results))
    require(sorted(set(range(len(pairs))) - set(obs)) == results["missing_indices"])
    require(len({p[t] for p in pairs for t in ("first", "second")}) == 2 * len(pairs))
    groups = defaultdict(list)
    missing = []
    for i, p in enumerate(pairs):
        a, c = p["radar"], p["coverage"]
        require(abs(a) == abs(c) == 1)
        loss = [d for d in (p["first"], p["second"]) if d in dates]
        if loss:
            require(i not in obs)
            missing.append((i, a, c, loss))
        else:
            z = obs[i]
            require(z in (-1, 1))
            groups[p["winter"]].append((a, c, z))
    seen = [(r["radar"], r["coverage"], r["observed"]) for r in results["measured"]]
    require(seen == [c for y in WINTERS for c in groups[y]])
    part = {str(y): partition(groups[y], results["winter"][str(y)]) for y in WINTERS}
    part["all"] = partition(seen, results["all"])
    enough = len(seen) >= 140 and sum(len(groups[y]) >= 25 for y in WINTERS) >= 3
    require(enough)
    decision = "pass" if all(criteria(len(seen), points(seen)).values()) else "fail"
    require(decision == results["decision"])
    return {
        "schema": "closure-season-check/1",
        "verdict": decision,
        "radar_hits_by_inverse_coverage": part,
        "recovery": recovery(seen, missing),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", action="store_true")
    print(json.dumps(audit(raw=p.parse_args().raw), sort_keys=True))
