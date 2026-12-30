"""Largest common set of bands consistent with a scalar and any phase slope.

Errors act independently on the magnitude (dB) and circular phase of
each of four measured complex coefficients per band. Discarding a band
relaxes both constraints together. The finite search is exact for the
integer contrasts supplied to fit(), including ties and wrapped angles.
"""

from __future__ import annotations

import math
from fractions import Fraction
from functools import reduce
from operator import or_

from . import shape

TURN = 360000


def table(pair, kind="full"):
    """Level and phase of the crossed ratio. Preserve its weakest participating amplitude."""
    a, b = pair
    vectors = [shape.vector(c, kind) for c in (a[0], b[1], a[1], b[0])]
    return contrasts(vectors)


def contrasts(vectors):
    """Four receiver spectra, numerator pair first. Zero bands carry no phase."""
    if len(vectors) != 4 or any(len(q) != shape.N for q in vectors):
        raise ValueError("expected four response vectors on the 90-bin grid")
    rows = []
    for k in shape.ACTIVE:
        cells = [complex(q[k]) for q in vectors]
        amplitudes = [abs(z) for z in cells]
        if not all(math.isfinite(a) for a in amplitudes):
            raise ValueError("nonfinite band coefficient")
        if min(amplitudes) <= 0:
            continue
        level = sum(s * math.log10(a) for a, s in zip(amplitudes, (1, 1, -1, -1), strict=True))
        angles = [math.degrees(math.atan2(z.imag, z.real)) for z in cells]
        rows.append(
            {
                "index": k,
                "center_hz": shape.CENTERS[k],
                "level_mdb": round(level * 20000),
                "phase_mdeg": round((angles[0] + angles[1] - angles[2] - angles[3]) * 1000) % TURN,
                "weakest_ppm": round(min(amplitudes) * math.sqrt(len(shape.ACTIVE)) * 1e6),
            }
        )
    return rows


def _read(rows):
    if not isinstance(rows, (tuple, list)) or not 1 <= len(rows) <= 90:
        raise ValueError("supply 1 to 90 measured bands")
    fields = ("index", "level_mdb", "phase_mdeg")
    if not all(isinstance(r, dict) and all(type(r.get(f)) is int for f in fields) for r in rows):
        raise ValueError("supply integer band indices, millidecibels and millidegrees")
    a = sorted((r["index"], r["level_mdb"], r["phase_mdeg"]) for r in rows)
    if len({z[0] for z in a}) != len(a) or not all(
        0 <= k < 90 and 0 <= p < TURN for k, _, p in a
    ):
        raise ValueError("use distinct indices 0–89 and phases in [0,360000)")
    return a


def _windows(rows, width):
    """Maximal sets spanning at most width in level. A tied boundary stays in."""
    masks = {
        sum(1 << j for j, (_, q, _) in enumerate(rows) if base <= q <= base + width)
        for _, base, _ in rows
    }
    return sorted(v for v in masks if not any(v != m and (v | m) == m for m in masks))


def _sweep(rows, i, level_width, phase_width):
    """Place the lower circular endpoint on band i and sweep one turn of slope.

    Each other band contributes |k_j-k_i| closed arcs of slope. Integer
    event keys preserve strict order since distinct rational endpoints
    with denominators <= 89 differ by at least 1/89^2 millidegrees.
    """
    origin, level, phase = rows[i]
    scale = 90**2
    active = 1 << i
    events = []
    for j, (k, y, p) in enumerate(rows):
        if i == j or abs(y - level) > level_width:
            continue
        bit = 1 << j
        if phase_width >= TURN:
            active |= bit
            continue
        d = abs(k - origin)
        initial = (p - phase - phase_width if k > origin else phase - p) % TURN
        # The interval that starts before zero can end exactly at zero.
        if initial + phase_width >= TURN:
            active |= bit
            events.append(((initial + phase_width - TURN) * scale // d, 1, bit, 0, 1))
        for start in range(initial, d * TURN, TURN):
            events.append((start * scale // d, 0, bit, start, d))
            stop = start + phase_width
            if stop < d * TURN:
                events.append((stop * scale // d, 1, bit, 0, 1))
    yield active, 0, 1
    events.sort()
    for _, ending, bit, num, den in events:
        if ending:
            active &= ~bit
        else:
            active |= bit
            yield active, num, den


def _fraction(value):
    f = Fraction(value)
    return [f.numerator, f.denominator]


def _witness(rows, taken, anchor, num, den, width):
    active = [r for j, r in enumerate(rows) if (taken >> j) & 1]
    levels = [q for _, q, _ in active]
    mid = Fraction(max(levels) + min(levels), 2)
    k, _, p = rows[anchor]
    slope = Fraction(num, den)
    phases = [(v - p - (j - k) * slope) % TURN for j, _, v in active]
    if max(phases) > width:
        raise ArithmeticError("circular interval missed its reported point")
    offset = (p - k * slope + max(phases) / 2) % TURN
    return {
        "kept": [v[0] for v in active],
        "level_mdb": _fraction(mid),
        "intercept_mdeg": _fraction(offset),
        "slope_mdeg_per_band": _fraction(slope),
    }


def fit(rows, *, level_mdb=1000, phase_mdeg=5000):
    """Maximum joint support and entire set of forced or exchangeable decisions.

    Each tolerance applies to one input coefficient, not the product.
    None leaves that coordinate free. When the volume is nonzero,
    a witness splits each residual four ways with opposite signs.
    """
    r = _read(rows)
    if not all(v is None or (type(v) is int and v >= 0) for v in (level_mdb, phase_mdeg)):
        raise ValueError("tolerances must be nonnegative integers or None")
    levels = [q for _, q, _ in r]
    w = max(levels) - min(levels) if level_mdb is None else 8 * level_mdb
    h = TURN if phase_mdeg is None else min(TURN, 8 * phase_mdeg)
    choices = _windows(r, w)
    best = any_kept = always = 0
    optimum = None
    # Every maximal candidate has a first band in the circular interval.
    # At a fixed lower endpoint, support can increase only at an entry.
    for i in range(len(r)):
        legal = [m for m in choices if m & (1 << i) and m.bit_count() >= best]
        if not legal:
            continue
        possible = reduce(or_, legal)
        for mask, num, den in _sweep(r, i, w, h):
            if (mask & possible).bit_count() < best:
                continue
            for window in legal:
                accepted = mask & window
                n = accepted.bit_count()
                if n > best:
                    best = n
                    any_kept = always = accepted
                    optimum = (accepted, i, num, den)
                elif n == best:
                    any_kept |= accepted
                    always &= accepted
        if best == len(r):
            break
    if optimum is None:
        raise ArithmeticError("at least one band is always feasible")
    witness = _witness(r, *optimum, h)

    def indices(mask):
        return [k for i, (k, _, _) in enumerate(r) if (mask >> i) & 1]

    return {
        "observed": len(r),
        "level_mdb": level_mdb,
        "phase_mdeg": phase_mdeg,
        "kept": best,
        "minimum_dropped": len(r) - best,
        "witness": witness,
        "always_kept": indices(always),
        "always_dropped": indices(~any_kept),
        "exchangeable": indices(any_kept ^ always),
    }


def corrections(rows, report):
    """An attaining repair in the units of each of the four original cells.

    The first two cells get the signed change, the other two its negative.
    """
    r = _read(rows)
    w = report["witness"]
    mid = Fraction(*w["level_mdb"])
    intercept = Fraction(*w["intercept_mdeg"])
    slope = Fraction(*w["slope_mdeg_per_band"])
    out = []
    for k, q, p in r:
        if k not in w["kept"]:
            continue
        add = (mid - q) / 4
        spin = ((intercept + slope * k - p + TURN // 2) % TURN - TURN // 2) / 4
        for field, x in (("level_mdb", add), ("phase_mdeg", spin)):
            if report[field] is not None and abs(x) > report[field]:
                raise ValueError("witness exceeds an allowance")
        out.append(
            {"index": k, "level_change_mdb": _fraction(add), "phase_change_mdeg": _fraction(spin)}
        )
    if len(out) != report["kept"]:
        raise ValueError("witness size differs")
    return out
