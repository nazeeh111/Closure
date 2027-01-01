"""Discriminate a relative frequency-scale term from a fixed offset and zero.

The donor contrast and candidate response are each differences of two
reports. Both are allowed a stated absolute error on that difference.
"""

from __future__ import annotations

import itertools
from fractions import Fraction as F
from math import ceil, floor

MODELS = ("scaled", "fixed", "zero")


def exact(x):
    if isinstance(x, bool) or not isinstance(x, (F, int)):
        raise TypeError("supply exact hertz")
    return F(x)


def forecasts(donor, ratio, error=1):
    d, s, e = map(exact, (donor, ratio, error))
    if e < 0 or s <= 0:
        raise ValueError("invalid difference tolerance or frequency ratio")
    intervals = {}
    for name, factor in zip(MODELS, (s, F(1), F(0)), strict=True):
        left = ceil((d - e) * factor - e)
        right = floor((d + e) * factor + e)
        intervals[name] = [left, right] if left <= right else []
    return intervals


def distance(intervals):
    values = sorted(intervals.values())
    if not all(values):
        return None
    return min(right[0] - left[1] for left, right in itertools.pairwise(values))


def classify(intervals, y):
    if type(y) is not int:
        raise ValueError("integer reply required")
    matches = [name for name, values in intervals.items() if values and values[0] <= y <= values[1]]
    if len(matches) > 1:
        return "overlap"
    return matches[0] if matches else "outside"


def law_region(donor, ratio, reply, error=1):
    """Sharp feasible fractional weight in [0,1] for one paired measurement.

    A weight p gives factor 1+p*(ratio-1). The unknown true contrast can
    differ from donor by error. Intersect the two resulting inequalities.
    """
    d, s, y, e = map(exact, (donor, ratio, reply, error))
    if e < 0 or s <= 0:
        raise ValueError("invalid difference tolerance or frequency ratio")
    a, b = F(0), F(1)
    for base, limit in ((d - e, y + e), (-d - e, e - y)):
        slope = base * (s - 1)
        if slope > 0:
            b = min(b, (limit - base) / slope)
        elif slope < 0:
            a = max(a, (limit - base) / slope)
        elif limit < base:
            return None
    return (a, b) if a <= b else None


def best_laws(rows):
    """Maximum compatible comparisons and every attaining region, including singletons."""
    if not rows:
        raise ValueError("at least one comparison is required")
    events = {F(0): [0, 0], F(1): [0, 0]}
    for item in rows:
        z = law_region(*item)
        if z:
            events.setdefault(z[0], [0, 0])[0] += 1
            events.setdefault(z[1], [0, 0])[1] += 1
    intervals = []
    previous = F(0)
    count = 0
    for x, (start, end) in sorted(events.items()):
        if previous < x:
            intervals.append((count, previous, x))
        count += start
        intervals.append((count, x, x))
        count -= end
        previous = x
    maximum = max(v for v, a, b in intervals)
    merged = []
    for v, a, b in intervals:
        if v != maximum:
            continue
        if merged and merged[-1][1] >= a:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return maximum, merged
