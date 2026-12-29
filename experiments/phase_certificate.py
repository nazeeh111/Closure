"""Check the optimal error radius and minimum bin count without a floating optimizer.

All acceptance tests are integer or rational. Inputs are the explicit grid, the
nine stated digital filter functions and three candidate solutions. This file
requires only Python's standard library and does not import the design search.
"""

from __future__ import annotations

import json
from fractions import Fraction as F
from functools import cache
from itertools import combinations
from math import factorial, gcd

UNIT = 10**17
PI = 314159265358979324
ANGLE_ERROR = 4096
DIFF_ERROR = 2 * ANGLE_ERROR
MODELS = [(0, 0)] + [(q, n) for q in (54, 80) for n in (1, 2, 4, 8)]
GRID = tuple(range(19))
# Kept set, adversarial loss on the full grid, indistinguishable pair, binding triple.
CLAIMS = (
    ((0, 1, 9, 18), (), (1, 5), (1, 9, 18)),
    ((0, 1, 7, 8, 17, 18), (18,), (1, 5), (1, 8, 17)),
    ((0, 1, 2, 6, 7, 14, 15, 18), (0, 1), (1, 6), (2, 6, 18)),
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def hz(indices):
    return [500 + 125 * i for i in indices]


def small_atan(q):
    """Enclose atan of a rational in [-1/2,1/2] by the alternating series."""
    require(abs(q) <= F(1, 2), "arctangent series out of range")
    v = sum((-1) ** j * q ** (2 * j + 1) / (2 * j + 1) for j in range(32))
    err = abs(q) ** 65 / 65
    return v - err, v + err


def check_pi():
    # Machin's formula. The last uncertain unit also covers rounding.
    a, b = small_atan(F(1, 5))
    c, d = small_atan(F(1, 239))
    require(PI - 1 < UNIT * (16 * a - 4 * d) <= UNIT * (16 * b - 4 * c) < PI + 1, "pi bounds")


def angle(q):
    if q <= F(1, 2):
        return small_atan(q)
    lo, hi = small_atan((q - 1) / (1 + q))
    return F(PI - 1, 4 * UNIT) + lo, F(PI + 1, 4 * UNIT) + hi


@cache
def trig(i):
    """Rounded sine and cosine with coordinate error less than 3/UNIT."""
    t = F((4 + i) * PI, 32 * UNIT)
    require(0 < t < 3 and F(3**31, factorial(31)) < F(1, UNIT), "Taylor remainder")
    poly = [(-1) ** (k // 2) * t**k / factorial(k) for k in range(31)]
    # Argument error <1 unit, Taylor remainder <1 unit, rounding <=1/2.
    return round(UNIT * sum(poly[1::2])), round(UNIT * sum(poly[::2]))


@cache
def section_phase(q, i):
    s, c = trig(i)
    # q is the pole in hundredths. Denominator positive and numerator nonnegative.
    require(s > 3 and 100 * UNIT > q * (c + 3), "phase range")
    bottom = F(q * (s - 3), 100 * UNIT - q * (c - 3))
    top = F(q * (s + 3), 100 * UNIT - q * (c + 3))
    return angle(bottom)[0], angle(top)[1]


def phase_units(model, i):
    """Remove each model's linear-in-frequency phase, absorbed in unknown delay."""
    q, n = MODELS[model]
    if not n:
        return 0
    lo, hi = section_phase(q, i)
    ref = round(-n * UNIT * (lo + hi))
    require(
        ref - ANGLE_ERROR <= -2 * n * UNIT * hi <= -2 * n * UNIT * lo <= ref + ANGLE_ERROR,
        "filter phase enclosure",
    )
    return ref


@cache
def contrast(pair):
    a, b = pair
    return tuple(phase_units(a, i) - phase_units(b, i) for i in GRID)


def primitive(t):
    i, j, k = t
    g = gcd(k - j, j - i)
    return (k - j) // g, -(k - i) // g, (j - i) // g


def product(pair, t):
    w = primitive(t)
    p = contrast(pair)
    value = sum(p[i] * a for i, a in zip(t, w, strict=True))
    return value, sum(map(abs, w))


def wrapped_lower(q, norm):
    """Bound distance in scaled radians to the nearest whole turn."""
    # A nearest turn for the true value is within two of floor(q/(2*PI)).
    # The change in turns from replacing the phase and pi is <1/4 turn.
    delta = DIFF_ERROR * norm
    require(4 * (delta * (2 * PI) + 2 * abs(q)) < (2 * PI) * (2 * PI - 2), "turn guard")
    k = q // (2 * PI)
    return min(abs(q - 2 * p * PI) - delta - 2 * abs(p) for p in range(k - 2, k + 3))


def limits(pair, t):
    q, norm = product(pair, t)
    err = DIFF_ERROR * norm
    require(err < abs(q) < PI - 1 - err, "binding product is not on the expected branch")
    return F(abs(q) - err, 2 * norm), F(abs(q) + err, 2 * norm)


def obstruction(removed, pair, t):
    """The chord across endpoints has its other extremum at the middle bin."""
    i, j, k = t
    active = set(GRID) - set(removed)
    require(set(t) <= active, "missing binding triple")
    delta = contrast(pair)

    # This is (k-i) times the residual after subtracting the line through i,k.
    def r(v):
        return (k - i) * delta[v] - (k - v) * delta[i] - (v - i) * delta[k]

    def err(v):
        return DIFF_ERROR * (k - i + abs(k - v) + abs(v - i))

    orient = 1 if r(j) > 0 else -1
    require(abs(r(j)) > err(j), "ambiguous extremum")
    for v in active - set(t):
        require(err(v) < orient * r(v) < abs(r(j)) - err(j) - err(v), "chord extrema changed")
    # Exact symbolic equality of the half-radius from the chord and the product.
    g = gcd(k - j, j - i)
    q, norm = product(pair, t)
    require(-q * g == r(j) and norm * g == 2 * (k - i), "different chord normalization")


def achieves(design, losses, pair, t, upper):
    """Find a separating integer product for every pair after every allowed loss."""
    checked = ties = 0
    for keep in combinations(design, len(design) - losses):
        triples = list(combinations(keep, 3))
        for m in combinations(range(len(MODELS)), 2):
            checked += 1
            if m == pair and set(t) <= set(keep):
                # Same expression as the obstruction, so no rounded equality test.
                ties += 1
                continue
            for u in triples:
                v, norm = product(m, u)
                if wrapped_lower(v, norm) * upper.denominator > 2 * norm * upper.numerator:
                    break
            else:
                raise ValueError(f"insufficient separation for {keep}, {m}")
    return {"loss_pair_checks": checked, "direct_binding_comparisons": ties}


def fits_line(delta, edges, width):
    """Does a slope put all central differences in an interval of this width?"""
    lb = ub = 0
    ld = ud = 0
    for i, j in edges:
        z = delta[j] - delta[i]
        g = j - i
        if not ld or (z - width) * ld > lb * g:
            lb, ld = z - width, g
        if not ud or (z + width) * ud < ub * g:
            ub, ud = z + width, g
        if lb * ud > ub * ld:
            return False
    return True


def smaller_cost(count, losses, lower):
    """Every design with one fewer bin admits a strict ambiguity after a loss."""
    width = (4 * lower.numerator) // lower.denominator - 2 * DIFF_ERROR - 1
    require(width > 0, "nonpositive comparison width")
    # The first two pairs are just shortcuts. No optimality assumption is used.
    pairs = [(1, 5), (1, 6)] + list(combinations(range(len(MODELS)), 2))
    tests = list(dict.fromkeys(contrast(pair) for pair in pairs))
    alive = count - 1 - losses
    weak = set()
    for keep in combinations(GRID, alive):
        edges = tuple(combinations(keep, 2))
        if any(fits_line(d, edges, width) for d in tests):
            weak.add(keep)
    covered = 0
    for subset in combinations(GRID, count - 1):
        require(
            any(k in weak for k in combinations(subset, alive)),
            f"uncovered smaller layout {subset}",
        )
        covered += 1
    return covered


def verify():
    check_pi()
    out = {}
    for d, loss, pair, t in CLAIMS:
        lo, hi = limits(pair, t)
        obstruction(loss, pair, t)
        checked = achieves(d, len(loss), pair, t, hi)
        smaller = smaller_cost(len(d), len(loss), lo)
        out[str(len(loss))] = {
            "chosen_hz": hz(d),
            "adversarial_full_grid_loss_hz": hz(loss),
            "pole_hundredths_and_sections": [list(MODELS[i]) for i in pair],
            "binding_hz": hz(t),
            "weights": list(primitive(t)),
            "radius_lower_units": lo.numerator // lo.denominator,
            "radius_upper_units": -(-hi.numerator // hi.denominator),
            "smaller_designs_blocked": smaller,
            **checked,
        }
    return {"units_per_radian": UNIT, "grid_hz": hz(GRID), "certificates": out}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
