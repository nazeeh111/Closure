"""Phase-blind fluctuation measurement on a matched pair of narrowband receivers."""

from __future__ import annotations

import numpy as np


def fluctuation(a, b, rate, step=2, minimum=0.5):
    """Return finite-difference RMS intensity frequency in Hz or abstain.

    Inputs are already time aligned. Arbitrary pointwise phase rotations, constant
    gains and constant additive power backgrounds cancel. The ratio is not a
    measurement of the absolute speed of ionospheric plasma.
    """
    a, b = np.asarray(a), np.asarray(b)
    if (
        a.ndim != 1
        or a.shape != b.shape
        or type(step) is not int
        or not 0 < step < len(a) / 8
        or not 0 < rate < np.inf
        or not 0 < minimum < 1
    ):
        raise ValueError("invalid aligned frame")
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        return {"status": "missing"}
    x, y = abs(a.astype(complex)) ** 2, abs(b.astype(complex)) ** 2
    x -= x.mean()
    y -= y.mean()
    norm = np.linalg.norm(x) * np.linalg.norm(y)
    if norm <= 1e-26:
        return {"status": "constant"}
    corr = float(x @ y / norm)
    if corr < minimum:
        return {"status": "incoherent", "correlation": corr}
    ratio = np.mean((x[step:] - x[:-step]) * (y[step:] - y[:-step])) / np.mean(x * y)
    if not 0 < ratio <= 4:
        return {"status": "invalid moment", "correlation": corr}
    return {
        "status": "ok",
        "correlation": corr,
        "rate_hz": float(np.sqrt(ratio) * rate / (2 * np.pi * step)),
    }


def separation(iq, rate):
    """Two-line control. Only compact spectra with two separated resolved peaks."""
    x = np.asarray(iq, complex)
    w = np.hanning(len(x))
    p = abs(np.fft.fft(x * w)) ** 2
    f = np.fft.fftfreq(len(x), 1 / rate)
    a = int(np.argmax(p))
    away = abs(f - f[a]) > max(0.07, 3 * rate / len(x))
    b = int(np.argmax(p * away))
    if not (abs(f[a]) <= 3 and abs(f[b]) <= 3 and p[b] > 0.25 * p[a] > 0):
        return None
    main = (abs(f - f[a]) <= 1.55 * rate / len(x)) | (abs(f - f[b]) <= 1.55 * rate / len(x))
    if p[main].sum() < 0.7 * p.sum():
        return None
    # A single beat above Nyquist is not identifiable.
    sep = float(abs(f[a] - f[b]))
    return sep if sep < rate / 2 else None
