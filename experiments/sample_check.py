"""Recount sparse answers and measure a Gqrx pulse directly with the standard library."""

from __future__ import annotations

import hashlib
import json
import math
import struct
import wave
from datetime import datetime, timedelta
from pathlib import Path

if __package__:
    from .clock_check import SLOTS, encode, require
else:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from clock_check import SLOTS, encode, require

ROOT = Path(__file__).resolve().parents[1]
SAVE = ROOT / "evidence/sample-check.json"


def response(slot, label):
    minute = datetime.fromisoformat(label) + timedelta(minutes=1 + slot // 60)
    return encode(minute)[SLOTS.index(slot % 60)]


def recount(r):
    obs = r["observed"]
    plan = r["plan"]
    require(len(r["frames"]) == 1 and plan["step_minutes"] == 1, "one acquired minute")
    chosen = plan["sparse"]["plans"][obs["plan"]]
    require(chosen["slots"] == sorted(set(obs["slots"])) == obs["slots"], "slot order")
    bits = []
    gaps = []
    for slot, reading in zip(chosen["slots"], obs["measurements"], strict=True):
        sample = ((r["first_ms"] + 60000 + slot * 1000) * r["rate"] + 500) // 1000
        require(reading["slot"] == slot and reading["sample"] == sample, "sample offset")
        require(sample >= r["rate"] * r["acquisition_seconds"], "overlap with prefix")
        if sample + r["rate"] > r["available"]:
            require(
                reading["status"] == "outside_recording" and "shifts" not in reading,
                "outside recording",
            )
            answer = "?"
        else:
            shifts = reading["shifts"]
            answer = shifts[0] if shifts in ("000", "111") else "?"
        require(reading["answer"] == answer, "unstable symbol")
        bits.append(answer)
        if answer == "?":
            gaps.append(slot)
    require("".join(bits) == obs["answers"], "answer string")
    fits = []
    for label in r["labels"]:
        wrong = [
            slot
            for slot, b in zip(obs["slots"], bits, strict=True)
            if b != "?" and b != response(slot, label)
        ]
        if len(wrong) <= plan["wrong_bits"]:
            fits.append({"label": label, "disagreements": wrong})
    require(fits == obs["matches"], "label selection")
    duration = gaps[-1] - gaps[0] + 1 if gaps else 0
    require(
        duration == obs["missing_span"]
        and (duration <= plan["erased_run_s"]) == obs["within_fade"],
        "loss span",
    )
    return {
        "initial": len(r["labels"]),
        "requested": len(chosen["slots"]),
        "unread": gaps,
        "remaining": len(fits),
    }


def direct(row):
    """Take five 100 ms Hann-weighted projections of native PCM in each sideband."""
    path = ROOT / "work/data/code-tone-b.wav"
    with path.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == row["hash"], "wrong audio file")
    (reading,) = row["observed"]["measurements"]
    require(reading["slot"] == 21 and row["carrier_hz"] == 1004, "slot and carrier")
    with wave.open(str(path), "rb") as w:
        fs = w.getframerate()
        require((w.getnchannels(), w.getsampwidth(), fs) == (2, 2, 48000), "PCM format")
        w.setpos(reading["sample"])
        x = [l for l, r in struct.iter_unpack("<hh", w.readframes(fs)) if l == r]
        require(len(x) == fs, "duplicate channels")
    n = fs // 10
    hann = [0.5 * (1 - math.cos(2 * math.pi * k / (n - 1))) for k in range(n)]
    magnitudes = {}
    for frequency in [904, 1004, 1104]:
        angle = -2 * math.pi * frequency / fs
        w = [h * complex(math.cos(angle * k), math.sin(angle * k)) for k, h in enumerate(hann)]
        powers = []
        for ms in [50, 250, 350, 650, 850]:
            start = ms * fs // 1000
            z = sum(a * b for a, b in zip(x[start : start + n], w, strict=True))
            powers.append(round(2 * abs(z) / sum(hann), 3))
        magnitudes[str(frequency)] = powers
    ratios = [max(magnitudes[key][1:3]) / magnitudes[key][0] for key in ("904", "1104")]
    require(max(ratios) < 0.10, "late energy inconsistent with short pulse check")
    choices = {response(21, t): t for t in row["labels"]}
    require(len(choices) == 2 and reading["answer"] == "0", "separation")
    return {
        "at_sample": reading["sample"],
        "windows_ms": [50, 250, 350, 650, 850],
        "amplitude_pcm": magnitudes,
        "middle_to_early": [round(x, 5) for x in ratios],
        "predictions": choices,
    }


def audit():
    items = json.loads((ROOT / "evidence/clock-samples.json").read_bytes())["cases"]
    require(set(items) == {"iq-a", "iq-b", "tone-a", "tone-b", "tone-c", "iq-open"}, "case set")
    return {
        "schema": "closure-sample-check/1",
        "decisions": {k: recount(v) for k, v in items.items()},
        "pulse": direct(items["tone-b"]),
    }


if __name__ == "__main__":
    result = audit()
    require(result == json.loads(SAVE.read_bytes()), "sample audit differs")
    print("PASS six prefix decisions and both Gqrx sidebands", result["pulse"])
