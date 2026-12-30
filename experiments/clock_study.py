"""Measure real WWV/WWVH frames and test follow-up plans on their calendar words."""

from __future__ import annotations

import argparse
import json
import wave
from pathlib import Path

import numpy as np

from closure import broadcast, time_window, timecode

from . import data

SOURCES = json.loads((data.HERE / "clock.json").read_bytes())
NAMES = ("b4_1803", "b4_0103_faded", "b4_20mhz_0101")
PLANS = {
    "next": (1, 0, 0),
    "wait": (4, 0, 0),
    "fade": (4, 5, 0),
    "wrong": (4, 0, 1),
    "both": (4, 5, 1),
    "short": (3, 5, 1),
}


def source(offline=True, gh=False):
    (name,) = SOURCES
    if not offline:
        original = data.CAT
        try:
            data.CAT = SOURCES
            data.download("clock", github=gh)
        finally:
            data.CAT = original
    path = data.RAW / name
    data.check(path, SOURCES[name])
    return path


def load(path):
    with np.load(path, allow_pickle=False) as obj:
        if set(obj.files) != set(NAMES):
            raise ValueError("expected all three AC0G-B4 minutes")
        return {name: obj[name] for name in NAMES}


def export(directory: Path, data):
    directory.mkdir(parents=True, exist_ok=False)
    for key, samples in data.items():
        path = directory / (key + ".wav")
        with path.open("xb") as raw, wave.open(raw, "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(1000)
            out.writeframes(samples.astype("<i2").tobytes())
        x, fs = broadcast.wav(path)
        if fs != 1000 or not np.array_equal(x, samples):
            raise ValueError("incorrect WAV conversion")


def stress(x):
    """Instrument controls. Perturb only the existing waveform, with no tile wrap."""
    tests = {}
    original = np.arange(len(x))
    for ppm in (-125, 0, 125):
        resampled = np.interp(original / (1 + ppm * 1e-6), original, x, right=0.0)
        for delay in (0, 357, 7341):
            for direction in (-1, 1):
                samples = np.r_[np.zeros(delay), resampled]
                r = broadcast.inspect(177.0 + direction * 0.4 * samples, 1000)
                cal = r["calendar"]
                tests[f"{ppm}/{delay}/{direction}"] = {
                    "labels": cal["labels"] if cal else [],
                    "status": r["status"],
                    "start_ms": [s["start_ms"] for s in r["frames"]],
                }
    return tests


def study(*, offline=True, gh=False):
    path = source(offline, gh)
    raw = load(path)
    readings = {}
    controls = {}
    for key, values in raw.items():
        if values.dtype.kind != "i" or values.shape != (60000,):
            raise ValueError("expected a minute of demodulated 1 kHz data")
        reading = broadcast.inspect(values, 1000)
        readings[key] = reading
        controls[key] = stress(values)
    faded = readings[NAMES[1]]
    plan = {}
    if faded["calendar"] and 1 < faded["calendar"]["count"] <= 512:
        for name, (horizon, fade, wrong) in PLANS.items():
            plan[name] = time_window.design(
                faded["calendar"]["labels"], minutes=horizon, fade=fade, errors=wrong
            )
    return {
        "schema": "closure-clock-study/1",
        "status": "exploratory, published descriptions known before analysis",
        "input_sha256": data.digest(path),
        "bit_seconds": list(timecode.SECONDS),
        "readings": readings,
        "faded_plans": plan,
        "controls": controls,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--gh", action="store_true")
    p.add_argument("--out", type=Path, help="write or verify a new study JSON")
    p.add_argument("--wav", type=Path, help="export the three minutes to a new local folder")
    args = p.parse_args()
    if args.wav:
        export(args.wav, load(source(args.offline, args.gh)))
    if args.out:
        data.write(args.out, study(offline=args.offline, gh=args.gh))
    if not args.out and not args.wav:
        print(data.canonical(study(offline=args.offline, gh=args.gh)))
