"""Make one more count a genuine test of a two-profile explanation.

The earlier distributions are independent uncertainty boxes. Predict
which future checked integer counts could share *some* pair of templates
with those distributions, including all choices of the hidden mixture.
"""

from __future__ import annotations

from fractions import Fraction as F

from . import mixture as mx


def _limits(total, known, band, low, high):
    """Unreported components are continuous shares, bounded by the fixed total."""
    a = [0] * 3
    b = [total] * 3
    for k, v in known.items():
        a[k] = b[k] = v
    a[band], b[band] = low, high
    return mx.Box(tuple(F(x, total) for x in a), tuple(F(x, total) for x in b))


def _options(boxes, total, known, band, radius):
    """Each of the three sectors gives a closed interval of real replies.

    The admissible lines for a sector form a convex polygon in (u, c)
    after imposing the earlier profiles and the known count. For each
    such line the query has a nonempty convex set of completions. A gap
    in the projected replies would split the polygon into two disjoint
    closed sets. Search for the first and last integer in this projection,
    which can also be empty of integers. See docs/mixture-method.md.
    """
    stop = total - sum(known.values())
    ranges = []
    for order in mx.ORDERS:
        lower, upper = mx._curves(boxes, order)

        def possible(i, j, order=order, lower=lower, upper=upper):
            query = _limits(total, known, band, i, j).expand(radius)
            a, b = query.extremes(order)
            return mx._minimum([*lower, mx._at(a, order)], [*upper, mx._at(b, order)])[0] <= 0

        if not possible(0, stop):
            continue
        a, b = 0, stop
        while a < b:
            cut = (a + b) // 2
            if possible(0, cut):
                b = cut
            else:
                a = cut + 1
        first = a
        if not possible(first, first):
            continue
        b = stop
        while a < b:
            cut = (a + b + 1) // 2
            if possible(cut, stop):
                a = cut
            else:
                b = cut - 1
        ranges.append((first, a))
    allowed = []
    for lo, hi in sorted(ranges):
        if allowed and lo <= allowed[-1][1] + 1:
            allowed[-1][1] = max(allowed[-1][1], hi)
        else:
            allowed.append([lo, hi])
    return allowed


def options(profiles, total, radius=F(0), known=None):
    """Rank channels by the number of integer replies the entire family rules out."""
    profiles = list(profiles)
    if type(total) is not int or not 1 <= total <= 10**8:
        raise ValueError("supply a positive total up to 100000000")
    known = {} if known is None else dict(known)
    if len(known) > 1 or any(
        type(k) is not int or not 0 <= k < 3 or type(v) is not int or not 0 <= v <= total
        for k, v in known.items()
    ):
        raise ValueError("at most one valid band count may already be known")
    if not profiles:
        raise ValueError("at least one earlier profile required")
    boxes = [p.expand(radius) for p in profiles]
    if mx._test(boxes)[0] > 0:
        raise ValueError("the earlier profiles already rule out this two-profile allowance")
    unused = total - sum(known.values())
    suggestions = []
    for band in range(3):
        if band in known:
            continue
        possible = _options(boxes, total, known, band, radius)
        count = sum(hi - lo + 1 for lo, hi in possible)
        suggestions.append(
            {"band": mx.NAMES[band], "allowed": possible, "excluded": unused + 1 - count}
        )
    best = max(r["excluded"] for r in suggestions)
    return {
        "total": total,
        "read": {mx.NAMES[k]: x for k, x in known.items()},
        "possibilities": unused + 1,
        "candidates": suggestions,
        "recommended": [r["band"] for r in suggestions if r["excluded"] == best]
        if best > 0 and any(r["allowed"] for r in suggestions)
        else [],
        "ruled_out": all(not r["allowed"] for r in suggestions),
    }


def completion(profiles, total, radius, known):
    """Attain a compatible count or show that it cannot be obtained by either profile."""
    if type(total) is not int or total <= 0 or not 1 <= len(known) <= 3:
        raise ValueError("supply one to three counts")
    if (
        any(
            type(k) is not int or k not in (0, 1, 2) or type(v) is not int or v < 0
            for k, v in known.items()
        )
        or sum(known.values()) > total
    ):
        raise ValueError("invalid observed counts")
    a = [known.get(i, 0) for i in range(3)]
    b = [known.get(i, total) for i in range(3)]
    query = mx.Box(tuple(F(x, total) for x in a), tuple(F(x, total) for x in b))
    return mx.fit([*profiles, query], radius)
