"""Stress an echo-count rule against missing detections on a fixed schedule.

All rows in a group use the same number of attempts. A correction changes a
non-detection to a detection. Scores are concordant minus discordant pairs,
with ties worth zero. The two outcomes share every change to the counts.
"""

from __future__ import annotations

import math
from itertools import combinations


def _valid(n):
    return type(n) is int or (type(n) is float and math.isfinite(n))


def _sign(a, b):
    return int(a > b) - int(a < b)


def _rows(counts, first, second):
    size = len(counts)
    if not (size == len(first) == len(second)):
        raise ValueError("every count requires two matched references")
    if any(type(c) is not int or c < 0 for c in counts):
        raise ValueError("invalid detection count")
    if not all(_valid(v) for ref in (first, second) for v in ref):
        raise ValueError("expected two complete finite reference series")
    return range(size)


def margins(counts, first, second):
    """Concordance minus discordance at each reference site."""
    domain = _rows(counts, first, second)
    a = b = 0
    for i, j in combinations(domain, 2):
        direction = _sign(counts[i], counts[j])
        a += direction * _sign(first[i], first[j])
        b += direction * _sign(second[i], second[j])
    return a, b


def upper(counts, first, second, *, trials, cap):
    """Exact one-slot maximum of M1, M2 and M1+M2, separately.

    For each row, the final integer count can range from the recorded
    count to min(count + cap, trials). Enumerate tie blocks in ascending
    order. A state records the set of rows already assigned to a count.
    The maxima of different objectives may require different assignments.
    """
    indices = _rows(counts, first, second)
    if type(trials) is not int or type(cap) is not int or not 0 <= cap <= trials <= 1024:
        raise ValueError("need integer 0 <= cap <= trials <= 1024")
    if any(c > trials for c in counts):
        raise ValueError("detections exceed attempts")
    if len(indices) > 64:
        raise ValueError("this exact calculation is for groups of at most 64 observations")
    weights = [
        [(_sign(first[i], first[j]), _sign(second[i], second[j])) for j in indices] for i in indices
    ]
    layer = {0: (0, 0, 0)}
    for h in range(trials + 1):
        due = sum(1 << i for i in indices if min(trials, counts[i] + cap) <= h)
        allowed = sum(1 << i for i in indices if counts[i] <= h)
        next_layer = {}
        # Rows with a choice to be assigned now, or at a later count.
        active = (allowed ^ due).bit_count()
        if active > 12:
            raise ValueError("more than 12 flexible rows at one count")
        for mask, value in layer.items():
            required = due & ~mask
            optional = allowed & ~(mask | due)
            known = [j for j in indices if mask & (1 << j)]
            # Every row entering at h ties every other entering row.
            # Only comparisons against earlier rows add a signed vote.
            effects = {
                1 << i: (sum(weights[i][j][0] for j in known), sum(weights[i][j][1] for j in known))
                for i in indices
                if (required | optional) & (1 << i)
            }
            selected = optional
            while True:
                block = required | selected
                new = mask | block
                a = b = 0
                while block:
                    bit = block & -block
                    x, y = effects[bit]
                    a += x
                    b += y
                    block ^= bit
                u, v, w = value
                candidate = u + a, v + b, w + a + b
                if new in next_layer:
                    p, q, r = next_layer[new]
                    candidate = max(p, candidate[0]), max(q, candidate[1]), max(r, candidate[2])
                next_layer[new] = candidate
                if not selected:
                    break
                selected = (selected - 1) & optional
        layer = next_layer
    return layer[(1 << len(indices)) - 1]


def best_day(gains, capacities, cap):
    """Optimize one day's shared half-hour additions against other fixed dates.

    gains[t][n] is the comparison score for adding n detections in hour t.
    Each hour uses two consecutive half-hours. Prefer fewer edits on a tie,
    then the lexicographically last sequence for reproducibility.
    """
    if not gains or type(cap) is not int or cap < 0 or len(gains) + 1 != len(capacities):
        raise ValueError("need one more half-hour bin than overlapping hours")
    if any(type(n) is not int or n < 0 for n in capacities):
        raise ValueError("invalid supply of non-detections")
    if any(len(row) != cap + 1 or not all(_valid(v) for v in row) for row in gains):
        raise ValueError("need a finite gain for every admissible correction count")
    layer = {n: (0, -n, (n,)) for n in range(min(cap, capacities[0]) + 1)}
    for values, room in zip(gains, capacities[1:], strict=True):
        layer = {
            n: max(
                (score + values[prev + n], cost - n, path + (n,))
                for prev, (score, cost, path) in layer.items()
                if prev + n <= cap
            )
            for n in range(min(cap, room) + 1)
        }
    return max(layer.values())[-1]
