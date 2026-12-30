"""Smallest additive errors admitting common gain, phase and delay on tone pairs.

Fit a common complex multiplier and arbitrary delay to several pairs of
phasors, with independent circular error disks around both observations.
Certificate generation uses integer inequalities on rational intervals.
The input consists of reported amplitudes and angles in millidegrees.
"""

from __future__ import annotations

import math
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations

from . import comb

TURN = 360_000_000  # microdegrees
TOL = 10_000  # units per guard amplitude
UNIT = 10**15
PI = 314159265358979323846  # floor(pi * 10**20)


def pairs(step, *, all_tones=False):
    """Tone spacing is one kHz. Preserve signs and original guard multipliers."""
    left, right = step["sections"]
    result = []
    for hz, x, y in zip(comb.FREQUENCIES, left["lines"], right["lines"], strict=True):
        a, b = x["amplitude"], y["amplitude"]
        g, h = max(x["guards"]), max(y["guards"])
        if a > 0 and b > 0 and (all_tones or (a >= 3 * g and b >= 3 * h)):
            result.append(
                (hz // 1000, a, b, g, h, 1000 * (y["phase_mdeg"] - x["phase_mdeg"]) % TURN)
            )
    return result


@lru_cache(maxsize=60000)
def _cos(angle):
    """Enclose cos on 0..180 degrees, evaluated with scaled integer arithmetic.

    Indices are microdegrees. Taylor through x^30 has error < 4e-20
    here. At 1e24 precision, floor errors contribute < 1e-19 including
    the angle conversion. Widen by two units on a 1e15 grid.
    """
    if not 0 <= angle <= TURN // 2:
        raise ValueError("cosine needs a half-circle angle")
    if angle == 0:
        return UNIT, UNIT
    if angle == TURN // 2:
        return -UNIT, -UNIT
    scale = 10**24
    x = angle * PI * 10**4 // (TURN // 2)
    y = x * x // scale
    term = total = scale
    for j in range(1, 16):
        term = -term * y // (scale * 2 * j * (2 * j - 1))
        total += term
    v = total // (scale // UNIT)
    return v - 2, v + 2


def _angle(num, den):
    """Outward angle bound for cos(phi) >= num/den. None denotes no angle."""
    if den < 0:
        raise ArithmeticError("negative cross product")
    if num > den:
        return None
    if num <= -den:
        return TURN // 2
    # Treat acos as a proposal only. Check the bound with integers.
    proposal = round(math.acos(num / den) * (TURN / math.tau)) + 1
    while proposal < TURN // 2 and _cos(proposal)[1] * den > num * UNIT:
        proposal += 1
    return min(proposal, TURN // 2)


def _arcs(rows, m, left, right, scale, *, inner=False):
    """Necessary phase arcs throughout a box, or sufficient ones at a point.

    Put t=s/(1+s) for unknown amplitude s. For fixed phase, the squared
    inequality after multiplying by (1-t)^2 is quadratic in t. In Bernstein
    form it is a convex combination of the endpoint and mixed terms.
    """
    arcs = []
    for k, a, b, g, h, p in rows:
        width = TURN // 2 if inner else -1
        for i, j in ((left, left), (left, right), (right, right)):
            u, v = scale - i, scale - j
            num = (a * a * i * j + b * b * u * v) * TOL**2 - m * m * (g * i + h * u) * (
                g * j + h * v
            )
            den = a * b * (i * v + j * u) * TOL**2
            bound = _angle(num, den)
            if inner:
                if bound is None:
                    return None
                if den and num > -den:
                    width = bound
                    while width >= 0 and _cos(width)[0] * den < num * UNIT:
                        width -= 1
                    if width < 0:
                        return None
                break
            if bound is not None:
                width = max(width, bound)
                if width == TURN // 2:
                    break
        if width < 0:
            return None
        if width < TURN // 2:
            arcs.append((k, p, width))
    return arcs


def _common(arcs):
    """Eliminate the intercept. All slope bounds have denominators 1 to 8."""
    if arcs is None:
        return None
    if not arcs:
        return F(0), F(0)
    # Scale by lcm(1..8). Every boundary of every projected slope
    # interval is now an integer. The optimization remains continuous.
    u = 840
    turn = TURN * u
    terms = [(k, p * u, w * u) for k, p, w in arcs]

    def search(placed, lo, hi):
        if len(placed) == len(terms):
            twice = lo + hi
            bot = max(2 * (p - w) - k * twice for k, p, w in placed)
            top = min(2 * (p + w) - k * twice for k, p, w in placed)
            return F((top + bot) % (4 * turn), 4 * u), F(twice, 2 * u)
        k, p, w = terms[len(placed)]
        first, last = -10, 10
        for j, q, e in placed:
            first = max(first, -((p + w + e - q - lo * (k - j)) // turn))
            last = min(last, (hi * (k - j) + q - p + w + e) // turn)
        for n in range(first, last + 1):
            lifted = p + n * turn
            left, right = lo, hi
            for j, q, e in placed:
                left = max(left, (lifted - q - e - w) // (k - j))
                right = min(right, (lifted - q + e + w) // (k - j))
                if left > right:
                    break
            if left <= right:
                result = search([*placed, (k, lifted, w)], left, right)
                if result is not None:
                    return result
        return None

    return search([terms[0]], 0, turn)


def _trial(rows, m, limit=2048):
    """Either a finite exact phase witness or a partition excluding all gains."""
    stack = [(0, 1)]
    failed = []
    while stack:
        if len(failed) + len(stack) > limit:
            return "unresolved", None
        j, scale = stack.pop()
        if _common(_arcs(rows, m, j, j + 1, scale)) is None:
            failed.append([j, scale])
            continue
        mid = 2 * j + 1
        width = 2 * scale
        val = _common(_arcs(rows, m, mid, mid, width, inner=True))
        if val is not None:
            alpha, beta = val
            return "possible", {
                "gain": [mid, width - mid],
                "phase_udeg": [alpha.numerator, alpha.denominator],
                "slope_udeg": [beta.numerator, beta.denominator],
            }
        if width >= 2**38:
            return "unresolved", None
        stack.append((mid, width))
        stack.append((mid - 1, width))
    return "excluded", failed


def solve(rows, *, limit=2048):
    """Bracket the common-response repair multiplier, never infer from a failed search."""
    if not 2 <= len(rows) <= 6 or any(
        len(row) != 6 or any(type(x) is not int for x in row) for row in rows
    ):
        raise ValueError("give two to six distinct integer phasor pairs")
    rows = sorted(rows)
    if len({q[0] for q in rows}) != len(rows) or any(
        abs(k) > 4 or min(a, b, g, h) <= 0 or not 0 <= p < TURN for k, a, b, g, h, p in rows
    ):
        raise ValueError("expected distinct small integer indices, positive amplitudes and guards")
    lo, hi = 0, TOL
    proof = None
    upper = None
    for _ in range(32):
        status, data = _trial(rows, hi, limit)
        if status == "possible":
            upper = data
            break
        if status == "excluded":
            lo, proof = hi, data
        hi *= 2
    if not upper:
        raise ValueError("no verified finite upper correction")
    while hi - lo > 1:
        mid = (lo + hi) // 2
        status, data = _trial(rows, mid, limit)
        if status == "unresolved":
            # A threshold may land exactly on a tangency. Keep both
            # certified endpoints instead of deciding by iteration count.
            if hi - lo <= 3:
                break
            for point in ((lo + mid) // 2, (mid + hi) // 2):
                status, data = _trial(rows, point, limit)
                if status != "unresolved":
                    mid = point
                    break
            else:
                break
        if status == "excluded":
            lo, proof = mid, data
        else:
            hi, upper = mid, data
    return {
        "frequencies_hz": [1000 * q[0] for q in rows],
        "units": TOL,
        "lower": lo,
        "upper": hi,
        "excluded_intervals": proof,
        "witness": upper,
    }


def subsets(step, losses=1):
    rows = pairs(step)
    if type(losses) is not int or not 0 <= losses <= len(rows) - 2:
        raise ValueError("keep at least two tones")
    return [solve(v) for v in combinations(rows, len(rows) - losses)]
