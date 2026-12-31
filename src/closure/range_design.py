"""Conditional recovery of unscored ionogram comparisons.

Leave decisions and measured cells untouched. Ask which absent counterparts
could *guarantee* a median direction after reaching the required pair count.
No assumed values are added to an observing record.
"""

from __future__ import annotations

from itertools import combinations
from math import comb

from . import trace_budget

LOW = 100_000_000
HIGH = 900_000_000
MINIMUM = 16
SPAN = 500_000


def double_median(xs):
    v = sorted(xs)
    return v[(len(v) - 1) // 2] + v[len(v) // 2]


def interval(left, right):
    """Outer and inner limits in half-mm at exactly 16 matched frequencies.

    Outer encloses the median for all placements and all revealed values.
    Inner lies in the attainable median interval for every placement,
    provided the same 16 matched frequencies meet the span requirement.
    """
    common = left.keys() & right.keys()
    deficit = MINIMUM - len(common)
    if deficit <= 0:
        raise ValueError("expected fewer than 16 existing matches")
    candidates = sorted(left.keys() | right.keys())
    if len(candidates) < MINIMUM:
        raise ValueError("too few measured endpoints to reach 16 pairs")
    if not all(LOW <= r <= HIGH for a in (left, right) for r in a.values()):
        raise ValueError("ranges must be between 100 and 900 km in mm")
    widths = [
        candidates[i] - candidates[i - MINIMUM + 1] for i in range(MINIMUM - 1, len(candidates))
    ]
    observed = [right[f] - left[f] for f in common]
    bounds = [LOW - left[f] for f in left.keys() - right.keys()] + [
        right[f] - HIGH for f in right.keys() - left.keys()
    ]
    spread = HIGH - LOW
    # The median is nondecreasing in each coordinate. Sort possible
    # lower endpoints to optimize both extremes over placements.
    least = sorted(bounds)[:deficit]
    greatest = sorted(bounds, reverse=True)[:deficit]
    outer = [
        double_median(observed + least),
        double_median(observed + [x + spread for x in greatest]),
    ]
    inner = [
        double_median(observed + greatest),
        double_median(observed + [x + spread for x in least]),
    ]
    certain = 1 if outer[0] > 0 else -1 if outer[1] < 0 else 0
    return {
        "matched": len(common),
        "cost": deficit,
        "outer": outer,
        "inner": inner,
        "direction": certain,
        "both_signs_every_placement": inner[0] < 0 < inner[1],
        "least_span_hz": min(widths),
    }


def _adjacent(j):
    return j % 96 != 95


def _options(v, j):
    a, b = v[j], v[j + 1]
    before = v.get(j - 1, {}) if _adjacent(j - 1) else {}
    after = v.get(j + 2, {}) if _adjacent(j + 1) else {}
    choices = [(f in after, j + 1, f) for f in sorted(a.keys() - b.keys())]
    choices.extend((f in before, j, f) for f in sorted(b.keys() - a.keys()))
    return sorted(choices, key=lambda t: t[0])


def proposals(v, rows):
    """Catalog only previously unscored, issued comparisons with missing ranges."""
    result = []
    for r in rows:
        j = r["slot"]
        if not (r["sign"] and r["sign"]["direction"]) or r["truth"] is not None:
            continue
        if j not in v or j + 1 not in v:
            raise ValueError("a missing whole scan requires a separate acquisition model")
        bounds = interval(v[j], v[j + 1])
        if bounds["least_span_hz"] < SPAN:
            raise ValueError("some candidate layouts require a span-specific optimization")
        if not bounds["direction"] and not bounds["both_signs_every_placement"]:
            raise ValueError("some placements need a distinct analysis")
        isolated = sum(not overlap for overlap, *_ in _options(v, j))
        result.append({"slot": j, **bounds, "isolated_available": isolated})
    return result


def construction(v, chosen):
    """Realize one addition per missing pair. Check all neighboring intersections."""
    cells = []
    for j in chosen:
        count = MINIMUM - len(v[j].keys() & v[j + 1].keys())
        for _, t, f in _options(v, j)[:count]:
            cells.append((t, f))
    if len(cells) != len(set(cells)):
        raise ValueError("the construction reuses a measurement")
    keys = {j: set(fs) for j, fs in v.items()}
    for t, f in cells:
        if f in keys[t]:
            raise ValueError("cannot replace a measurement")
        keys[t].add(f)
    collateral = []
    for j in sorted(keys):
        if not _adjacent(j) or j + 1 not in keys:
            continue
        old = v[j].keys() & v[j + 1].keys()
        new = keys[j] & keys[j + 1]
        if j in chosen:
            if (
                len(new) != MINIMUM
                or not new <= v[j].keys() | v[j + 1].keys()
                or max(new) - min(new) < SPAN
            ):
                raise ValueError("construction does not reach exactly 16 one-sided pairs")
        elif new != old:
            if len(new) >= MINIMUM:
                raise ValueError("recovery interferes with another comparison")
            collateral.append([j, len(old), len(new)])
    return {"cells": [list(x) for x in cells], "collateral": collateral}


def _score(series, chosen, pool):
    q = trace_budget.altered_scores(series, {j: pool[j]["direction"] for j in chosen})
    q["pass"] = q["margin"] >= 0 and 5 * q["hits"] >= 3 * q["n"]
    return q


def search(v, rows, limit=200_000):
    """Exact set search when all certain intervals can be repaired independently.

    A joint construction for the entire pool certifies feasibility of all
    subsets only if no additional edge appears due to scoring two neighbors.
    Check the selected witnesses directly as well.
    """
    series = trace_budget.series(rows)
    options = proposals(v, rows)
    pool = {r["slot"]: r for r in options if r["direction"]}
    for j in pool:
        if j + 1 in pool and (v[j].keys() & v[j + 2].keys()) - v[j + 1].keys():
            raise ValueError("one cell could fill two deficits. Need a coupled cost search")
    full = construction(v, list(pool))
    # Explicit monotonicity check. Selected intervals still have all their
    # own pairs if other requests are removed. Unselected ones must remain
    # unsupported even with every other request.
    for j in pool:
        construction(v, [k for k in pool if k != j])
    days = [0] * (len(rows) // 96)
    for r in rows:
        days[r["slot"] // 96] += int(r["paired"])
    minimum = max(0, 100 - sum(days))
    if sum(comb(len(pool), i) for i in range(minimum, len(pool) + 1)) > limit:
        raise ValueError("too many recovery choices for exhaustive search")
    best = {}
    essential = None
    sizes = []
    for n in range(minimum, len(pool) + 1):
        eligible = passes = 0
        for indices in combinations(pool, n):
            counts = days.copy()
            for j in indices:
                counts[j // 96] += 1
            if sum(k >= 24 for k in counts) < 2:
                continue
            eligible += 1
            q = _score(series, indices, pool)
            cost = sum(pool[j]["cost"] for j in indices)
            label = "meets" if q["pass"] else "misses"
            if q["pass"]:
                passes += 1
                essential = set(indices) if essential is None else essential.intersection(indices)
            if label not in best or (cost, indices) < best[label]:
                best[label] = (cost, indices)
        sizes.append({"add": n, "eligible": eligible, "meets": passes})
    plans = {}
    for label, (cost, indices) in best.items():
        example = construction(v, indices)
        if len(example["cells"]) != cost:
            raise AssertionError("inconsistent recovery count")
        plans[label] = {
            "cost": cost,
            "slots": list(indices),
            "score": _score(series, indices, pool),
            **example,
        }
    return {
        "candidates": options,
        "schedules": sizes,
        "required_for_pass": sorted(essential or ()),
        "plans": plans,
        "all_certain": {
            "slots": list(pool),
            "cost": len(full["cells"]),
            "score": _score(series, list(pool), pool)
            if sum(days) + len(pool) >= 100
            and sum(
                count + sum(j // 96 == day for j in pool) >= 24 for day, count in enumerate(days)
            )
            >= 2
            else None,
            **full,
        },
    }
