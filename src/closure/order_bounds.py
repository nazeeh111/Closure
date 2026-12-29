"""Order agreement with unmeasured outcomes, measured in half-pair units.

Each correct order scores two, a tied prediction or target scores one, and a
reversal scores zero. The unobserved outcomes range freely over a real line.
"""

from __future__ import annotations

import math
from collections import Counter
from itertools import combinations


def sign(x, y):
    return int(x > y) - int(x < y)


def count(predicted, observed):
    """Count scores, including both kinds of ties."""
    if len(predicted) != len(observed) or not 1 <= len(observed) <= 100:
        raise ValueError("expected 1 to 100 matched rows, including unknown responses")
    if any(type(x) not in (float, int) or not math.isfinite(x) for x in predicted):
        raise ValueError("invalid forecast")
    if any(
        x is not None and (type(x) not in (float, int) or not math.isfinite(x)) for x in observed
    ):
        raise ValueError("invalid target")
    seen = [j for j, y in enumerate(observed) if y is not None]
    ties = right = wrong = 0
    for j, k in combinations(seen, 2):
        v = sign(predicted[j], predicted[k]) * sign(observed[j], observed[k])
        ties += v == 0
        right += v == 1
        wrong += v == -1
    return {
        "predictions": len(observed),
        "seen": len(seen),
        "pairs": math.comb(len(seen), 2),
        "right": right,
        "reversed": wrong,
        "ties": ties,
        "score2": right * 2 + ties,
        "total_pairs": math.comb(len(observed), 2),
    }


def ranks(obs):
    """Leave space between and around the distinct measured ranks."""
    scale = {y: 2 * j + 1 for j, y in enumerate(sorted({v for v in obs if v is not None}))}
    return [None if y is None else scale[y] for y in obs]


def upper(x, y, base):
    """Maximize contribution of the missing values by monotone insertion."""
    missing = sorted((i for i, v in enumerate(y) if v is None), key=x.__getitem__)
    present = sorted((i for i, v in enumerate(y) if v is not None), key=y.__getitem__)
    # With missing responses ordered by prediction, each missing-missing
    # pair agrees unless the predictions are tied.
    extra = 2 * math.comb(len(missing), 2) - sum(
        math.comb(n, 2) for n in Counter(x[i] for i in missing).values()
    )
    gaps = 1 + len({y[j] for j in present})
    scores = [base + extra] * gaps
    for i in missing:
        inc = [0] * gaps
        start = 0
        for j in present:
            direction = sign(x[i], x[j])
            start += 1 - direction
            inc[(y[j] + 1) // 2] += 2 * direction
        best = scores[0]
        for w in range(gaps):
            best = max(best, scores[w])
            start += inc[w]
            scores[w] = best + start
    return max(scores)


def interval(predicted, observed):
    """Sharp attainable limits on the total score for the supplied schedule."""
    audit = count(predicted, observed)
    ys = ranks(observed)
    hi = upper(predicted, ys, audit["score2"])
    lo = 2 * audit["total_pairs"] - upper(
        [-x for x in predicted], ys, 2 * audit["pairs"] - audit["score2"]
    )
    return {**audit, "min2": lo, "max2": hi}


def next_observation(predicted, observed):
    """Worst residual uncertainty after recovering one missing target.

    Each row represents one available action. Every distinct existing tie
    and every open interval between them is an allowed new outcome.
    """
    if len(predicted) > 32:
        raise ValueError("observation design supports at most 32 entries")
    baseline = interval(predicted, observed)
    ys = ranks(observed)
    chosen = []
    for i, v in enumerate(ys):
        if v is not None:
            continue
        worst = -1
        for point in range(max([0, *[u + 1 for u in ys if u is not None]]) + 1):
            trial = ys[:]
            trial[i] = point
            result = interval(predicted, trial)
            worst = max(worst, result["max2"] - result["min2"])
        chosen.append(
            {
                "row": i,
                "remaining2": worst,
                "guaranteed_reduction2": baseline["max2"] - baseline["min2"] - worst,
            }
        )
    return sorted(chosen, key=lambda a: (-a["guaranteed_reduction2"], a["row"]))
