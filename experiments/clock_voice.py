"""Extract the three short Utah time announcements for local listening.

These are portions of a third-party recording. Keep the generated clips local.
Listen first, before reading the results table. No speech recognition is used.
"""

from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np

from closure import receiver_clock

from . import clock_holdout as h


def export(directory):
    src = h.acquire("tone-a", offline=True)
    mono, fs, layout = receiver_clock.read(src.read_bytes())
    if (fs, layout["available"]) != (8000, 1558272):
        raise ValueError("unexpected Utah recording")
    directory.mkdir(parents=True, exist_ok=False)
    for number, t in enumerate((44.5, 104.5, 164.5), 1):
        v = mono[round(t * fs) : round((t + 7.75) * fs)].astype("<i2")
        name = directory / f"voice-{number}.wav"
        with name.open("xb") as out, wave.open(out, "wb") as target:
            target.setparams((1, 2, fs, 0, "NONE", "raw"))
            target.writeframes(v.tobytes())
        with wave.open(str(name)) as test:
            if test.readframes(len(v)) != v.tobytes() or not np.array_equal(
                v, mono[round(t * fs) : round((t + 7.75) * fs)]
            ):
                raise ValueError("announcement extraction changed the samples")
        print(name, t, "s", len(v), "samples")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    export(p.parse_args().directory)
