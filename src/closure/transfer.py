"""Compare two co-frequency recordings, without choosing either stream's skywave mode."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from quartzlab.dsp import tone


@dataclass(frozen=True)
class Beat:
    hz: float
    lag_samples: int
    coherence: float
    confirmation: float
    status: str


def beat(a, b, rate, *, width=1.0, max_lag=10, min_coherence=0.5):
    """Fit b[t+lag] against a[t] on the first half. Confirm frequency and lag out of sample.

    Unsynchronized phases are allowed. The second half only sets the acceptance decision.
    """
    a, b = np.asarray(a, complex), np.asarray(b, complex)
    if (
        a.ndim != 1
        or a.shape != b.shape
        or not (np.isfinite(a).all() and np.isfinite(b).all())
        or not 0 < width < rate / 2
        or not 0 < min_coherence <= 1
        or type(max_lag) is not int
        or not 0 <= max_lag <= 100
        or not 64 <= len(a) // 2 - 2 * max_lag <= 1_000_000
    ):
        raise ValueError("invalid or short paired recording")
    k = len(a) // 2
    n = k - 2 * max_lag
    offsets = np.arange(-max_lag, max_lag + 1)
    window = np.hanning(n)

    def cross(i):
        x = a[i + max_lag : i + max_lag + n]
        y = np.lib.stride_tricks.sliding_window_view(b[i : i + k], n)
        denom = np.sqrt(np.sum(window * abs(x) ** 2) * np.sum(window * abs(y) ** 2, axis=1))
        return (window * x.conj())[None, :] * y / np.maximum(denom[:, None], 1e-25)

    xy = cross(0)
    bins = 2 ** int(np.ceil(np.log2(2 * n)))
    f = np.fft.fftfreq(bins, 1 / rate)
    mask = abs(f) <= width
    spectrum = abs(np.fft.fft(xy, n=bins, axis=1)[:, mask])
    r, j = np.unravel_index(np.argmax(spectrum), spectrum.shape)
    hz, _ = tone(xy[r], rate, f[mask][j])
    osc = np.exp(-2j * np.pi * hz * np.arange(n) / rate)
    fit = float(abs(xy[r] @ osc))
    confirmation = float(abs(cross(k)[r] @ osc))
    lag = int(offsets[r])
    if abs(hz) + rate / bins >= width or (max_lag and abs(lag) == max_lag):
        status = "boundary"
    elif min(fit, confirmation) < min_coherence:
        status = "unconfirmed"
    else:
        status = "ok"
    return Beat(hz, lag, fit, confirmation, status)


def envelope_delays(a, b, rate, *, span_s=18.0, block=30):
    """Phase-blind lag of shared fading. Each row is one frame. Never bridge a missing row.

    Infer the local lag from an average of within-frame Pearson correlations.
    Compare the same central support at every lag, normalizing each segment separately.
    """
    a, b = np.asarray(a), np.asarray(b)
    if (
        a.ndim != 2
        or b.shape != a.shape
        or type(block) is not int
        or block < 1
        or len(a) % block
        or not 0 < rate < np.inf
        or not 0 < span_s < np.inf
    ):
        raise ValueError("inconsistent frame grid")
    m = round(span_s * rate)
    n = a.shape[1] - 2 * m
    if m < 1 or n < 64:
        raise ValueError("insufficient common support")
    curves = []
    for i in range(0, len(a), block):
        x, y = abs(a[i : i + block, m:-m]).astype(float), abs(b[i : i + block]).astype(float)
        good = np.isfinite(x).all(axis=1) & np.isfinite(y).all(axis=1)
        x, y = x[good], y[good]
        if len(x) < max(1, block // 2):
            curves.append(np.full(2 * m + 1, np.nan))
            continue
        x -= x.mean(axis=1, keepdims=True)
        y -= y.mean(axis=1, keepdims=True)

        # Dot the demeaned central envelope with every candidate shifted segment.
        def sums(v):
            z = np.cumsum(np.pad(v, ((0, 0), (1, 0))), axis=1)
            return z[:, n:] - z[:, :-n]

        norm = np.sqrt(
            np.sum(x * x, axis=1)[:, None] * np.maximum(0.0, sums(y * y) - sums(y) ** 2 / n)
        )
        p = np.fft.rfft(y, axis=1) * np.fft.rfft(x, n=y.shape[1], axis=1).conj()
        cross = np.fft.irfft(p, n=y.shape[1], axis=1)[:, : 2 * m + 1]
        curves.append(np.mean(np.clip(cross / np.maximum(norm, 1e-20), -1.0, 1.0), axis=0))
    return np.arange(-m, m + 1) / rate, np.array(curves)


def track_delays(lags, curves, threshold=0.25):
    """A boundary or unconvincing block has no estimated delay."""
    out = []
    for avg in curves:
        k = np.argmax(avg)
        if not np.isfinite(avg[k]) or k in (0, len(avg) - 1) or avg[k] < threshold:
            out.append(np.nan)
        else:
            out.append(lags[k])
    return np.array(out)


def affine_clock(times_s, lag_s):
    """Theil–Sen fit. Residuals assess departures from one free-running clock."""
    t, x = np.asarray(times_s), np.asarray(lag_s)
    if t.shape != x.shape or t.ndim != 1 or not np.isfinite(t).all() or (np.diff(t) <= 0).any():
        raise ValueError("expected increasing times")
    valid = np.flatnonzero(np.isfinite(x))
    if len(valid) < 3:
        raise ValueError("insufficient timed features")
    a, b = np.triu_indices(len(valid), 1)
    i, j = valid[a], valid[b]
    slope = float(np.median((x[j] - x[i]) / (t[j] - t[i])))
    zero = float(np.median(x[valid] - slope * t[valid]))
    return zero, slope
