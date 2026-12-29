"""Sharp pairwise score differences with missing outcomes shared by two predictors.

A correct ordering earns 1, a tie on either side 1/2, a reversal zero.
All quantities ending in 2 are totals in units of half a correct pair.
The construction and the one-observation minimax rule are in docs/joint-ranks.md.
"""

from __future__ import annotations

import math
from itertools import accumulate, combinations


def _sign(a, b):
    return int(a > b) - int(a < b)


def _valid(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _envelopes(curve):
    return (
        list(accumulate(curve, min)),
        list(accumulate(curve, max)),
        list(accumulate(reversed(curve), min))[::-1],
        list(accumulate(reversed(curve), max))[::-1],
    )


def _actions(curves, weight, remaining2, width2):
    """All worst residual widths, including replies tied with an existing value.

    Allowing either side of a new point in an open gap always dominates a tie.
    For each other unknown, the two halves of its score curve move by opposite
    amounts. Prefix and suffix extrema suffice, even for negative weights.
    """
    bounds = {i: _envelopes(f) for i, f in curves.items()}
    choices = []
    for j, answers in curves.items():
        fixed = remaining2 - 2 * sum(abs(weight(i, j)) for i in curves if i != j)
        span = [fixed] * len(answers)
        for i, (prev_lo, prev_hi, next_lo, next_hi) in bounds.items():
            if i == j:
                continue
            a = weight(i, j)
            for k in range(len(span)):
                lo = min(prev_lo[k] - a, next_lo[k] + a)
                hi = max(prev_hi[k] - a, next_hi[k] + a)
                span[k] += hi - lo
        worst = max(span)
        if worst > width2:
            raise ArithmeticError("conditioning enlarged the feasible interval")
        choices.append(
            {
                "row": j,
                "remaining2": worst,
                "guaranteed_reduction2": width2 - worst,
                "worst_gap": span.index(worst),
            }
        )
    return sorted(choices, key=lambda a: (-a["guaranteed_reduction2"], a["row"]))


def compare(first, second, outcomes, *, design=True, witnesses=False):
    """Compare two forecasts on one stratum of up to 100 rows.

    Each None in outcomes is a single free real number. Both models are
    evaluated against the same assignment. An optional witness is an integer
    encoding of a possible order, preserving all known ranks and ties.
    """
    n = len(first)
    if len(second) != n or len(outcomes) != n or not 1 <= n <= 100:
        raise ValueError("provide 1 to 100 matched forecasts, rivals and outcomes")
    if any(not _valid(v) for seq in (first, second) for v in seq):
        raise ValueError("forecast columns must be finite numbers")
    if any(v is not None and not _valid(v) for v in outcomes):
        raise ValueError("outcomes must be finite numbers or unknown")

    def weight(i, j):
        return _sign(first[i], first[j]) - _sign(second[i], second[j])

    known = [i for i, y in enumerate(outcomes) if y is not None]
    missing = [i for i, y in enumerate(outcomes) if y is None]
    ranks = {v: r for r, v in enumerate(sorted({outcomes[i] for i in known}))}
    bottom = top = measured = sum(
        weight(i, j) * _sign(outcomes[i], outcomes[j]) for i, j in combinations(known, 2)
    )
    free = sum(abs(weight(i, j)) for i, j in combinations(missing, 2))
    bottom -= free
    top += free
    curves = {}
    for i in missing:
        steps = [0] * len(ranks)
        for j in known:
            steps[ranks[outcomes[j]]] += weight(i, j)
        line = [-sum(steps)]
        for v in steps:
            line.append(line[-1] + 2 * v)
        curves[i] = line
        bottom += min(line)
        top += max(line)

    def witness(direction, expected):
        scale = len(missing) + 1
        values = [0] * n
        for i in known:
            values[i] = (1 + ranks[outcomes[i]]) * scale
        # A linear extension of the nonzero comparison weights, or its reverse.
        order = sorted(missing, key=lambda i: (first[i], -second[i], i), reverse=direction < 0)
        for offset, i in enumerate(order, 1):
            curve = curves[i]
            pos = curve.index(max(curve) if direction > 0 else min(curve))
            values[i] = pos * scale + offset
        check = sum(
            weight(i, j) * _sign(values[i], values[j]) for i, j in combinations(range(n), 2)
        )
        if check != expected:
            raise ArithmeticError("constructed order did not attain the claimed bound")
        return values

    result = {
        "predictions": n,
        "seen": len(known),
        "pairs": math.comb(len(known), 2),
        "total_pairs": math.comb(n, 2),
        "difference2": measured,
        "min2": bottom,
        "max2": top,
    }
    if witnesses:
        result.update(min_ranks=witness(-1, bottom), max_ranks=witness(1, top))
    if design:
        result["recoveries"] = _actions(curves, weight, 2 * free, top - bottom)
    return result
