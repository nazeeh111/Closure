"""Two delayed copies on a frequency comb, with arbitrary fixed channel gains.

An input tone is (signed kHz, A, B, early error scale, late error scale,
later-minus-earlier phase in microdegrees). Both observed magnitudes
are positive. Angles come from the recorded projections, not a calibration.
"""

from __future__ import annotations

import math
from fractions import Fraction

from .phasor_error import TURN, UNIT, _cos

Q = 10**9
PRECISION = 10**12
WEIGHT = 10**6
# Component rounding and the outward cosine enclosure cost < 2/Q in norm.
PAD = 2


def _component(angle):
    a = angle % TURN
    lo, hi = _cos(min(a, TURN - a))
    value = (lo * Q + UNIT // 2) // UNIT
    if max(abs(lo * Q - value * UNIT), abs(hi * Q - value * UNIT)) > UNIT:
        raise ArithmeticError("phase enclosure too wide")
    return value


def unit_vector(angle):
    return _component(angle), _component(TURN // 4 - angle)


def _product(a, b):
    return a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]


def encode(separation, slope, coefficients):
    """Round a floating proposal to integer coordinates. This is not a feasibility test."""
    return {
        "cosine": min(PRECISION - 1, max(0, round(math.cos(separation / 2) * PRECISION))),
        "rotation": [
            round(math.cos(slope / 2) * PRECISION),
            round(math.sin(slope / 2) * PRECISION),
        ],
        "mix": [[round(c.real * PRECISION), round(c.imag * PRECISION)] for c in coefficients],
    }


def prediction(point, k):
    """Return (real, imaginary, positive denominator) for the exact later/earlier ratio."""
    c = point["cosine"]
    a, b = point["rotation"]
    coeff = point["mix"]
    if (
        type(k) is not int
        or abs(k) > 5
        or any(type(i) is not int for i in [a, b, c, *(x for pair in coeff for x in pair)])
        or not 0 <= c < PRECISION
        or a * a + b * b == 0
        or len(coeff) != 4
        or any(len(v) != 2 for v in coeff)
    ):
        raise ValueError("invalid two-copy response")
    # T_k(c), U_{k-1}(c) with a common denominator PRECISION**abs(k).
    # Store the second value divided by PRECISION during the recurrence.
    v, u = 1, 0
    rotation = (1, 0)
    step = (a * a - b * b, 2 * a * b * (-1 if k < 0 else 1))
    for _ in range(abs(k)):
        v, u = c * v - (PRECISION**2 - c**2) * u, v + c * u
        rotation = _product(rotation, step)
    u *= -PRECISION if k < 0 else PRECISION

    def component(j):
        return tuple(v * p + u * q for p, q in zip(coeff[j], coeff[j + 1], strict=True))

    x, y = component(0)
    if x == y == 0:
        raise ValueError("zero earlier response at requested tone")
    m, n = _product(_product(component(2), rotation), (x, -y))
    den = (x * x + y * y) * (a * a + b * b) ** abs(k)
    factor = math.gcd(m, n, den)
    return m // factor, n // factor, den // factor


def ratio(point, k):
    x, y, d = prediction(point, k)
    return complex(x / d, y / d)


def between(point, k, low, high):
    """Strict amplitude bounds by rational comparison, including very small gaps."""
    x, y, d = prediction(point, k)
    return (low * d) ** 2 < x * x + y * y < (high * d) ** 2


def fits(point, tones, tolerance, *, guards=False):
    """Sufficient test, shrinking each later disk by the tiny phase rounding error."""
    if not tones or not isinstance(tolerance, Fraction) or tolerance < 0:
        raise ValueError("expected measured tones and a nonnegative rational tolerance")
    for k, a, b, g, h, angle in tones:
        if not guards:
            g, h = a, b
        m, n, den = prediction(point, k)
        c, s = unit_vector(angle)
        residual = (b * c * den - Q * a * m) ** 2 + (b * s * den - Q * a * n) ** 2
        left = (Q * tolerance * h - PAD * b) * den
        right2 = (Q * tolerance * g) ** 2 * (m * m + n * n)
        excess = residual - left * left - right2
        if left < 0 or (excess > 0 and excess * excess > 4 * left * left * right2):
            return False
    return True


def uniform(n):
    return {"weights": [WEIGHT] * n, "splits": [WEIGHT] * n}


def quadratic(tones, tolerance, proposal, *, guards=False, bound=None):
    """Conservative Hermitian form. A positive definite sum excludes the model.

    Each weighted row contributes a real entry to each diagonal block
    and a complex coefficient to the cross block. Round the diagonals
    downward. The common factors in the cross block stay exact.
    """
    weights = proposal["weights"]
    splits = proposal["splits"]
    if not isinstance(tolerance, Fraction) or tolerance < 0:
        raise ValueError("expected a nonnegative rational tolerance")
    rows = {}
    for (k, a, b, g, h, angle), w, t in zip(tones, weights, splits, strict=True):
        if type(w) is not int or type(t) is not int or w < 0 or t <= 0:
            raise ValueError("invalid quadratic multiplier")
        if w == 0:
            continue
        if not guards:
            g, h = a, b
        c, s = unit_vector(angle)
        u = Fraction(t, WEIGHT)
        scale = Fraction(w * Q, a * b)
        p = scale * (
            Fraction(b * b * (c * c + s * s), Q**2)
            - (tolerance * h + Fraction(PAD * b, Q)) ** 2 * (1 + u)
        )
        q = scale * (a * a - (tolerance * g) ** 2 * (1 + 1 / u))
        if p < 1 or q < 1:
            raise ValueError("inconclusive quadratic at this allowance")
        if k in rows:
            raise ValueError("repeated tone")
        rows[k] = math.floor(p), math.floor(q), w * c, -w * s
    extra = proposal.get("constraint", 0)
    if type(extra) is not int:
        raise ValueError("invalid follow-up multiplier")
    if extra:
        if not bound:
            raise ValueError("follow-up needs a bound")
        k, direction, threshold = bound
        if (
            any(k == t[0] for t in tones)
            or direction not in (-1, 1)
            or extra * direction < 0
            or not isinstance(threshold, Fraction)
            or threshold <= 0
        ):
            raise ValueError("invalid follow-up inequality")
        # Positive multiplier asks if |N| <= threshold |D| is possible.
        rows[k] = math.floor(-extra * Q * threshold**2), extra * Q, 0, 0
    return rows
