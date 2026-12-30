"""Within-step gain and phase checks on the WWV characterization tones.

For each tone take two short observations while its prescribed level is
constant. A guard from six adjacent projections supplies an explicit,
hypothetical bound on additive error. It is never a noise guarantee.
"""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np

from . import repeat

FREQUENCIES = (-4000, -3000, -2000, 2000, 3000, 4000)
NEAR = (0, -25, 25, -35, 35, -45, 45)
TIMES = (150, 650)
UNIT = 10**9


def project(y, rate, carrier_eighths):
    """Direct complex tone projection at native rate with a Hann window."""
    if type(rate) is not int or not 12000 <= rate <= 96000 or len(y) != repeat.at(200, rate):
        raise ValueError("expected 200 ms of 12–96 kHz signal")
    if type(carrier_eighths) is not int or abs(carrier_eighths) > 800:
        raise ValueError("carrier offset outside +/-100 Hz")
    y = np.asarray(y)
    if y.ndim != 1 or not np.isfinite(y).all():
        raise ValueError("expected finite samples")
    grid = np.add.outer(FREQUENCIES, NEAR) + carrier_eighths / 8
    win = np.hanning(len(y))
    p = np.exp((-2j * np.pi / rate) * grid[:, :, None] * np.arange(len(y)))
    values = (y * win * p).sum(axis=2) / win.sum()
    return [
        {
            "amplitude": round(UNIT * float(abs(row[0]))),
            "phase_mdeg": round(1000 * math.degrees(float(np.angle(row[0])))),
            "guards": [round(UNIT * float(abs(x))) for x in row[1:]],
        }
        for row in values
    ]


def observe(rx, minute_ms, offset_frames, carrier_eighths):
    """Use only the first noise alignment and carrier from the selection stage."""
    if (
        type(minute_ms) is not int
        or type(offset_frames) is not int
        or abs(offset_frames) > repeat.at(60, rx.rate)
    ):
        raise ValueError("check nominal minute and initial alignment")
    rows = []
    for step in range(10):
        sections = []
        for ms in TIMES:
            u = repeat.at(minute_ms + (13 + step) * 1000 + ms, rx.rate) + offset_frames
            v = u + repeat.at(200, rx.rate)
            scale = 2 ** (rx.bits - 1) if rx.form == 1 else 1
            lines = project(rx.read(u, v) / scale, rx.rate, carrier_eighths)
            sections.append({"samples": [u, v], "lines": lines})
        rows.append({"step": step, "sections": sections})
    return {
        "rate": rx.rate,
        "minute_ms": minute_ms,
        "offset_frames": offset_frames,
        "carrier_eighths": carrier_eighths,
        "steps": rows,
    }


def _limits(first, last, multiplier):
    a, b = first["amplitude"], last["amplitude"]
    c, d = max(first["guards"]), max(last["guards"])
    if min(a, b) <= 0 or a < 3 * c or b < 3 * d or a <= multiplier * c or b <= multiplier * d:
        return None
    lo = Fraction(b - multiplier * d, a + multiplier * c)
    hi = Fraction(b + multiplier * d, a - multiplier * c)
    return lo, hi


def _gap(intervals):
    # Exact minimum multiplicative spread among one value per interval.
    # If the maximum lower end exceeds the minimum upper end, both are
    # necessary. Clipping every interval to that span attains it.
    i = max(intervals, key=lambda f: intervals[f][0])
    j = min(intervals, key=lambda f: intervals[f][1])
    ratio = max(Fraction(1), intervals[i][0] / intervals[j][1])
    return {
        "extremes_hz": [int(i), int(j)] if ratio > 1 else [],
        "ratio": [ratio.numerator, ratio.denominator],
        "spread_mdb": round(20000 * math.log10(float(ratio))),
        "over_2db": ratio.numerator**10 > 10 * ratio.denominator**10,
    }


def _angle(lines, indices, multiplier):
    """Circular distance after subtracting allowance for phase of every phasor."""
    turn = 360000
    signed = 0
    error = 0
    for i, w in zip(indices, (1, -2, 1), strict=True):
        a, b = lines[i]
        signed += (b["phase_mdeg"] - a["phase_mdeg"]) * w
        for v in (a, b):
            fraction = multiplier * max(v["guards"]) / v["amplitude"]
            # Outward millidegree allowance, including phase rounding.
            error += abs(w) * (1 + math.ceil(math.degrees(math.asin(fraction)) * 1000))
    value = (signed + turn // 2) % turn - turn // 2
    return {"angle_mdeg": value, "guard_mdeg": error, "remaining_mdeg": max(0, abs(value) - error)}


def compare(step, *, multiplier=1):
    if type(multiplier) is not int or multiplier not in (0, 1, 2, 3):
        raise ValueError("use zero to three guard amplitudes")
    a, b = step["sections"]
    lines = list(zip(a["lines"], b["lines"], strict=True))
    if len(lines) != 6:
        raise ValueError("expected six tone pairs")
    valid = {}
    for hz, (x, y) in zip(FREQUENCIES, lines, strict=True):
        interval = _limits(x, y, multiplier)
        if interval is not None:
            valid[hz] = interval
    phases = {}
    for side, ii in [("negative", (0, 1, 2)), ("positive", (3, 4, 5))]:
        if all(FREQUENCIES[k] in valid for k in ii):
            phases[side] = _angle(lines, ii, multiplier)
    robust = None
    if len(valid) >= 4:
        robust = min(
            (_gap({k: v for k, v in valid.items() if k != d}) for d in valid),
            key=lambda trial: Fraction(*trial["ratio"]),
        )
    return {
        "step": step["step"],
        "usable_hz": list(valid),
        "eligible": len(valid) >= 4,
        "gain": _gap(valid) if len(valid) >= 4 else None,
        "one_loss": robust,
        "phase": phases,
    }


def summarize(measurement):
    out = {}
    for factor in range(4):
        pairs = [compare(step, multiplier=factor) for step in measurement["steps"]]
        early = pairs[:5]
        out[str(factor)] = {
            "pairs": pairs,
            "eligible_early": sum(v["eligible"] for v in early),
            "gain_early": sum(bool(v["gain"] and v["gain"]["over_2db"]) for v in early),
            "one_loss_early": sum(bool(v["one_loss"] and v["one_loss"]["over_2db"]) for v in early),
            "phase_early": sum(
                any(o["remaining_mdeg"] > 20000 for o in v["phase"].values()) for v in early
            ),
        }
    return out
