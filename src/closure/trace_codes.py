"""Sensitivity of a numerical Doppler slope to a monotone calibration curve.

The sign of the registered statistic is fixed by a sign-preserving
calibration. This module asks when a numerical slope could disagree.
"""

from __future__ import annotations

from . import trace_sign


def compare(values):
    """Contrast and explicit ordered recodings of signed integer Doppler levels.

    Each used code maps to a common value across this sweep. The order
    and the signs are preserved. The tie vote uses the original signs.
    """
    if not values or any(type(x) is not int or not x for x in values.values()):
        raise ValueError("expected nonzero integer Doppler levels")
    trace_sign.leverage(values)
    n = len(values)
    center = sum(values)
    levels = sorted(set(values.values()))
    coefficient = dict.fromkeys(levels, 0)
    vote = 0
    for f, x in values.items():
        coefficient[x] += center - n * f
        vote -= trace_sign.sign(x)
    total = 0
    cuts = []
    for code in levels[:-1]:
        total -= coefficient[code]
        cuts.append(total)

    def decision(numbers):
        q = sum(coefficient[x] * y for x, y in zip(levels, numbers, strict=True))
        return trace_sign.sign(q) or trace_sign.sign(vote)

    sign_only = decision([trace_sign.sign(x) for x in levels])
    witnesses = {}
    for d in (-1, 1):
        if any(d * c > 0 for c in cuts):
            # Give one positive oriented cut more weight than all
            # opposing contributions can have at unit spacing.
            at = max(range(len(cuts)), key=lambda i: d * cuts[i])
            gaps = [1] * len(cuts)
            gaps[at] += 1 + sum(map(abs, cuts)) // abs(cuts[at])
            edges = [0]
            for g in gaps:
                edges.append(edges[-1] + 2 * g)
            j = sum(x < 0 for x in levels)
            pivot = edges[j - 1] + 1 if j else -1
            translated = [x - pivot for x in edges]
            if decision(translated) != d:
                raise AssertionError("invalid recoding")
            witnesses["increase" if d > 0 else "decrease"] = translated
    return {
        "codes": levels,
        "signed": sign_only,
        "numeric": decision(levels),
        "cuts": cuts,
        "fixed": (None if len(witnesses) == 2 else decision(levels)),
        "examples": witnesses,
    }
