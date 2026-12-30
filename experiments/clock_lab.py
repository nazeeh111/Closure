"""Build the self-contained broadcast clock instrument from the derived traces."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from closure import broadcast, comparison_html, low_if, receiver_clock

from . import clock_holdout, clock_study, compare_lab, data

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


CHECKS = [
    (
        "iq-b",
        "minute",
        "W2NAF",
        "Two possible minutes",
        "10 MHz · 15 November 2021 · Complex samples",
    ),
    ("tone-a", "utah", "Utah WebSDR", "Start or end?", "5 MHz · 10 August 2021 · AM audio"),
    (
        "tone-b",
        "carrier",
        "Gqrx",
        "Three readings of one carrier",
        "15 MHz · 7 December 2026 · Translated audio",
    ),
]


def other_cases():
    """Construct the additional cases from the statements actually issued before reveal."""
    adjusted = json.loads((data.EVIDENCE / "clock-amend-issue.json").read_bytes())["readings"]
    translated = json.loads((data.EVIDENCE / "clock-if-issue.json").read_bytes())["files"]
    names = json.loads(clock_holdout.TARGET.read_bytes())
    clock_holdout.check_names(names)
    for key, slug, label, note, subtitle in CHECKS:
        q = adjusted[key]
        original = translated[key]["readings"]["envelope"] if key in translated else q
        item = {
            "key": slug,
            "label": label,
            "note": note,
            "subtitle": subtitle,
            "phase_ms": original["phase_ms"],
            "frames": original["frames"],
            "status": "supported",
            "layout": {**q["layout"], "ignored_after_riff": q["unused_bytes"]},
            "reference": int(clock_holdout.reference_time(key, names[key]).timestamp() * 1000),
        }
        if key in translated:
            item.update(kind="translated", carrier=translated[key]["carrier_hz"], other={})
            for name in ("upper", "lower"):
                r = translated[key]["readings"][name]
                item["other"][name] = {
                    "frames": r["frames"],
                    "status": "supported",
                    "phase_ms": r["phase_ms"],
                }
        else:
            item.update(kind=q["layout"]["mode"], checks=q["marker"]["checks"])
        yield key, item


def other_traces():
    result = {}
    for k, r in other_cases():
        raw = clock_holdout.acquire(k, offline=True).read_bytes()
        src = raw[: len(raw) - r["layout"]["ignored_after_riff"]]
        x, fs, _ = receiver_clock.read(src, iq=r["kind"] == "iq")
        if r["kind"] == "translated":
            _, signals = low_if.traces(x, fs)
            fs = 1000
            x = signals["envelope"]
        z = broadcast._mix(x, fs)
        row = []
        for f in r["frames"]:
            t = f["start_ms"] + np.arange(0, 60000, 20)
            row.append(
                [
                    round(abs(z[i + 20] - z[i]) / 2) if i >= 0 and i + 20 < len(z) else None
                    for i in t
                ]
            )
        result[k] = row
    return result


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
    extra = json.loads((data.EVIDENCE / "clock-station-traces.json").read_bytes())
    fragments = json.loads((data.EVIDENCE / "clock-samples.json").read_bytes())["cases"]
    for k, item in other_cases():
        item["fragment"] = fragments[k]["full_analysis"]["fragment"]
        for f, values in zip(item["frames"], extra[k], strict=True):
            f["trace"] = values
        cases.append(item)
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
