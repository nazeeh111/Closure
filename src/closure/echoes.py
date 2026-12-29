"""Compare the two halves of a known noise burst before the sounder's sweeps.

Distance to a real spectrum with unknown linear phase measures a spectral
property. A large distance need not be atmospheric. See the experiment notes.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np

from .sounder import PILOT_HZ, RATE, audio, prefix, resample, verify_prefix

REFERENCE_SHA256 = "175d9d2b39bea5ded2863c02a0c8e4e958a896c27d8a38ee08d50b6d4fa39a29"
FRAME = 1536
NFFT = 2048
LAGS = 16384
STEP_US = 1e6 * NFFT / RATE / LAGS
FIRST, LAST = 71, 179  # 1.109375 to 2.796875 ms
BINS = 800
GATE = 44  # 687.5 microseconds


def phase_distance(samples, *, grid=16384):
    """Bound normalized squared distance to any real gain per bin and linear phase.

    Every row is separately normalized and may have an arbitrary phase, delay
    and signed real spectrum. The output bounds the mean across rows. Zero
    amplitude rows have no phase information and must be masked by the caller.
    """
    a = np.asarray(samples, dtype=np.complex128)
    if (
        a.ndim != 2
        or not 1 <= a.shape[0] <= 64
        or not 3 <= a.shape[1] <= 2048
        or type(grid) is not int
        or not 2 * a.shape[1] <= grid <= 65536
        or not np.isfinite(a).all()
    ):
        raise ValueError("need finite spectra and an adequate delay grid")
    scale = np.max(np.maximum(abs(a.real), abs(a.imag)), axis=1)
    if (scale == 0).any():
        raise ValueError("zero spectrum has no phase")
    u = a.real / scale[:, None] + 1j * (a.imag / scale[:, None])
    weight = abs(u) ** 2
    power = weight.sum(axis=1)
    coherent = abs(np.fft.fft(u * u, grid, axis=1)).max(axis=1) / power
    index = np.arange(a.shape[1])
    centroid = (weight * index).sum(axis=1) / power
    variance = (weight * (index - centroid[:, None]) ** 2).sum(axis=1) / power
    # Rotate away the mean index and the phase at the exact maximum. The
    # projected real part there has zero derivative. The normalized second
    # derivative is bounded by the weighted variance at every angle.
    error = 0.5 * (math.pi / grid) ** 2 * variance
    high = (1 - coherent) / 2
    # Clip each row separately. One loose grid correction on a perfect
    # ramp must not dilute another row's evidence for a positive residual.
    low = np.maximum(0.0, high - error / 2 - 1e-12)
    return float(np.mean(low)), float(np.mean(np.minimum(0.5, high + 1e-12)))


def spectrum(x, start, offset=0.0):
    """Split one 1.92 s segment into non-overlapping, windowed analytic spectra."""
    n = round(start * RATE)
    v = x[n : n + 10 * FRAME]
    if n < 0 or len(v) != 10 * FRAME or not np.isfinite(v).all():
        raise ValueError("noise burst absent or truncated")
    tuned = v * np.exp(-2j * np.pi * offset * np.arange(len(v)) / RATE)
    return np.fft.fft(tuned.reshape(10, FRAME) * np.sqrt(np.hanning(FRAME)), NFFT, axis=1)[:, :BINS]


def reference(path):
    """Pinned April 2024 transmit waveform. Only the first noise sequence is used."""
    file = Path(path)
    if (
        file.stat().st_size != 979924
        or hashlib.sha256(file.read_bytes()).hexdigest() != REFERENCE_SHA256
    ):
        raise ValueError("expected the original HamSCI voicetx1 2024 reference WAV")
    raw, rate = audio(file)
    spec = spectrum(resample(raw, rate), 13.3545)
    if not np.all(np.linalg.norm(spec, axis=1) > 1e-10):
        raise ValueError("empty template")
    return spec, REFERENCE_SHA256


def transfer(ref, rx):
    """Regularized transfer on the audio band. The multiplier is real and positive inside."""
    freq = np.arange(BINS) * RATE / NFFT
    taper = (1 - np.cos(np.pi * np.clip(np.minimum(freq - 360, 2820 - freq) / 360, 0, 1))) / 2
    power = abs(ref) ** 2
    # Use a frame-specific floor. The ratio changes by a positive scalar
    # under an uncalibrated reference level, removed by row normalization.
    return rx * np.conj(ref) * taper / (power + 0.04 * power.mean(axis=1, keepdims=True))


def normalized(spec):
    peak = np.max(abs(spec), axis=1, keepdims=True)
    if (peak < 1e-15).any() or not np.isfinite(peak).all():
        raise ValueError("unusable spectrum")
    z = spec / peak
    return z / np.linalg.norm(z, axis=1, keepdims=True)


def centered(spec, span):
    """Align to the strongest aggregate lag. No interpolation over measurements."""
    y = np.fft.ifft(normalized(spec), LAGS, axis=1)
    tau = np.arange(-span, span + 1)
    power = np.mean(abs(y[:, tau]) ** 2, axis=0)
    peak = int(tau[power.argmax()])
    ratio = math.sqrt(float(power.max()) / max(float(np.median(power)), 1e-30))
    lag = np.arange(-LAST, LAST + 1)
    z = y[:, peak + lag]
    h = (z * np.conj(z[:, LAST, None])).mean(axis=0) / power.max()
    p = np.mean(abs(z) ** 2, axis=0) / power.max()
    return h, p, peak, ratio


def lag_max(v):
    return (FIRST + int(np.argmax(v[FIRST : LAST + 1]))) * STEP_US


def diagnose(ref, rx):
    """Before/after products here use the first and last five frames of one burst."""
    h = transfer(ref, rx)
    direct, _, start, snr = centered(h, 4096)
    if abs(start) > 3584 or snr < 8:
        return {"status": "no_reference_match", "peak_to_floor": snr, "lag_us": start * STEP_US}
    side = direct[LAST + GATE] - np.conj(direct[LAST - GATE])
    # Cancel a common complex bandpass up to a real magnitude response.
    q = h[:5] * h[5:].conj()
    c, p, k, _ = centered(q, 256)
    if abs(k) >= 240:
        return {
            "status": "unstable_lag",
            "peak_to_floor": snr,
            "lag_us": start * STEP_US,
            "shape": [float(side.real), float(side.imag)],
        }
    mirror = abs(c[LAST:] - np.conj(c[LAST::-1]))
    folded = np.sqrt(p[LAST:] + p[LAST::-1])
    # No reference waveform enters the ordinary received-power comparator.
    auto = abs(np.fft.ifft(np.mean(abs(normalized(rx)) ** 2, axis=0), LAGS))[: LAST + 1]
    bounds = phase_distance(q)
    contrast = float(mirror[FIRST:].max())
    # A noiseless single delayed copy can have an excellent marker match
    # but an identically zero mirror residual. Its argmax carries no delay.
    supported = contrast >= 0.05 and bounds[0] >= 0.0025
    return {
        "status": "issued" if supported else "no_contrast",
        "lag_us": start * STEP_US,
        "peak_to_floor": snr,
        "pair_peak_us": k * STEP_US,
        "delay_us": lag_max(mirror) if supported else None,
        "folded_us": lag_max(folded),
        "autocorrelation_us": lag_max(auto),
        "shape": [float(side.real), float(side.imag)],
        "phase_residual_fraction": list(bounds),
        "mirror_height": contrast,
    }


def issue(record, samples, template):
    spec, digest = template
    result = {
        "schema": "closure-echo/1",
        "reference_sha256": digest,
        "prefix": record.copy(),
        "status": record["status"],
    }
    if samples is None:
        return result
    rx = spectrum(samples, record["tone_end_s"] + 0.538, record["tone_hz"] - PILOT_HZ)
    if (np.linalg.norm(rx, axis=1) < 1e-10).any():
        return {**result, "status": "empty_burst"}
    return {**result, **diagnose(spec, rx)}


def predict(path, template):
    return issue(*prefix(path), template)


def verify_forecast(path, decision, expected, template):
    """Require the external receipt and reproduce every forecast field before reveal."""
    from .network import decode

    file = Path(decision)
    if file.stat().st_size > 32000:
        raise ValueError("unexpected echo prediction length")
    raw = file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("prediction receipt mismatch")
    record = decode(raw)
    if type(record) is not dict or type(record.get("prefix")) is not dict:
        raise ValueError("expected an echo prediction and prefix")
    verify_prefix(path, record["prefix"])

    def same(a, b):
        if type(a) != type(b):
            return False
        if isinstance(a, dict):
            return a.keys() == b.keys() and all(same(x, b[k]) for k, x in a.items())
        if isinstance(a, list):
            return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b, strict=True))
        if isinstance(a, float):
            return math.isfinite(a) and abs(a - b) <= 1e-7
        return a == b

    if not same(record, predict(path, template)):
        raise ValueError("echo prediction differs from the recording prefix")
    return record
