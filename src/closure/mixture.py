"""Two fixed profiles with arbitrary mixing proportions in three range bands.

All calculations use exact rational arithmetic. A row contains three
reported masses and optionally an unclassified mass. No independence
or distribution of mixing fractions is assumed.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations

ZERO = F(0)
ONE = F(1)
# A score w assigns 1 to high, 0 to low and u in [0,1] to middle.
# Swapping high and low replaces w by 1-w and leaves the line unchanged.
ORDERS = ((0, 1, 2), (0, 2, 1), (1, 0, 2))
NAMES = ("near", "middle", "far")


def frac(x):
    if isinstance(x, bool) or not isinstance(x, (int, F)):
        raise TypeError("expected an integer or an exact fraction")
    return F(x)


def triple(values):
    if len(values) != 3:
        raise ValueError("expected three bands")
    return tuple(map(frac, values))


@dataclass(frozen=True)
class Box:
    """Tight coordinate limits in the unit-sum triangle."""

    low: tuple
    high: tuple

    def __post_init__(self):
        a, b = triple(self.low), triple(self.high)
        if any(not 0 <= x <= y <= 1 for x, y in zip(a, b, strict=True)) or sum(a) > 1 or sum(b) < 1:
            raise ValueError("invalid share limits")
        object.__setattr__(
            self, "low", tuple(max(x, 1 - sum(b) + y) for x, y in zip(a, b, strict=True))
        )
        object.__setattr__(
            self, "high", tuple(min(y, 1 - sum(a) + x) for x, y in zip(a, b, strict=True))
        )

    def expand(self, radius):
        radius = frac(radius)
        if not 0 <= radius <= 1:
            raise ValueError("allow between zero and one total variation")
        if not radius:
            return self
        return Box(
            tuple(max(0, x - radius) for x in self.low),
            tuple(min(1, y + radius) for y in self.high),
        )

    def contains(self, point):
        return sum(point) == 1 and all(
            a <= p <= b for a, p, b in zip(self.low, point, self.high, strict=True)
        )

    def extremes(self, order):
        h, m, l = order
        low = [0] * 3
        high = [0] * 3
        low[h] = self.low[h]
        low[l] = self.high[l]
        low[m] = 1 - low[h] - low[l]
        high[h] = self.high[h]
        high[l] = self.low[l]
        high[m] = 1 - high[h] - high[l]
        return tuple(low), tuple(high)


def observed(counts):
    """The optional fourth count can have any allocation among the three bands."""
    if (
        len(counts) not in (3, 4)
        or any(type(x) is not int or x < 0 for x in counts)
        or not sum(counts)
    ):
        raise ValueError("expected three or four nonnegative counts with a positive sum")
    n = sum(counts)
    u = counts[3] if len(counts) > 3 else 0
    return Box(tuple(F(x, n) for x in counts[:3]), tuple(F(x + u, n) for x in counts[:3]))


def score(point, order, u):
    return point[order[0]] + u * point[order[1]]


def _at(point, order):
    return point[order[0]], point[order[1]]


def _interpolate(a, b, t):
    return tuple(x + t * (y - x) for x, y in zip(a, b, strict=True))


def _feasible_points(box, order, u, c):
    a, b = box.extremes(order)
    lo, hi = score(a, order, u), score(b, order, u)
    if not lo <= c <= hi:
        return None
    return a if lo == hi else _interpolate(a, b, (c - lo) / (hi - lo))


def endpoints(order, u, c):
    """Extreme probability profiles along a line in the triangle."""
    if not 0 <= u <= 1 or not 0 <= c <= 1:
        raise ValueError("invalid line parameters")
    vertices = [tuple(F(i == k) for i in range(3)) for k in range(3)]
    pts = set()
    for i, j in combinations(range(3), 2):
        a, b = vertices[i], vertices[j]
        x, y = score(a, order, u), score(b, order, u)
        if x == c:
            pts.add(a)
        if y == c:
            pts.add(b)
        if x != y and min(x, y) < c < max(x, y):
            pts.add(_interpolate(a, b, (c - x) / (y - x)))
    return min(pts), max(pts)


def _envelope(lines):
    """Upper envelope of y=intercept+slope*u, in increasing slope order."""
    unique = {}
    for i, (c, m) in enumerate(lines):
        if m not in unique or c > unique[m][0]:
            unique[m] = (c, i)
    stack = []
    for m, (c, i) in sorted(unique.items()):
        while stack:
            start, a, b, _ = stack[-1]
            cross = (a - c) / (m - b)
            if start is None or cross > start:
                break
            stack.pop()
        stack.append((cross if stack else None, c, m, i))
    return stack


def _spans(lower, upper):
    """Intervals where the maximum lower and minimum upper use the same pair."""
    a = _envelope(lower)
    b = _envelope([(-x, -y) for x, y in upper])
    i = j = 0
    left = ZERO
    while left < 1:
        while i + 1 < len(a) and a[i + 1][0] <= left:
            i += 1
        while j + 1 < len(b) and b[j + 1][0] <= left:
            j += 1
        right = min(
            a[i + 1][0] if i + 1 < len(a) else ONE, b[j + 1][0] if j + 1 < len(b) else ONE, ONE
        )
        yield left, right, a[i][1] + b[j][1], a[i][2] + b[j][2], a[i][3], b[j][3]
        left = right


def _minimum(lower, upper):
    """Minimum of the signed gap max lower minus min upper over a direction sector."""
    best = None
    for left, right, a, b, i, j in _spans(lower, upper):
        u = left if b >= 0 else right
        entry = (a + b * u, u, i, j)
        if best is None or entry < best:
            best = entry
    if best is None:
        raise ValueError("at least one row is required")
    return best


def _curves(boxes, order):
    pairs = [b.extremes(order) for b in boxes]
    return [_at(a, order) for a, b in pairs], [_at(b, order) for a, b in pairs]


def _test(boxes, details=False):
    if not boxes:
        raise ValueError("at least one profile is required")
    candidates = []
    for order in ORDERS:
        lower, upper = _curves(boxes, order)
        gap, u, i, j = _minimum(lower, upper)
        level = (max(x + y * u for x, y in lower) + min(x + y * u for x, y in upper)) / 2
        candidates.append((gap, order, u, level, i, j))
        if gap <= 0 and not details:
            break
    gap, order, u, c, _, _ = min(candidates)
    return gap, order, u, c, candidates


def _report(boxes, answer):
    gap, order, u, c, sectors = answer
    out = {
        "feasible": gap <= 0,
        "sectors": [
            {"order": list(o), "slope": s, "gap": z, "limiting": [i, j]}
            for z, o, s, _, i, j in sectors
        ],
    }
    if gap > 0:
        return out
    left, right = endpoints(order, u, c)
    pivot = next((i for i in range(3) if left[i] != right[i]), None)
    mix = []
    for row in boxes:
        v = _feasible_points(row, order, u, c)
        if v is None:
            raise ArithmeticError("line misses a reported profile")
        weight = (
            (v[pivot] - left[pivot]) / (right[pivot] - left[pivot]) if pivot is not None else ZERO
        )
        if not 0 <= weight <= 1 or _interpolate(left, right, weight) != v or not row.contains(v):
            raise ArithmeticError("invalid mixture")
        mix.append(weight)
    out.update(
        {"order": list(order), "slope": u, "level": c, "templates": [left, right], "mix": mix}
    )
    return out


def fit(profiles, radius=ZERO):
    """Exact yes/no decision plus two templates and one mixing fraction per row."""
    boxes = [p.expand(radius) for p in profiles]
    return _report(boxes, _test(boxes, True))


def minimum(profiles, *, precision=10**9):
    """Enclose the minimum common TV correction. Return an exact answer when attained."""
    profiles = list(profiles)
    if type(precision) is not int or not 1 <= precision <= 10**12:
        raise ValueError("invalid precision")
    initial = _test(profiles, True)
    # Every normalized score changes by at most TV. This lower bound
    # can be sharp even with points on the boundary of the simplex.
    origin = max(ZERO, initial[0] / 2)
    lo = hi = origin
    if _test([p.expand(lo) for p in profiles])[0] > 0:
        hi = ONE
        while (hi - lo) * precision > 1:
            t = (lo + hi) / 2
            if _test([p.expand(t) for p in profiles])[0] <= 0:
                hi = t
            else:
                lo = t
    witness = fit(profiles, hi)
    if not witness["feasible"]:
        raise ArithmeticError("missing upper certificate")
    return {
        "low": lo,
        "high": hi,
        "width_bound": origin,
        "sectors": _report(profiles, initial)["sectors"],
        "witness": witness,
    }


def _best_depth(boxes):
    """Maximum number of sets met by a single line. Count closed ends inclusively."""
    best = ()
    for order in ORDERS:
        low, high = _curves(boxes, order)
        choices = {ZERO, ONE}
        for a, b in low:
            for c, d in high:
                if b != d:
                    x = (c - a) / (b - d)
                    if 0 <= x <= 1:
                        choices.add(x)
        for x in sorted(choices):
            intervals = [(a + b * x, c + d * x) for (a, b), (c, d) in zip(low, high, strict=True)]
            events = sorted(
                (t, k, j) for j, pair in enumerate(intervals) for k, t in enumerate(pair)
            )
            keep = set()
            for _, kind, j in events:
                if kind == 0:
                    keep.add(j)
                    if len(keep) > len(best):
                        best = tuple(sorted(keep))
                else:
                    keep.remove(j)
    return best


def maximum_inliers(profiles, radius):
    """Fewest arbitrary rows to discard in addition to a per-row mass allowance."""
    if not 1 <= len(profiles) <= 64:
        raise ValueError("choose 1 to 64 profiles for the row-loss search")
    boxes = [p.expand(radius) for p in profiles]
    if _test(boxes)[0] <= 0:
        kept = tuple(range(len(boxes)))
    else:
        kept = _best_depth(boxes)
    witness = fit([profiles[i] for i in kept], radius)
    if not witness["feasible"]:
        raise ArithmeticError("unattained row count")
    return {
        "kept": list(kept),
        "dropped": sorted(set(range(len(boxes))) - set(kept)),
        "witness": witness,
    }


def triples(profiles):
    """Smallest complete rows giving the largest three-row lower bound."""
    if len(profiles) < 3 or len(profiles) > 48:
        raise ValueError("use 3 to 48 rows")
    best, selected = None, None
    for ids in combinations(range(len(profiles)), 3):
        a, b, c = (profiles[i] for i in ids)
        if any(t.low != t.high for t in (a, b, c)):
            value = _test([a, b, c], True)[0] / 2
        else:
            # Affine triangle area divided by the largest TV side length
            # is its minimum width in normalized [0,1] score coordinates.
            p, q, r = a.low, b.low, c.low
            area = abs((p[0] - r[0]) * (q[1] - r[1]) - (q[0] - r[0]) * (p[1] - r[1]))
            base = max(max(xs) - min(xs) for xs in zip(p, q, r, strict=True))
            value = area / (2 * base) if base else ZERO
        if best is None or value > best:
            best, selected = value, ids
    return {"indices": list(selected), "lower": max(ZERO, best)}


def encode(z):
    if isinstance(z, F):
        return [z.numerator, z.denominator]
    if isinstance(z, tuple | list):
        return [encode(x) for x in z]
    if isinstance(z, dict):
        return {k: encode(v) for k, v in z.items()}
    return z
