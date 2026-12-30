"""Build the self-contained broadcast clock instrument from the derived traces."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from closure import broadcast, comparison_html

from . import clock_study, compare_lab, data

ARCHIVE = [
    ("b4_0103_faded", "fade", "Faded signal", "The hour bit fades"),
    ("b4_1803", "strong", "Strong signal", "All 31 bits readable"),
    ("b4_20mhz_0101", "control", "20 MHz control", "No supported frame"),
]


def traces():
    """Magnitudes of 20 ms coherent averages, in tenths of an input count."""
    raw = clock_study.load(clock_study.source())
    out = {}
    for name, x in raw.items():
        r = broadcast.inspect(x, 1000)
        trace = broadcast._mix(x, 1000)
        start = r["frames"][0]["start_ms"] if r["frames"] else 0
        t = start + np.arange(0, 60_000, 20)
        out[name] = [
            round(abs(trace[i + 20] - trace[i]) / 2) if 0 <= i and i + 20 < len(trace) else None
            for i in t
        ]
    return out


def render():
    records = json.loads((data.EVIDENCE / "clock-study.json").read_bytes())["readings"]
    curves = json.loads((data.EVIDENCE / "clock-traces.json").read_bytes())
    cases = []
    for name, key, label, note in ARCHIVE:
        read = records[name]
        frames = read["frames"]
        if len(frames) > 1:
            raise ValueError("archived example contains more than one minute")
        if frames:
            frames[0]["trace"] = curves[name]
        cases.append(
            {
                "key": key,
                "label": label,
                "note": note,
                "phase_ms": read["phase_ms"],
                "status": "supported" if frames else "no_frame",
                "frames": frames,
                "raw": None if frames else curves[name],
            }
        )
    return comparison_html.pack(
        comparison_html.ROOT.parent / "clockview", cases, (data.ROOT / "NOTICE.md").read_text()
    )


def run(*, check=False, page=None):
    target = page or data.ROOT / "docs" / "clock.html"
    compare_lab.write(target, render().encode(), check)
    print(target, data.digest(target))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--page", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    run(check=args.check, page=args.page)
