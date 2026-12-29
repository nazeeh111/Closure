"""How many additional detections could erase the 7 MHz inverse ordering?

Exploration after 012. Reclassifications are hypothetical. We never edit files,
infer a recovered signal, change eligibility or save individual GIRO values.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from itertools import combinations
from math import comb

from closure import detection_limits as limits
from closure import soundings

from . import data
from . import ion_contrast as analysis

# Date indices start on 15 February. The three orders in the first search were
# located by trying deterministic shuffles. They affect construction only.
ORDER = tuple(range(20))
SEARCH = {
    "Millstone": (
        5,
        (1, 0),
        (
            (14, 11, 5, 6, 19, 8, 9, 12, 16, 2, 10, 4, 17, 7, 3, 0, 15, 13, 1, 18),
            (16, 1, 14, 0, 9, 11, 6, 3, 8, 13, 5, 12, 18, 10, 15, 2, 7, 17, 4, 19),
            (1, 2, 10, 14, 4, 15, 16, 7, 17, 19, 8, 5, 11, 0, 18, 12, 13, 6, 9, 3),
        ),
    ),
    "Alpena": (5, (0, 1), (ORDER,)),
    "joint": (6, (1, 1), (ORDER, ORDER)),
}


def build():
    rows, streams, target, _ = analysis.load()
    activity = analysis.activity(rows, streams)
    keys = []
    groups = [{} for _ in analysis.HIGH]
    for i, d in enumerate(analysis.DAYS):
        day = [[] for _ in range(22)]
        for t, f, k in streams[d]:
            if 12 * 3600 <= t < 23 * 3600 and f in analysis.CHANNELS and k is None:
                day[t // 1800 - 24].append((t, f))
        keys.append(day)
        for j, t in enumerate(analysis.HIGH):
            if "balanced" not in activity.get((d, t), {}):
                continue
            a, b = (target(d, t, s) for s in soundings.STATIONS)
            if a is None or b is None:
                continue
            count = rows[d, t]["detections"]
            if count + len(day[j]) + len(day[j + 1]) != 33:
                raise ValueError("bad support for added detections")
            groups[j][i] = (count, a, b)
    return keys, groups


def signed(a, b):
    return (a > b) - (a < b)


def construct(groups, keys, cap, weights, orders):
    """Find a witness by optimizing one date at a time. Feasibility is enough."""
    plan = [(0,) * 22 for _ in keys]
    for order in orders:
        if sorted(order) != list(ORDER):
            raise ValueError("invalid day sweep")
        for i in order:
            gains = [[0] * (cap + 1) for group in groups]
            for t, group in enumerate(groups):
                if i not in group:
                    continue
                count, a, b = group[i]
                for j, (v, c, d) in group.items():
                    if i == j:
                        continue
                    weight = weights[0] * signed(a, c) + weights[1] * signed(b, d)
                    other = v + plan[j][t] + plan[j][t + 1]
                    for amount in range(cap + 1):
                        gains[t][amount] += weight * signed(count + amount, other)
            plan[i] = limits.best_day(gains, [len(g) for g in keys[i]], cap)
    return [list(row) for row in plan]


def verify(groups, keys, cap, plan):
    """Materialize actual non-detection keys locally and check both memberships."""
    if len(plan) != len(keys) or len(groups) != len(analysis.HIGH):
        raise ValueError("incomplete schedule")
    extras = set()
    for i, day in enumerate(plan):
        for choices, n in zip(keys[i], day, strict=True):
            if type(n) is not int or not 0 <= n <= len(choices):
                raise ValueError("unknown or unavailable non-detection")
            for t, f in choices[:n]:
                extras.add((i, t, f))
    if len(extras) != sum(map(sum, plan)):
        raise ValueError("repeated selection")
    results = [0, 0]
    usage = Counter()
    peak = 0
    for t, group in zip(analysis.HIGH, groups, strict=True):
        blocks = Counter()
        for key in extras:
            i, sec, _ = key
            if t - 3600 <= sec < t:
                blocks[i] += 1
                if i in group:
                    usage[key] += 1
        peak = max(peak, max(blocks.values(), default=0))
        if peak > cap:
            raise ValueError("overlapping hour exceeds budget")
        for i, j in combinations(group, 2):
            votes = signed(group[i][0] + blocks[i], group[j][0] + blocks[j])
            for k in (0, 1):
                results[k] += votes * signed(group[i][k + 1], group[j][k + 1])
    if len(usage) != len(extras):
        raise ValueError("unnecessary changes outside the comparison schedule")
    return {
        "cap": cap,
        "peak": peak,
        "unique_added": len(extras),
        "in_two_scored_windows": sum(n == 2 for n in usage.values()),
        "margins": results,
        "added_key_sha256": hashlib.sha256(data.canonical(sorted(extras)).encode()).hexdigest(),
        "hypothetical_half_hours": plan,
    }


def study():
    keys, groups = build()
    upper = {}
    for cap in range(7):
        sums = [0, 0, 0]
        for group in groups:
            values = limits.upper(*zip(*group.values(), strict=True), trials=33, cap=cap)
            for j, v in enumerate(values):
                sums[j] += v
        upper[str(cap)] = sums
    if max(upper["4"][:2]) >= 0 or upper["5"][2] >= 0:
        raise ValueError("failed impossibility certificate")
    witnesses = {}
    for name, (cap, weights, orders) in SEARCH.items():
        plan = construct(groups, keys, cap, weights, orders)
        r = verify(groups, keys, cap, plan)
        if any(active and r["margins"][j] <= 0 for j, active in enumerate(weights)):
            raise ValueError("failed reversal")
        witnesses[name] = r
    return {
        "schema": "closure-count-floor/1",
        "status": "after reveal, synthetic edits only",
        "dates": list(analysis.DAYS),
        "starting_utc": "12:00",
        "bin_seconds": 1800,
        "stations": list(soundings.STATIONS),
        "rows": sum(map(len, groups)),
        "pairs": sum(comb(len(g), 2) for g in groups),
        "counts_per_utc": [len(g) for g in groups],
        "relaxed_upper_first_second_sum": upper,
        "corrections": witnesses,
    }


if __name__ == "__main__":
    data.write(data.EVIDENCE / "count-floor.json", study())
