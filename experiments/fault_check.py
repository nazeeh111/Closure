"""Verify the expanded comparison table, minimum omissions and all direct calibration plans.

Uses no Closure code. A negative cycle forces at least one group to be
omitted. Exhaustively recurse on these certified requirements with
disjoint-set pruning, then use a second all-pairs path calculation on
the remaining observations. Count allowed answers by endpoint bisection.
"""

from __future__ import annotations

import json
from bisect import bisect_left
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
from math import lcm, prod
from pathlib import Path

if __package__:
    from . import bridge_check as bc
    from . import repair_check as rc
else:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import bridge_check as bc
    import repair_check as rc

check = rc.require
SHEET = rc.SHEET.with_name("expanded.csv")


def enumerate_sets(cycles, limit):
    """Every solution up to limit, pruning only by disjoint packed cycles."""
    found = set()

    def branch(selected, rest):
        if not rest:
            found.add(tuple(sorted(selected)))
            return
        forbidden = set()
        n = len(selected)
        for c in rest:
            if forbidden.isdisjoint(c):
                n += 1
                if n > limit:
                    return
                forbidden.update(c)
        for k in sorted(rest[0]):
            branch((*selected, k), [s for s in rest if k not in s])

    branch((), sorted(cycles, key=lambda g: (len(g), sorted(g))))
    return sorted(found)


def minplus(arcs, drop, n):
    # Dense elimination with integer costs and a finite sentinel exceeding
    # any shortest simple path sum. Do not mix infinity with real values.
    infinity = (n + 1) * max(abs(r[2]) for r in arcs) + 1
    d = [[infinity] * n for _ in range(n)]
    for i in range(n):
        d[i][i] = 0
    for i, j, h, k in arcs:
        if k not in drop and h < d[i][j]:
            d[i][j] = h
    for k, through in enumerate(d):
        for a in d:
            if a[k] == infinity:
                continue
            for j, v in enumerate(through):
                if v != infinity and a[k] + v < a[j]:
                    a[j] = a[k] + v
    check(all(d[i][i] == 0 for i in range(n)))
    return {
        (i, j): (-d[j][i], d[i][j]) if d[i][j] != infinity else None
        for i, j in combinations(range(n), 2)
    }


def check_plans(rows, models, plans):
    unit = lcm(2, *(v.denominator for a, b, v in rows.values()))
    nodes = sorted({a for a, b, v in rows.values()})
    nums = {k: i for i, k in enumerate(nodes)}
    arcs = [(nums[a], nums[b], int(unit * v), k) for (k, sign), (a, b, v) in rows.items()]
    all_pairs = list(combinations(range(len(nodes)), 2))
    spans = defaultdict(Counter)
    free = defaultdict(Counter)
    for pattern, n in models.items():
        bounds = minplus(arcs, pattern, len(nodes))
        for pair, z in bounds.items():
            spans[pair][z] += n
            free[pair][z] += 1
    for item in plans:
        check(item["checked"] == len(all_pairs))
        slack = rc.f(item["error"]) * unit
        check(slack.denominator == 1)
        eps = int(slack)
        for tag, op in (("concrete", spans), ("patterns", free)):
            truth = item[tag]
            scores = {}
            signed = 0
            for pair in all_pairs:
                ranges = op[pair]
                # A worst reply is an interval's left endpoint, where all
                # points at a tied right endpoint are still allowed.
                by_left = Counter()
                by_right = Counter()
                for z, m in ranges.items():
                    if z is not None:
                        by_left[z[0] - eps] += m
                        by_right[z[1] + eps] += m
                rights = sorted(by_right)
                past = [0]
                for t in rights:
                    past.append(past[-1] + by_right[t])
                prefix = largest = ranges[None]
                at = None
                for x, n in sorted(by_left.items()):
                    prefix += n
                    compatible = prefix - past[bisect_left(rights, x)]
                    if compatible > largest:
                        largest, at = compatible, x
                if not ranges[None] and (max(rights) < 0 or min(by_left) > 0):
                    signed += 1
                total = sum(ranges.values())
                check(total == truth["total"])
                scores[pair] = (total - largest, at)
            top = max(v[0] for v in scores.values())
            best = [
                (nodes[i], nodes[j], F(t, unit))
                for (i, j), (gain, t) in scores.items()
                if gain and gain == top
            ]
            check(
                (top, sum(v[0] > 0 for v in scores.values()), signed)
                == (truth["guaranteed_exclusions"], truth["informative"], truth["one_sign"])
            )
            check(
                best == [(r["minus"], r["plus"], rc.f(r["most_ambiguous"])) for r in truth["best"]]
            )


def verify_kind(rows, arcs, kind, q):
    groups = q["groups"]
    check(q["constraints"] == len(groups) == len(rows) and groups.keys() == rows.keys())
    if kind != "report":
        check(
            groups == {k: ([k] if kind == "comparison" else sorted(r[:2])) for k, r in rows.items()}
        )
    effect = defaultdict(set)
    for label, sets in groups.items():
        for s in sets:
            effect[s].add(label)
    bundles = defaultdict(list)
    for s, g in effect.items():
        bundles[tuple(sorted(g))].append(s)
    check(q["entities"] == len(effect))
    reps = {min(v): sorted(v) for v in bundles.values()}
    check(q["equivalent"] == reps)
    necessary = []
    for cert in q["conflicts"]:
        steps = cert["walk"]
        check(rc.walk(arcs, steps) == rc.f(cert["weight"]) < 0)
        ids = {k for k, _ in steps}
        necessary.append({s for s in reps if not ids.isdisjoint(effect[s])})
    covers = enumerate_sets(necessary, q["minimum"])
    check([list(z) for z in covers] == q["repairs"] and len(covers) > 0)
    check({len(z) for z in covers} == {q["minimum"]})
    check(q["counts"] == Counter(i for row in covers for i in row))
    check(q["necessary"] == sorted(set.intersection(*map(set, covers))))
    weights = [prod(len(reps[k]) for k in row) for row in covers]
    check(weights == q["multiplicity"] and sum(weights) == q["number"])
    hits = Counter()
    configs = Counter()
    for row, n in zip(covers, weights, strict=True):
        for key in row:
            for actual in reps[key]:
                hits[actual] += n // len(reps[key])
        removed = frozenset().union(*(effect[key] for key in row))
        if row == covers[0]:
            rc.check_fit(rc.system(rows, F(1, 2), omitted=removed), q["potential"])
        configs[removed] += n
    check(q["mandatory_ids"] == sorted(k for k, v in hits.items() if v == sum(weights)))
    check(q["id_counts"] == hits)
    check_plans(arcs, configs, q["designs"])
    return {
        "minimum": q["minimum"],
        "choices": sum(weights),
        "distinct_retained_tables": len(configs),
        "necessary": q["mandatory_ids"],
    }


def audit():
    plan, answer = bc.load("prediction"), bc.load("outcome")
    values = {
        row["row"]: row["reply"] for role in ("primary", "diagnostics") for row in answer[role]
    }
    rows = rc.records(rc.SHEET)
    rows.update({f"q{j}": bc.contrast(row, values[j]) for j, row in enumerate(plan["rows"], 1)})
    check(rows == rc.records(SHEET))
    file = bc.load("faults")
    check(sha256(SHEET.read_bytes()).hexdigest() == file["input"])
    arcs = rc.system(rows, F(1, 2))
    return {
        "schema": "closure-fault-check/1",
        "sets": {k: verify_kind(rows, arcs, k, v) for k, v in file["results"].items()},
    }


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
