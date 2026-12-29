"""Exact comparison of absolute errors with a shared, linearly drifting reference.

Inputs use integers in any common unit. All calculated bounds and parameter
settings are Fractions. offset is the error limit at the first scheduled time,
drift the limit on the *change* by the last time, noise independent per reading.
See docs/clock-error.md for the line sweep and calibration design proofs.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from math import lcm


@dataclass
class Surface:
    # span * sum(error of b - error of a) on the (offset, drift) box
    span: int
    offset: int
    drift: int
    linear: tuple[int, int, int]
    terms: list[tuple[int, int, int, int]]

    def line(self, h, k, c):
        """Vertices (score,x,z) on h*x + k*z = c inside the calibration box.

        Parameterize by z if h is positive, otherwise by x. All event
        contributions are integer before division by the common denominator.
        """
        if h < 0 or (h == 0 and k <= 0):
            raise ValueError("invalid line parameterization")
        if h:
            den = h
            x0, dx, z0, dz = c, -k, 0, h
            left, right = F(-self.drift), F(self.drift)
            if k:
                edges = [F(c - sign * h * self.offset, k) for sign in (-1, 1)]
                left = max(left, min(edges))
                right = min(right, max(edges))
            elif abs(c) > h * self.offset:
                return
        else:
            if abs(c) > k * self.drift:
                return
            den = k
            x0, dx, z0, dz = 0, k, c, 0
            left, right = F(-self.offset), F(self.offset)
        if left > right:
            return
        ax, az, base = self.linear
        p = base * den + ax * x0 + az * z0
        q = ax * dx + az * dz
        events = {}
        for u, v, w, weight in self.terms:
            b = w * den + u * x0 + v * z0
            m = u * dx + v * dz
            at_left = b * left.denominator + m * left.numerator
            s = 1 if at_left > 0 or (not at_left and m >= 0) else -1
            p += s * weight * b
            q += s * weight * m
            if m:
                knot = F(-b, m)
                if left < knot < right:
                    dp, dq = events.get(knot, (0, 0))
                    events[knot] = dp - 2 * s * weight * b, dq - 2 * s * weight * m
        events.setdefault(left, (0, 0))
        events.setdefault(right, (0, 0))
        if left < 0 < right:
            events.setdefault(F(0), (0, 0))
        for t, (dp, dq) in sorted(events.items()):
            p += dp
            q += dq
            yield (p + q * t) / (den * self.span), (x0 + dx * t) / den, (z0 + dz * t) / den

    def edges(self):
        if not self.drift:
            yield list(self.line(0, 1, 0))
            return
        if not self.offset:
            yield list(self.line(1, 0, 0))
            return
        lines = {(1, 0, self.offset), (1, 0, -self.offset), (0, 1, self.drift), (0, 1, -self.drift)}
        # Split the box at the two diagonals for the scaled error threshold.
        lines.update(((self.drift, self.offset, 0), (self.drift, -self.offset, 0)))
        lines.update(((0, 1, 0), (1, 0, 0)))
        lines.update((a, b, -c) for a, b, c, w in self.terms)
        for rule in sorted(lines):
            edge = list(self.line(*rule))
            if edge:
                yield edge

    def value(self, x, z):
        a, b, c = self.linear
        return F(
            a * x + b * z + c + sum(w * abs(u * x + v * z + k) for u, v, k, w in self.terms),
            self.span,
        )


def _surface(a, b, y, t, span, offset, drift, noise, side):
    linear = [0, 0, 0]
    active = Counter()
    for left, right, seen, when in zip(a, b, y, t, strict=True):
        if left == right:
            continue
        if seen is None:
            linear[2] += side * span * abs(left - right)
            continue
        value = seen + (side * noise if left > right else -side * noise)
        for pred, w in ((right, 1), (left, -1)):
            c = span * (value - pred)
            if abs(c) >= span * offset + when * drift:
                factor = w if c >= 0 else -w
                linear[0] += span * factor
                linear[1] += when * factor
                linear[2] += c * factor
            else:
                active[span, when, c] += w
    # Opposite terms can cancel at one kink. Keep its line, since freeing
    # either row can expose it again in the single-record stress test.
    terms = [(u, v, c, w) for (u, v, c), w in active.items()]
    return Surface(span, offset, drift, tuple(linear), terms)


def crossings(surface, side):
    """Extreme score, unique vertices and closest scaled box reaching zero."""

    def radius(x, z):
        return max(
            abs(x) / surface.offset if surface.offset else F(0),
            abs(z) / surface.drift if surface.drift else F(0),
        )

    points = {}
    hit = None
    for edge in surface.edges():
        prior = None
        for value, x, z in edge:
            points[x, z] = value
            if side * value >= 0:
                d = radius(x, z)
                if hit is None or d < hit:
                    hit = d
            if prior and prior[0] * value < 0:
                old, u, v = prior
                f = old / (old - value)
                d = radius(u + f * (x - u), v + f * (z - v))
                if hit is None or d < hit:
                    hit = d
            prior = value, x, z
    zero = F(0)
    points[zero, zero] = surface.value(zero, zero)
    if side * points[zero, zero] >= 0:
        hit = zero
    # Select an actual extremizing setting. Ties prefer small corrections.
    x, z = min(points, key=lambda xy: (-side * points[xy], sum(map(abs, xy)), *xy))
    return (points[x, z], x, z), points, hit


def anchor_width(lower, upper, lo, hi, fraction):
    """Largest residual width after one exact reading of x + fraction*z."""
    if not lower.drift:
        return max(upper.value(x, 0) - lower.value(x, 0) for x, z in lo.keys() | hi.keys())
    if not lower.offset and fraction:
        return max(upper.value(0, z) - lower.value(0, z) for x, z in lo.keys() | hi.keys())
    points = sorted({x + fraction * z for x, z in lo.keys() | hi.keys()})
    worst = F(0)
    for key in points:
        h, k = fraction.denominator, fraction.numerator
        c = key * h
        # Make all three coefficients integral.
        line = h * c.denominator, k * c.denominator, c.numerator
        bottom = min(v for v, x, z in lower.line(*line))
        top = max(v for v, x, z in upper.line(*line))
        worst = max(worst, top - bottom)
    return worst


def _free_one(a, b, y, t, span, noise, points, side):
    """Remove each known term in turn, add its free optimum, and re-extremize.

    Removing an absolute value introduces no new kinks. The old vertices
    therefore still include all the candidates needed by the smaller problem.
    Integer accumulation on one shared denominator avoids nested rationals.
    """
    seen = [i for i, label in enumerate(y) if label is not None]
    values = {}
    for (x, z), score in points.items():
        den = lcm(x.denominator, z.denominator * span, score.denominator)
        c = x.numerator * (den // x.denominator)
        slope = z.numerator * (den // (z.denominator * span))
        total = score.numerator * (den // score.denominator)
        for i in seen:
            if a[i] == b[i]:
                candidate = total
            else:
                e = side * noise * (1 if a[i] > b[i] else -1)
                mark = (y[i] + e) * den + c + slope * t[i]
                candidate = (
                    total
                    - abs(b[i] * den - mark)
                    + abs(a[i] * den - mark)
                    + side * abs(b[i] - a[i]) * den
                )
            old = values.get(i)
            if old is None or side * (candidate * old[1] - old[0] * den) > 0:
                values[i] = candidate, den
    return {i: F(*pair) for i, pair in values.items()}


def analyze(a, b, y, times, *, offset=0, drift=0, noise=0, anchors=True):
    """Exact total absolute-error advantage of a over b.

    Each measured y has its own error in [-noise,noise] in addition to the
    clock. Missing responses can take any corrected value. A measurement of
    the clock is exact at one named epoch. A recovered response is certified
    in the physical units of the predictions.
    """
    if not a or not len(a) == len(b) == len(y) == len(times):
        raise ValueError("supply both forecasts and a time for each outcome")
    if any(type(v) is not int for col in (a, b, times) for v in col) or any(
        v is not None and type(v) is not int for v in y
    ):
        raise ValueError("need scaled integers and explicit reference gaps")
    if any(type(v) is not int or v < 0 for v in (offset, drift, noise)):
        raise ValueError("calibration limits must be nonnegative integers")
    t0 = min(times)
    elapsed = [t - t0 for t in times]
    span = max(elapsed)
    if not span:
        drift = 0
        span = 1
    seen = [i for i, v in enumerate(y) if v is not None]
    mae_a = sum(abs(a[i] - y[i]) for i in seen)
    mae_b = sum(abs(b[i] - y[i]) for i in seen)
    sides = [_surface(a, b, y, elapsed, span, offset, drift, noise, s) for s in (-1, 1)]
    lower, upper = sides
    worst, lo, first = crossings(lower, -1)
    best, hi, second = crossings(upper, 1)
    width = best[0] - worst[0]
    nominal = [s.value(0, 0) for s in sides]
    threshold = first if nominal[0] > 0 else second if nominal[1] < 0 else F(0)
    plans = []
    if anchors and (offset or drift):
        choices = (F(0), F(1, 2), F(1)) if drift and offset else (F(1) if drift else F(0),)
        for fraction in choices:
            residual = anchor_width(lower, upper, lo, hi, fraction)
            if not 0 <= residual <= width:
                raise ArithmeticError("calibration enlarged uncertainty")
            plans.append([fraction, width - residual])
    free_lo = _free_one(a, b, y, elapsed, span, noise, lo, -1)
    free_hi = _free_one(a, b, y, elapsed, span, noise, hi, 1)
    examples = []
    for side, (score, x, z) in zip((-1, 1), (worst, best), strict=True):
        values = []
        for i, label in enumerate(y):
            if label is None:
                v = F(a[i] if side > 0 else b[i])
            else:
                e = side * noise * ((a[i] > b[i]) - (a[i] < b[i]))
                v = label + x + z * elapsed[i] / span + e
            values.append(v)
        if sum(abs(b[i] - v) - abs(a[i] - v) for i, v in enumerate(values)) != score:
            raise ArithmeticError("witness not attainable")
        examples.append(values)
    return {
        "limits": [worst[0], best[0]],
        "nominal": nominal,
        "settings": [list(worst[1:]), list(best[1:])],
        "threshold": threshold,
        "calibration": plans,
        "outcomes": examples,
        "score_a": mae_a,
        "score_b": mae_b,
        "observations": len(seen),
        "replacements": [[i, free_lo[i], free_hi[i]] for i in seen],
        "eligible": len(a),
        "recoveries": [[i, 2 * abs(a[i] - b[i])] for i, v in enumerate(y) if v is None],
    }
