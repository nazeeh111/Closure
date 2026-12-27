"""Receiver-relative line measurements. Unresolved frames remain explicit."""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import median

import numpy as np
from quartzlab import dsp


@dataclass(frozen=True)
class Reading:
    hz: float | None
    sigma_hz: float | None
    status: str
    snr_db: float | None = None
    rival_hz: float | None = None


def rejected(reason):
    return Reading(None, None, reason)


def scatter(x):
    m = np.median(x)
    return float(1.4826 * np.median(np.abs(x - m)))


def line(iq, rate, *, expected=0.0, width=3.0, rail=0.999):
    """One non-overlapping, complex baseband frame. Hz, positive for exp(+i wt)."""
    x = np.asarray(iq, dtype=complex)
    n = len(x)
    if (
        x.ndim != 1
        or n < 64
        or not (0 < rate < math.inf)
        or not (3 * rate / n < width < rate / 2 - abs(expected))
    ):
        raise ValueError("need >=64 samples with a resolved, in-band carrier search")
    if not np.all(np.isfinite(x)):
        return rejected("gap")
    if rail is not None and (np.abs(x.real).max() >= rail or np.abs(x.imag).max() >= rail):
        return rejected("clipped")
    power = dsp.spectrum(x)
    df = rate / n
    offset = (np.arange(n) - n // 2) * df - expected
    box = np.flatnonzero(abs(offset) <= width)
    k = box[np.argmax(power[box])]
    if not (power[k] > 1e-22):
        return rejected("silent")
    noise = max(1e-24, float(np.median(power[box]) / np.log(2)))
    snr = dsp.db(power[k] / noise)
    if snr < 13:
        return Reading(None, None, "weak", snr)
    if abs(offset[k]) + df >= width:
        return Reading(None, None, "edge", snr)
    f, _ = dsp.tone(x, rate, offset[k] + expected, taper=True)
    alt = box[abs(box - k) >= 3]
    k2 = alt[np.argmax(power[alt])]
    if power[k2] > power[k] * 0.5:
        return Reading(None, None, "split", snr, float(offset[k2]))
    # A width floor, not a thermal-noise confidence interval.
    return Reading(
        float(f - expected),
        df / 2,
        "ok",
        snr,
        float(offset[k2]) if power[k2] > noise * 20 else None,
    )


def combine(frames):
    """Keep the per-window failures. Never fill a missing half of an epoch."""
    if not frames:
        return rejected("gap")
    good = [r for r in frames if r.status == "ok"]
    if len(good) * 2 <= len(frames):
        return next(r for r in frames if r.status != "ok")
    hz = np.array([r.hz for r in good])
    rivals = [r.rival_hz for r in good if r.rival_hz is not None]
    return Reading(
        float(np.median(hz)),
        max(scatter(hz), median(r.sigma_hz for r in good)),
        "ok",
        median(r.snr_db for r in good),
        median(rivals) if rivals else None,
    )


def measure(iq, rate, expected=0.0, width=3.0, rail=0.999):
    """Split exact multiples of 20 s for robustness. Do not cross file gaps."""
    size = round(rate * 20)
    if size >= 64 and len(iq) % size == 0:
        return combine(
            [
                line(iq[i : i + size], rate, expected=expected, width=width, rail=rail)
                for i in range(0, len(iq), size)
            ]
        )
    return line(iq, rate, expected=expected, width=width, rail=rail)


def calibrate(ideal, measured):
    """Least-squares complex Jones response using known input Jones vectors as columns."""
    e, v = np.asarray(ideal, complex), np.asarray(measured, complex)
    if (
        e.ndim != 2
        or e.shape[0] != 2
        or e.shape != v.shape
        or not np.all(np.isfinite(e))
        or not np.all(np.isfinite(v))
        or np.linalg.matrix_rank(e) != 2
        or np.linalg.cond(e) > 10
    ):
        raise ValueError("need two well-separated calibration states")
    J = v @ np.linalg.pinv(e)
    if np.linalg.matrix_rank(J) != 2 or np.linalg.cond(J) > 10:
        raise ValueError("unstable Jones response")
    return J, float(np.linalg.norm(J @ e - v) / np.linalg.norm(v))


def polarized(iq, rate, jones, *, expected=0.0, width=3.0):
    """Paired coherent samples. +/- are mathematical circular ports, never automatic O/X."""
    v, J = np.asarray(iq, complex), np.asarray(jones, complex)
    if (
        v.ndim != 2
        or v.shape[0] != 2
        or v.shape[1] < 64
        or J.shape != (2, 2)
        or not np.all(np.isfinite(v))
        or not np.all(np.isfinite(J))
        or np.linalg.cond(J) > 10
    ):
        raise ValueError("invalid paired samples or unstable Jones calibration")
    if np.max(np.abs(v.real)) >= 0.999 or np.max(np.abs(v.imag)) >= 0.999:
        raise ValueError("paired input clipped")
    x, y = np.linalg.solve(J, v)
    plus, minus = (x - 1j * y) / np.sqrt(2), (x + 1j * y) / np.sqrt(2)
    a, b = np.mean(abs(x) ** 2), np.mean(abs(y) ** 2)
    xy = np.mean(x * y.conj())
    if a + b < 1e-20:
        raise ValueError("no polarization signal")
    p, m = (measure(z, rate, expected, width, None) for z in (plus, minus))
    # Keep the common oscillator out of the frequency difference. Suppress leakage-only ports.
    power = [np.mean(abs(z) ** 2) for z in (plus, minus)]
    if min(power) < 1e-3 * max(power):
        if power[0] < power[1]:
            p = rejected("leakage")
        else:
            m = rejected("leakage")
    return {
        "plus": p,
        "minus": m,
        "split_hz": None if None in (p.hz, m.hz) else p.hz - m.hz,
        "stokes": [float(z) for z in (a + b, a - b, 2 * xy.real, -2 * xy.imag)],
    }
