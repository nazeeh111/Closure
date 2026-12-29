"""A paired all-pass check that fixes gain, sample indices, and the exact frequency pair."""

from __future__ import annotations

import hashlib

import numpy as np

from closure import sounder, sweeps, voltage

from . import echo_files as files
from .data import EVIDENCE, write
from .dispersion import POLES, filter_signal
from .voltage_study import decision

ORIGIN = 640
LENGTH = 2000
SAMPLE = slice(ORIGIN, ORIGIN + LENGTH)


def pcm(y):
    counts = np.rint(y)
    if np.max(abs(counts)) > 32767:
        raise ValueError("clipped control")
    return counts.astype("<i2")


def score(x, f, g):
    d = voltage.examine(8000, 0, f, g, x[SAMPLE])
    return {
        "status": decision(d),
        "energy": d["energy"],
        "wrong": d["minimum_wrong_energy"],
        "witness": d["witness_error_energy"],
    }


def study():
    x = sounder.resample(*sounder.audio(files.file(files.TX_REF, "reference")))
    events = sweeps.locate(x)
    results = {}
    for slot, n, _ in events:
        for delay in (10, 14, 18, 22):
            lo, hi = n - ORIGIN, n + LENGTH + ORIGIN
            pair = x[lo:hi] + 0.55 * x[lo - delay : hi - delay]
            filtered = [filter_signal(pair, pole, 4) for pole in POLES]
            scale = 24000 / max(np.max(abs(r)) for r in [pair, *filtered])
            baseline = pcm(pair * scale)
            picked = sweeps.tones(baseline[SAMPLE] / 32768)
            if not picked or picked["ratio"] < 0.18:
                raise ValueError("lost reference peak")
            f, g = [round(picked[k], 6) for k in ("first_hz", "second_hz")]
            d = {"hz": [f, g], "input": score(baseline, f, g)}
            for pole, signal in zip(POLES, filtered, strict=True):
                # The exact integer vector tested before restoration is a slice
                # of the one and only input to the reverse filter.
                observed = pcm(signal * scale)
                restored = pcm(filter_signal(observed[::-1], pole, 4)[::-1])
                error = abs(restored[SAMPLE].astype(int) - baseline[SAMPLE])
                d[str(pole)] = {
                    "padded_sha256": hashlib.sha256(observed.tobytes()).hexdigest(),
                    "before": score(observed, f, g),
                    "after": score(restored, f, g),
                    "max_difference_counts": int(error.max()),
                }
            results[f"{delay}/{slot}"] = d
        print("Same PCM", slot, flush=True)
    return {
        "scope": "synthetic digital comparison on one archived reference, frozen timings and fitted pair",
        "source": files.TX_REF,
        "rate": 8000,
        "start": ORIGIN,
        "samples": LENGTH,
        "cases": results,
    }


if __name__ == "__main__":
    write(EVIDENCE / "pcm-pair.json", study())
