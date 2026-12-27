"""Make two local QuartzLab SigMF experiments from a verified W2NAF archive."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from quartzlab.recording import write_bundle

from closure.inputs import stamp, utc

from .paired import streams
from .powerpair import DAYS


def export(x, day, folder):
    """Write only complete minutes, starting a new timestamped capture after every gap."""
    if day not in DAYS or x.shape != (1440, 10, 600):
        raise ValueError("expected one verified receiver day")
    start = utc(day + "T00:00:00Z")
    folder.mkdir(parents=True, exist_ok=False)
    for name, column in (("multiband", 4), ("single", 9)):
        raw = x[:, column]
        minutes = np.flatnonzero(np.isfinite(raw).all(axis=1))
        if not len(minutes):
            raise ValueError(f"no complete minutes for {name}")
        caps = [
            {
                "core:sample_start": j * 600,
                "core:global_index": int(m) * 600,
                "core:datetime": stamp(start + int(m) * 60),
                "core:frequency": 10_000_000,
            }
            for j, m in enumerate(minutes)
            if j == 0 or m != minutes[j - 1] + 1
        ]
        write_bundle(folder / name, raw[minutes].reshape(-1), 10, caps, {})
        print(name, len(minutes), "complete minutes", len(caps), "captures", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("day", choices=DAYS)
    p.add_argument("folder", type=Path)
    a = p.parse_args()
    epoch = "hardware" if a.day == DAYS[0] else "storm"
    export(streams(a.day, epoch), a.day, a.folder)
