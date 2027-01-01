"""Verify the proof for the 75-pair graph with no Closure imports or original CSV.

Checks the signed cycle, attaining potentials and every omission set of
size zero through two. Derive all candidate separation distances by
independent exact elimination.
"""

from __future__ import annotations

import csv
import hashlib
import json
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
SHEET = BASE / "src/closure/meshview/transfer.csv"
PROOF = BASE / "evidence/transfer-proof.json"


def require(ok):
    if not ok:
        raise ValueError("invalid calibration certificate")


def f(q):
    return F(*q) if isinstance(q, list) else F(q)


def records(path):
    edges = {}
    with path.open() as h:
        for r in csv.DictReader(h):
            u, v = r["minus"], r["plus"]
            d, y = F(r["first_gap_hz"]), F(r["next_gap_hz"])
            a, b = int(r["reference_hz"]), int(r["other_hz"])
            require(a > 0 and b > 0 and a != b)
            edges[r["id"]] = (
                u,
                v,
                (a * y - b * d) / (a - b),
                F(a + b, abs(a - b)),
                F(2 * b, abs(a - b)) * F(r["minutes"]),
            )
    return edges


def system(edges, error, drift=0, omitted=()):
    matrix = {}
    for key, (u, v, y, g, t) in edges.items():
        if key in omitted:
            continue
        r = 2 * g * error + t * drift
        matrix[key, 1] = u, v, r + y
        matrix[key, -1] = v, u, r - y
    return matrix


def check_fit(arcs, values):
    require(all(f(values[b]) - f(values[a]) <= h for a, b, h in arcs.values()))


def walk(arcs, steps):
    terms = [arcs[k, s] for k, s in steps]
    require(bool(terms))
    require(all(z[1] == w[0] for z, w in zip(terms, [*terms[1:], terms[0]], strict=True)))
    return sum(z[2] for z in terms)


def distances(nodes, arcs):
    d = {(u, u): F(0) for u in nodes}
    for a, b, c in arcs.values():
        d[a, b] = min(c, d.get((a, b), c))
    for x in nodes:
        for a in nodes:
            if (a, x) not in d:
                continue
            for b in nodes:
                if (x, b) in d:
                    value = d[a, x] + d[x, b]
                    if (a, b) not in d or d[a, b] > value:
                        d[a, b] = value
    require(all(d[u, u] == 0 for u in nodes))
    return d


def audit():
    proof = json.loads(PROOF.read_bytes())["sets"]["primary"]
    require(hashlib.sha256(SHEET.read_bytes()).hexdigest() == proof["example"])
    edges = records(SHEET)
    require(len(edges) == proof["count"])
    nodes = sorted({k for row in edges.values() for k in row[:2]})
    for tag in ("rounding", "drift"):
        best = proof[tag]
        err, drift = (f(best["extra"]), 0) if tag == "rounding" else (F(1, 2), f(best["extra"]))
        final = system(edges, err, drift)
        start = system(edges, 0 if tag == "rounding" else err)
        lower = best["limiting"]
        check_fit(final, best["values"])
        require(walk(final, lower["walk"]) == 0)
        bound = walk(start, lower["walk"])
        require(bound == f(lower["weight"]) < 0 and -bound == f(best["extra"]) * f(lower["scale"]))
    answer = proof["repairs"]
    dists = []
    good = set()
    for branch in answer["answers"]:
        skipped = frozenset(branch["removed"])
        require(skipped <= edges.keys() and len(skipped) == answer["minimum"])
        arcs = system(edges, F(1, 2), omitted=skipped)
        check_fit(arcs, branch["potential"])
        good.add(skipped)
        dists.append(distances(nodes, arcs))
    require(len(good) == len(dists) == 2)
    require(set(answer["necessary"]) == frozenset.intersection(*good))
    obstructions = []
    for cert in answer["conflicts"]:
        val = walk(system(edges, F(1, 2), omitted=cert["removed"]), cert["walk"])
        require(val == f(cert["weight"]) < 0)
        obstructions.append({k for k, s in cert["walk"]})
    covered = 0
    for n in range(1 + answer["minimum"]):
        for selected in combinations(edges, n):
            # A single negative cycle avoiding the removed links suffices.
            conflicts = any(neg.isdisjoint(selected) for neg in obstructions)
            require(conflicts == (frozenset(selected) not in good))
            covered += 1
    gaps = {}
    for a, b in combinations(nodes, 2):
        intervals = [(-d[b, a], d[a, b]) if (a, b) in d else None for d in dists]
        x, y = intervals
        gaps[a, b] = max(0, x[0] - y[1], y[0] - x[1]) if x and y else 0
    highest = max(gaps.values())
    count = sum(v > 0 for v in gaps.values())
    plan = proof["measurement"]
    require(
        plan["checked"] == len(gaps) and plan["any_separation"] == plan["full_separation"] == count
    )
    require(
        [v["nodes"] for v in plan["best"]] == [list(k) for k, v in gaps.items() if v == highest]
    )
    for case in plan["best"]:
        a, b = case["nodes"]
        require(f(case["gap"]) == 2 * f(case["error_supremum"]) == highest)
        require(
            [list(map(f, z)) for z in case["intervals"]] == [[-d[b, a], d[a, b]] for d in dists]
        )
    return {
        "schema": "closure-repair-check/1",
        "omission_sets": covered,
        "calibration_choices": len(gaps),
        "useful": count,
        "largest_gap": str(highest),
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
