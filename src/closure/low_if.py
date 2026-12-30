"""Read the 100 Hz WWV time signal around a translated audio carrier.

A narrow complex carrier and its two modulation sidebands share a receiver
phase. Keep three separate readings. A pair of sidebands can interfere
destructively in the ordinary amplitude envelope.
"""

from __future__ import annotations

import numpy as np

from . import broadcast

MODES = ("envelope", "lower", "upper")


def locate(samples, rate, center=1000):
    """Pick the strongest median 1 Hz bin in the requested ±50 Hz passband."""
    if (
        type(rate) is not int
        or not 4000 <= rate <= 96_000
        or type(center) is not int
        or not 400 <= center <= rate / 2 - 400
    ):
        raise ValueError("give a translated carrier at least 400 Hz from DC and Nyquist")
    if not 60 * rate <= len(samples) <= 360 * rate:
        raise ValueError("expected 60–360 seconds of continuous samples")
    x = np.asarray(samples)
    if x.ndim != 1 or x.dtype.kind not in "fiu" or not np.isfinite(x).all():
        raise ValueError("expected a finite real recording")
    v = x[: rate * 12].reshape(12, rate)
    spectrum = np.abs(np.fft.rfft(v * np.hanning(rate), axis=1))
    line = np.median(spectrum[:, center - 50 : center + 51], axis=0)
    return int(center - 50 + np.argmax(line))


def _smooth(signal, taps):
    window = np.hanning(taps)
    return np.convolve(signal, window / window.sum(), mode="same")


def baseband(samples, rate, carrier):
    """Translate at a whole-Hz carrier, integrate to 1 kHz and suppress images."""
    seconds, rest = divmod(len(samples), rate)
    tone = np.exp((-2j * np.pi * carrier / rate) * np.arange(rate))
    boundaries = (np.arange(1001, dtype=np.int64) * rate + 500) // 1000
    result = np.empty(seconds * 1000 + rest * 1000 // rate, dtype=np.complex128)
    mean = np.mean(samples)
    for k in range(seconds + bool(rest)):
        x = samples[k * rate : (k + 1) * rate]
        m = len(x) * 1000 // rate
        mixed = np.r_[0, np.cumsum((x - mean) * tone[: len(x)])]
        result[1000 * k : 1000 * k + m] = np.diff(mixed[boundaries[: m + 1]]) * 2_000 / rate
    return _smooth(result, 5)


def channels(u):
    """Complex slowly varying amplitudes around the carrier and each side."""
    tone = np.exp(2j * np.pi * (np.arange(len(u)) % 10) / 10)
    mid = _smooth(u, 41)
    lower = _smooth(u * tone, 41)
    upper = _smooth(u * tone.conj(), 41)
    return mid, lower, upper, tone


def traces(samples, rate, center=1000):
    """Return an envelope and two carrier-referenced, single-sideband signals."""
    carrier = locate(samples, rate, center)
    u = baseband(samples, rate, carrier)
    mid, lower, upper, tone = channels(u)
    unit = np.divide(mid.conj(), np.abs(mid), out=np.zeros_like(mid), where=abs(mid) > 0)
    return carrier, {
        "envelope": abs(u),
        "lower": (lower * unit * tone.conj()).real,
        "upper": (upper * unit * tone).real,
    }


def examine(samples, rate, *, center=1000, errors=0):
    carrier, signals = traces(samples, rate, center)
    readings = {k: broadcast.inspect(v, 1000, errors=errors) for k, v in signals.items()}
    return {"carrier_hz": carrier, "readings": readings}
