"""Post-release sensitivity of spacing measurements to two different phase interventions."""

from __future__ import annotations

import argparse
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from .data import EVIDENCE, write
from .power import STATIONS, TOL, label, reduce_frames

N = 200
RATE = 10.0
REPEATS = 127
SEED = 20261228
SLOPES = (0.0025, 0.01, 0.025)


def centered(n):
    return (np.arange(n) - (n - 1) / 2) / n


def residual(v):
    """Linear detrending on a regular grid, along the last axis."""
    t = centered(v.shape[-1])
    return v - v.mean(axis=-1, keepdims=True) - ((v * t).sum(axis=-1, keepdims=True) / (t @ t)) * t


def periodogram(x):
    """Unnormalized, fourfold padded spectrum of linearly detrended intensity."""
    n = x.shape[-1]
    w = np.hanning(n)
    u = residual(abs(x) ** 2)
    return abs(np.fft.rfft(w * u, 4 * n, axis=-1)) ** 2


@lru_cache(maxsize=4)
def power_window(n):
    """Squared moduli of the frequency-to-frequency linear map on intensity."""
    modes = np.fft.ifft(np.eye(n), axis=-1)
    kernel = np.fft.fft(residual(modes) * np.hanning(n), 4 * n, axis=-1)
    return abs(kernel[:, : 2 * n + 1]) ** 2


def expected_spectrum(magnitudes):
    """Exact mean periodogram under independent uniform Fourier phases of complex voltage."""
    n = magnitudes.shape[-1]
    energy = magnitudes**2
    r = np.fft.ifft(abs(np.fft.fft(energy, axis=-1)) ** 2, axis=-1).real / n**2
    # The constant term is removed before windowing.
    r[..., 0] = 0
    return np.maximum(r, 0) @ power_window(n)


def spacing(s):
    """Vectorized frequency step of register 004. No surrogate-specific selection."""
    if s.shape[-1] != 2 * N + 1:
        raise ValueError("expected the 20-second spectral grid")
    k = np.argmax(s[..., 12:320], axis=-1) + 12
    around = np.take_along_axis(s, k[..., None] + np.array([-1, 0, 1]), axis=-1)
    a, b, c = np.moveaxis(np.log(np.maximum(around, np.finfo(float).tiny)), -1, 0)
    curve = a - 2 * b + c
    offset = np.divide(
        0.5 * (a - c), curve, where=(curve < 0) & (k > 12) & (k < 319), out=np.zeros_like(a)
    )
    return np.round((k + offset) * RATE / (4 * N), 8)


def hits(pred, truth):
    return (abs(pred - truth) <= TOL + 1.0e-12).sum(axis=-1)


def random_phases(mag, rng, n):
    phases = rng.uniform(-np.pi, np.pi, (n, *mag.shape))
    return np.fft.ifft(mag * np.exp(1j * phases), axis=-1)


def spectral_control(voltage, forecasts, truth, rng):
    # Draw independently for each frame. Keep intact candidate and label sets.
    valid = np.isfinite(forecasts) & np.isfinite(truth)
    y = truth[valid]
    if not len(y):
        return {"paired": 0}
    x = voltage[valid]
    mag = abs(np.fft.fft(x, axis=-1))
    target = forecasts[valid]
    if not np.allclose(spacing(periodogram(x)), target, rtol=0, atol=1.1e-8):
        raise ValueError("disagreement with registered peak extraction")
    counts = np.zeros(REPEATS, dtype=int)
    for i in range(0, len(y), 16):
        waves = random_phases(mag[i : i + 16], rng, REPEATS)
        counts += hits(spacing(periodogram(waves)), y[i : i + 16])
    proxy = spacing(expected_spectrum(mag))
    q = np.quantile(counts, [0.05, 0.50, 0.95], method="nearest")
    return {
        "paired": len(y),
        "observed_hits": int(hits(target, y)),
        "mean_spectrum_hits": int(hits(proxy, y)),
        "random_phase_quantiles": q.tolist(),
        "random_phase_hits": counts.tolist(),
    }


def drift_control(x, y, slope):
    """A quadratic common phase that preserves every instantaneous intensity."""
    t = centered(N) * N / RATE
    z = x * np.exp(1j * np.pi * slope * t**2)
    if not np.allclose(abs(x) ** 2, abs(z) ** 2, rtol=1e-12, atol=1e-16):
        raise ValueError("voltage rotation changed intensity")
    # Observe whether a two-peak label exists with the very same acceptance gate.
    v = np.array([r[0] if (r := label(row)) is not None else np.nan for row in z])
    old, new = np.isfinite(y), np.isfinite(v)
    both = old & new
    return {
        "observations": len(y),
        "original": int(old.sum()),
        "retained": int(both.sum()),
        "retained_spacing": int(hits(v[both], y[both])),
        "newly_resolved": int((~old & new).sum()),
    }


def run():
    p = json.loads((EVIDENCE / "power-forecast.json").read_text())["predictions"]
    s = json.loads((EVIDENCE / "power-scores.json").read_text())
    out = {"seed": SEED, "repeats": REPEATS, "sites": {}}
    for j, site in enumerate(STATIONS):
        frames = reduce_frames(site, lambda x: np.asarray(x[:N], complex).copy())
        result = out["sites"][site] = {}
        for k, f in enumerate(sorted(frames, key=float)):
            raw = frames[f]
            forecasts = p[site][f]
            measured = s[site][f]
            ix = [i for i, r in enumerate(forecasts) if "difference_hz" in (r or {})]
            a = np.array([raw[i] for i in ix])
            guesses = np.array([forecasts[i]["difference_hz"] for i in ix])
            original = spacing(periodogram(a))
            if not np.allclose(guesses, original, rtol=0, atol=1.1e-8):
                raise ValueError("candidate differs from published forecast")
            group = result[f] = {}
            for i, field in enumerate(("same", "later")):
                rows = [measured["labels"][minute] for minute in ix]
                y = np.array([row[i][0] if row and row[i] else np.nan for row in rows])
                rng = np.random.default_rng([SEED, j, k, i])
                stats = spectral_control(a, guesses, y, rng)
                if stats["paired"] != measured[field]["paired"] or stats.get(
                    "observed_hits"
                ) != measured[field].get("hits"):
                    raise ValueError("score mismatch")
                group[field] = stats
                if i == 0:
                    cases = group["chirp_hz_per_s"] = {}
                    for r in SLOPES:
                        for sign in (-1, 1):
                            slope = r * sign
                            cases[str(slope)] = drift_control(a, y, slope)
            print(site, f, "complete", flush=True)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    value = run()
    if args.check:
        if value != json.loads(args.output.read_text()):
            raise ValueError("phase control mismatch")
        print("PASS phase controls")
    else:
        write(args.output, value)
