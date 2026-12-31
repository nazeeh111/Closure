"""Reconstruct the three-reversal guarantee and a four-reversal counterexample.

This checker avoids dynamic programming. Enumerate entire missing runs
between known directions, then bound the effect of every label reversal
by its largest possible effect on two adjacent comparisons.
"""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "evidence"


def need(v):
    if not v:
        raise ValueError("inconsistent trace sensitivity evidence")


def margin(p, c, y):
    if p == 0 or y == 0:
        return 0
    return 20 * (p == y) - (10 if c == 0 else 20 * (c == y)) - 1


def history(day, orientation):
    """The value before the first sounder interval of each day is always unknown."""
    boundaries = [-1] + [i for i, r in enumerate(day) if r[-1]]
    total = 0
    for a, b in zip(boundaries, [*boundaries[1:], len(day)], strict=True):
        size = b - a - 1
        need(size <= 5)
        previous = 0 if a == -1 else day[a][-1]
        outcomes = (day[b][-1],) if b < len(day) else ()
        costs = []
        for fill in product((-1, 0, 1), repeat=size):
            values = (previous,) + fill + outcomes
            costs.append(
                sum(
                    margin(day[a + q][1], orientation * values[q - 1], values[q])
                    for q in range(1, len(values))
                )
            )
        total += min(costs)
    return total


def rotations(day):
    issued = [r for r in day if r[1]]
    holes = [j for j, r in enumerate(issued) if not r[-1]]
    lowest = [10**9] * 6
    for code in range(2 ** len(holes)):
        omit = {j for i, j in enumerate(holes) if (code >> i) & 1}
        actual = [r for j, r in enumerate(issued) if j not in omit]
        for k, d in enumerate((-12, -8, -4, 4, 8, 12)):
            i = d % len(actual)
            shifted = actual[i:] + actual[:i]
            value = 0
            for r, q in zip(actual, shifted, strict=True):
                value += min(margin(r[1], q[1], v) for v in ([r[-1]] if r[-1] else [-1, 1]))
            lowest[k] = min(value, lowest[k])
    return 2 ** len(holes), lowest


def audit():
    local = json.loads((E / "trace-outcome.json").read_bytes())["local"]
    sensitivity = json.loads((E / "trace-sensitivity.json").read_bytes())
    items = [
        (
            r["slot"],
            (r["sign"] or {}).get("direction", 0),
            (r["sign"] or {}).get("vote", 0),
            r["truth"] or 0,
        )
        for r in local["rows"]
        if r["slot"] % 96 != 95
    ]
    days = [items[n : n + 95] for n in range(0, 380, 95)]
    need(len(days) == 4 and len(items) == 380)
    data = sensitivity["label_budget"]
    coverage = sum(p != 0 for _, p, _, _ in items)
    measured = sum(bool(y and p) for _, p, _, y in items)
    need((coverage, measured) == (363, 341))
    need(min(sum(bool(p and y) for _, p, _, y in d) for d in days) >= 24)
    prior = [sum(history(d, k) for d in days) for k in (1, -1)]
    counts, shifts = zip(*(rotations(t) for t in days), strict=True)
    need(list(counts) == data["calendar_counts"])
    plain = []
    for control in (1, -1, 0):
        plain.append(
            sum(
                min(margin(p, control or v, z) for z in ([y] if y else (-1, 0, 1)))
                for _, p, v, y in items
            )
        )
    hits = sum(p == y and p != 0 for _, p, _, y in items)
    need(hits == 241)
    for k, q in enumerate(data["bounds"][:4]):
        need(q["changes"] == k)
        need(q["accuracy"] == 20 * (hits - k) - 12 * coverage)
        need(q["rotations"] == [sum(v) - 40 * k for v in zip(*shifts, strict=True)])
        need([q["up"], q["down"], q["vote"]] == [s - 40 * k for s in plain])
        need(min(q["accuracy"], q["up"], q["down"], q["vote"], *q["rotations"]) >= 0)
        # A changed label costs at most 40 in its own score and
        # at most 20 as a control for the following reading.
        need(min(prior) - 60 * k >= 0)
        need(
            q["certified"]
            and q["repeat"] >= prior[0] - 60 * k
            and q["reverse"] >= prior[1] - 60 * k
        )
    case = data["first_history_failure"]
    z = dict(case["changed"])
    need(
        len(z) == len(case["changed"])
        and set(z) <= {r[0] for r in items}
        and set(z.values()) <= {-1, 1}
    )
    flips = [j for j, _, _, t in items if t and t != z.get(j, t)]
    need(flips == case["flips"] and len(flips) == case["budget"] == 4)
    changed = {j: z.get(j, y) for j, _, _, y in items}
    yes = [(p, changed[j], changed.get(j - 1, 0)) for j, p, _, _ in items if p and changed[j]]
    n = len(yes)
    good = sum(p == y for p, y, _ in yes)
    prev = sum(1 if not c else 2 * int(c == y) for _, y, c in yes)
    need(
        n == case["outcome"]["n"]
        and good == case["outcome"]["hits"]
        and prev == case["outcome"]["previous_half"]
    )
    need(10 * (2 * good - prev) - n == case["outcome"]["margin"] < 0)
    return {
        "schema": "closure-trace-budget-check/1",
        "guaranteed_reversals": 3,
        "failure_witness": flips,
        "calendars_by_day": list(counts),
        "history_minimum": prior,
        "four_changes": [n, good, prev],
        "minimum_twentieths_at_three_changes": min(prior) - 180,
    }


if __name__ == "__main__":
    result = audit()
    need(result == json.loads((E / "trace-budget-check.json").read_bytes()))
    print(json.dumps(result, sort_keys=True))
