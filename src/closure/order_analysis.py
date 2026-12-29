"""Order comparisons with attainable examples, recovery design and one bad label.

The research implementation in rank_gap.py is a small direct oracle. Here a
sparse difference array per candidate avoids re-solving at every possible answer.
All inputs are exact integers on one scale per column. Results are in half-pairs.
"""

from __future__ import annotations

from itertools import accumulate
from math import comb


def sign(x, y):
    return (x > y) - (x < y)


def shifts(curve):
    """Changes of conditioned range at a gap, for each nonzero comparison weight.

    After observing row j, row i must lie either before j or after. For fixed
    signed weight, the corresponding maximum and minimum each move monotonically
    over at most twice the absolute weight. There are at most eight unit jumps.
    """
    left_min = list(accumulate(curve, min))
    left_max = list(accumulate(curve, max))
    right_min = list(accumulate(reversed(curve), min))[::-1]
    right_max = list(accumulate(reversed(curve), max))[::-1]
    width = left_max[-1] - left_min[-1]
    moves = {}
    for w in (-2, -1, 1, 2):
        events = []
        last = width
        for k in range(len(curve)):
            new = max(left_max[k] - w, right_max[k] + w) - min(left_min[k] - w, right_min[k] + w)
            if last != new:
                events.append((k, new - last))
                last = new
        moves[w] = events
    return moves, left_min, left_max, right_min, right_max


def analyze(a, b, y):
    """Return sharp limits, rank witnesses, recoveries and replacement challenges.

    A replacement may be a different value at any one measured outcome. Its
    forecast stays fixed. It participates in every comparison using that row.
    """
    n = len(y)
    if n != len(a) or n != len(b) or not n:
        raise ValueError("need matching data for two predictors and a reference")
    if any(type(v) is not int for col in (a, b) for v in col) or any(
        v is not None and type(v) is not int for v in y
    ):
        raise ValueError("expected integer ranks, with None only in the reference")

    known = [i for i, v in enumerate(y) if v is not None]
    unknown = [i for i, v in enumerate(y) if v is None]
    where = {v: k for k, v in enumerate(sorted({y[i] for i in known}))}
    rank = [where[v] if v is not None else None for v in y]

    def weight(i, j):
        return sign(a[i], a[j]) - sign(b[i], b[j])

    incident = [[0, 0] for _ in y]
    ka = kb = 0
    start = [0] * n
    replace = [[0, 0] for _ in y]
    gaps = {}
    # For an observed row, allow its reference to take any value while
    # preserving the order of every other observation.
    for i in known:
        block = [0] * len(where)
        actual = 0
        for j in known:
            av, bv = sign(a[i], a[j]), sign(b[i], b[j])
            w = av - bv
            block[rank[j]] += w
            direction = sign(rank[i], rank[j])
            actual += direction * w
            incident[i][0] += abs(w) + direction * w
            incident[i][1] += abs(w) - direction * w
            if i > j:
                ka += 1 + av * direction
                kb += 1 + bv * direction
        current = -sum(block)
        lo = hi = current
        for v in block:
            current += 2 * v
            lo = min(lo, current)
            hi = max(hi, current)
        replace[i] = [lo - actual, hi - actual]
    bottom = top = ka - kb
    delta = {j: {} for j in unknown}
    for i in unknown:
        block = [0] * len(where)
        for j in known:
            block[rank[j]] += weight(i, j)
        line = [-sum(block)]
        for v in block:
            line.append(line[-1] + 2 * v)
        lo, hi = min(line), max(line)
        bottom += lo
        top += hi
        start[i] -= hi - lo
        gaps[i] = (line.index(lo), line.index(hi))
        changes, pmin, pmax, smin, smax = shifts(line)
        for j in known:
            # Free j, removing its step at rank r and adding an unknown pair.
            w = weight(i, j)
            if not w:
                continue
            incident[j][0] += 2 * abs(w)
            incident[j][1] += 2 * abs(w)
            r = rank[j]
            replace[j][0] += min(pmin[r] + w, smin[r + 1] - w) - lo - abs(w)
            replace[j][1] += max(pmax[r] + w, smax[r + 1] - w) - hi + abs(w)
        for j in unknown:
            w = weight(i, j)
            if not w:
                continue
            if i < j:
                top += abs(w)
                bottom -= abs(w)
            start[j] -= 2 * abs(w)
            steps = delta[j]
            for k, d in changes[w]:
                steps[k] = steps.get(k, 0) + d

    recover = []
    for j in unknown:
        # The first possible gap is zero. Apply jumps there before testing it.
        v = start[j]
        delta[j].setdefault(0, 0)
        worst = None
        for k, d in sorted(delta[j].items()):
            v += d
            if worst is None or v > worst:
                worst = v
                gap = k
        if worst > 0 or worst < bottom - top:
            raise ArithmeticError("invalid range after recovery")
        recover.append([j, -worst, gap])

    def witness(side):
        values = [0] * n
        # Insert missing values strictly inside gaps in a compatible order.
        step = len(unknown) + 1
        for i in known:
            values[i] = (rank[i] + 1) * step
        ordered = sorted(unknown, key=lambda i: (a[i], -b[i], i), reverse=side == 0)
        for q, i in enumerate(ordered, 1):
            values[i] = gaps[i][side] * step + q
        unique = {v: k for k, v in enumerate(sorted(set(values)), 1)}
        return [unique[v] for v in values]

    result = {
        "observations": len(known),
        "incident": incident,
        "eligible": n,
        "pairs": comb(len(known), 2),
        "all_pairs": comb(n, 2),
        "score_a": ka,
        "score_b": kb,
        "limits": [bottom, top],
        "orders": [witness(0), witness(1)],
        "recoveries": sorted(recover, key=lambda r: (-r[1], r[0])),
        "replacements": [[i, bottom + replace[i][0], top + replace[i][1]] for i in known],
    }
    return result
