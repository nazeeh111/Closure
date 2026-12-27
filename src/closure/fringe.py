"""Infer a two-tone frequency difference from square-law power alone."""

from __future__ import annotations

import math

import numpy as np


def _frame(x, rate):
    if (
        x.ndim != 1
        or not 128 <= len(x) <= 1_000_000
        or not 0 < rate < math.inf
        or len(x) / rate < 15
    ):
        raise ValueError("need at least 15 s and 128 to 1,000,000 evenly spaced samples")


def _vertex(p, index):
    """Parabolic peak on a log spectrum, in bins. Used only for internal maxima."""
    a, b, c = np.log(np.maximum(p[index - 1 : index + 2], np.finfo(float).tiny))
    curvature = a - 2 * b + c
    return (0.5 * (a - c) / curvature) if curvature < 0 else 0.0


def estimate(power, rate):
    """Return an unsigned intensity oscillation and a conditional weaker/stronger power ratio.

    The input must be linear power (not voltage, logarithmic dB, or complex samples).
    A common phase rotation on the original voltages at any instant is unobservable.
    The ratio additionally assumes two stationary tones and negligible background.
    """
    x = np.asarray(power)
    if np.iscomplexobj(x):
        raise ValueError("use linear power only")
    x = np.asarray(x, dtype=float)
    _frame(x, rate)
    if not np.isfinite(x).all():
        return {"status": "missing"}
    if np.min(x) < 0:
        raise ValueError("negative linear power")
    if np.max(x) == 0:
        return {"status": "constant"}
    x = x / x.max()
    n = len(x)
    t = np.arange(n, dtype=float)
    t = (t - t.mean()) / n
    base = np.column_stack([np.ones(n), t])
    y = x - base @ np.linalg.lstsq(base, x, rcond=None)[0]
    energy = float(y @ y)
    if energy < 1e-12 * n:
        return {"status": "constant"}
    # Only search three cycles through 0.4 of the sample rate. Aliasing remains possible.
    spectrum = abs(np.fft.rfft(y * np.hanning(n), 4 * n)) ** 2
    upper = math.ceil(1.6 * n)
    k = 12 + int(np.argmax(spectrum[12:upper]))
    offset = _vertex(spectrum, k) if 12 < k < upper - 1 else 0.0
    cycles = (k + offset) / 4
    phase = 2 * np.pi * cycles * t
    design = np.column_stack([base, np.cos(phase), np.sin(phase)])
    beta = np.linalg.lstsq(design, x, rcond=None)[0]
    r = x - design @ beta
    fraction = max(0.0, float(1.0 - (r @ r) / energy))
    if beta[0] <= 0:
        return {"status": "unstable"}
    visibility = float(np.hypot(*beta[2:]) / beta[0])
    # A candidate is a frequency to check, not evidence of two propagation modes.
    strong = (
        fraction >= 0.25
        and 0.4 <= visibility <= 1.15
        and abs(beta[1]) <= beta[0]
        and int(np.argmax(spectrum)) == k
    )
    ratio = None
    if strong and visibility <= 1.0:
        ratio = (visibility / (1.0 + math.sqrt(1 - visibility * visibility))) ** 2
    return {
        "status": "strong" if strong else "candidate",
        "difference_hz": float(cycles * rate / n),
        "visibility": visibility,
        "explained": fraction,
        "two_tone_power_ratio": ratio,
    }


def resolved(iq, rate):
    """Independent complex-spectrum comparator. No input from a power prediction."""
    x = np.asarray(iq, dtype=complex)
    _frame(x, rate)
    if not np.isfinite(x).all() or not np.any(x):
        return None
    n = len(x)
    bins = 4 * n
    p = abs(np.fft.fftshift(np.fft.fft(x * np.hanning(n), bins))) ** 2
    grid = np.arange(bins)
    peaks = (p > np.roll(p, -1)) & (p >= np.roll(p, 1))
    a = int(np.argmax(p))
    b = int(np.argmax(p * peaks * (abs(grid - a) >= 12)))
    if (
        not peaks[b]
        or abs(a - b) < 12
        or max(abs(a - 2 * n), abs(b - 2 * n)) > 1.6 * n
        or abs(a - b) >= 1.6 * n
        or p[b] < 0.20 * p[a]
    ):
        return None
    support = (abs(grid - a) <= 6) | (abs(grid - b) <= 6)
    if p[support].sum() < 0.60 * p.sum():
        return None
    fa = (a + _vertex(p, a) - 2 * n) * rate / bins
    fb = (b + _vertex(p, b) - 2 * n) * rate / bins
    return {
        "difference_hz": float(abs(fa - fb)),
        "power_ratio": float(p[b] / p[a]),
    }
