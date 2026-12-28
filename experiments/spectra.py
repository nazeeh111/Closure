"""Build a compact public spectrogram and amplitude comparison, not a raw radio archive."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

import numpy as np

from .data import EVIDENCE, write
from .paired import streams

DAY = "2024-05-10"
RATE = 10
SECONDS = 60
CENTERS = (12, 30, 48)
HOP = 20
FREQUENCY_BINS = 121


def slice_db(raw):
    """Three 20 s Hann power spectra per minute. No padding between frames or over gaps."""
    a = np.asarray(raw, complex)
    if a.shape != (1440, SECONDS * RATE):
        raise ValueError("need 24 hours of labelled minutes at ten complex samples/s")
    n = RATE * HOP
    w = np.hanning(n)
    spectra = []
    # Each output column is instantaneous time context within one labelled minute.
    for mid in CENTERS:
        x = a[:, mid * RATE - n // 2 : mid * RATE + n // 2]
        z = np.fft.fftshift(np.fft.fft(w * x, axis=1), axes=1) / w.sum()
        centre = z.shape[1] // 2
        spectra.append(20 * np.log10(np.maximum(1.0e-12, abs(z[:, centre - 60 : centre + 61]))))
    return np.stack(spectra, axis=1).reshape(-1, FREQUENCY_BINS)


def halfhour(x):
    """One 60 s envelope per half hour, chosen by a fixed coverage rule."""
    a = x[:, 4].astype(complex)
    b = x[:, 9].astype(complex)
    ok = np.isfinite(a).all(axis=1) & np.isfinite(b).all(axis=1)
    for z in (a, b):
        ok &= np.maximum(abs(z.real).max(axis=1), abs(z.imag).max(axis=1)) < 0.999
    out = []
    for j in range(48):
        ids = np.flatnonzero(ok[30 * j : 30 * (j + 1)]) + j * 30
        if not len(ids):
            out.append(None)
            continue
        i = int(ids[np.argmin(abs(ids - (30 * j + 15)))])
        out.append({"minute": i, "a": amplitude(a[i]), "b": amplitude(b[i])})
    return out


def amplitude(z):
    u = abs(z)
    scale = u.max()
    if scale <= 0:
        return None
    return base64.b64encode(np.rint(255 * u / scale).astype("u1").tobytes()).decode("ascii")


def build(raw):
    note = json.loads((EVIDENCE / f"{DAY}.json").read_text())
    layers = []
    for k in (4, 9):
        d = slice_db(raw[:, k])
        # Absolute peak scale relative to this packed stream's full scale.
        coded = np.where(
            np.isfinite(d), 1 + np.rint(np.clip((d + 96) * 254 / 96, 0, 254)), 0
        ).astype("u1")
        layers.append(base64.b64encode(coded.tobytes()).decode("ascii"))
    return {
        "date": DAY,
        "windows": list(CENTERS),
        "bins": FREQUENCY_BINS,
        "floor_db": -96,
        "step_hz": 0.05,
        "start_hz": -3,
        "multiband": layers[0],
        "single": layers[1],
        "examples": halfhour(raw),
        "lag_s": note["lag_s"],
        "anchor_s": note["if_initial_lag_s"],
        "fixed_s": note["fixed_initial_lag_s"],
        "observed_beat": note["minute_beat_hz"],
        "control_hz": 0.139,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    write(args.out, build(streams(DAY, "storm")))
