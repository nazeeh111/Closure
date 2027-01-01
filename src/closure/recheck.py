"""Predict a previously unmeasured pair across bands and compare equal-size sets."""

from __future__ import annotations

from fractions import Fraction as F
from math import ceil, floor

from .mesh import exact


def project(interval, donor, ratio, error=F(1, 2)):
    """One new pair contrast. Each of its two reports per band may err by error."""
    d, s, e = map(exact, (donor, ratio, error))
    if s <= 0 or s == 1 or e < 0:
        raise ValueError("use two different positive references and a nonnegative error")
    a, b = interval
    if a is None or b is None:
        raise ValueError("unbounded offset for this pair")
    if exact(a) > exact(b):
        raise ValueError("inverted offset bounds")
    lo, hi = sorted([s * d + (1 - s) * a, s * d + (1 - s) * b])
    tolerance = 2 * e * (1 + s)
    return [ceil(lo - tolerance), floor(hi + tolerance)]


def coalesce(rows):
    intervals = []
    for a, b in sorted(rows):
        if b < a:
            continue
        if intervals and a <= intervals[-1][1] + 1:
            intervals[-1][1] = max(b, intervals[-1][1])
        else:
            intervals.append([a, b])
    return intervals


def nearest(center, n):
    """The n nearest whole hertz to center, breaking ties toward the lower reply."""
    if type(n) is not int or n < 1:
        raise ValueError("positive interval size required")
    low = ceil(exact(center) - F(n, 2))
    return [low, low + n - 1]


def predict(intervals, donor, ratio):
    if not intervals:
        raise ValueError("supply at least one offset interval")
    parts = [project(v, donor, ratio) for v in intervals]
    union = coalesce(parts)
    n = sum(b - a + 1 for a, b in union)
    if not n:
        raise ValueError("no admissible integer answers")
    overlap = max(0, min(v[1] for v in parts) - max(v[0] for v in parts) + 1)
    return {
        "bands": parts,
        "answers": union,
        "choices": n,
        "shared": overlap,
        "controls": {
            k: nearest(c, n) for k, c in [("scaled", ratio * donor), ("fixed", donor), ("zero", 0)]
        },
    }


def score(plan, y):
    if type(y) is not int:
        raise ValueError("expected a signed integer frequency contrast")
    return {
        "network": any(a <= y <= b for a, b in plan["answers"]),
        "branches": [a <= y <= b for a, b in plan["bands"]],
        **{name: a <= y <= b for name, (a, b) in plan["controls"].items()},
    }
