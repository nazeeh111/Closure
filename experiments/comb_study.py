"""Register 015. Adjacent 200 ms segments inside each transmitted tone plateau."""

from __future__ import annotations

import argparse
import io
import json
import re
import wave

import numpy as np

from closure import comb, repeat

from . import data
from . import shape_study as earlier

INPUTS = (
    "experiments/COMB.md",
    "experiments/comb_study.py",
    "src/closure/comb.py",
    "src/closure/repeat.py",
    "src/closure/audio_code.py",
    "experiments/clock_holdout.py",
    "experiments/clock-holdout.json",
    "evidence/shape-issue.json",
)
PLAN = data.EVIDENCE / "comb-prediction.json"
TARGET = data.EVIDENCE / "comb-outcome.json"
NOTE = data.EVIDENCE / "comb-readback.json"


def reference():
    raw = earlier.old.source.acquire("unlabeled", offline=True).read_bytes()
    steps = []
    with wave.open(io.BytesIO(raw), "rb") as w:
        if w.getframerate() != 48000 or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError("reference format")
        for j in range(10):
            row = []
            for t in comb.TIMES:
                start = 48000 * (13 + j) + 48 * t
                w.setpos(start)
                y = np.frombuffer(w.readframes(9600), "<i2")
                row.append(
                    {"samples": [start, start + 9600], "lines": comb.project(y / 32768, 48000, 0)}
                )
            steps.append({"step": j, "sections": row})
    return {"rate": 48000, "minute_ms": 0, "offset_frames": 0, "carrier_eighths": 0, "steps": steps}


def measure(key):
    training = json.loads(earlier.ISSUE.read_bytes())["first"][key]
    first = training["copies"][0]
    if not first["lock"]:
        raise ValueError("missing acquisition")
    rx = repeat.Receiver(earlier.old.source.acquire(key, offline=True).read_bytes())
    record = comb.observe(
        rx, training["minute_ms"], first["offset_frames"], first["carrier_eighths"]
    )
    for a, b in rx.intervals:
        if any(a < v["interval"][1] + rx.rate and b > v["interval"][0] for v in training["copies"]):
            raise ValueError("tone overlaps prior noise comparison")
    return record


def packet(trace):
    return {"measurement": trace, "checks": comb.summarize(trace)}


def issue():
    return {
        "schema": "closure-comb-issue/1",
        "inputs": {k: data.digest(data.ROOT / k) for k in INPUTS},
        "source": packet(reference()),
        "pilot": packet(measure("iq-open")),
        "target": "iq-b",
        "gain_hits_required": 2,
        "phase_hits_required": 1,
        "denominator": 5,
        "gain_strictly_above_mdb": 2000,
        "phase_strictly_above_mdeg": 20000,
        "guard_multiplier": 1,
    }


def public():
    r = json.loads(NOTE.read_bytes())
    if (
        r["tag"] != "predictions-015"
        or r["absent"] != [TARGET.name]
        or r["files"] != {"evidence/comb-prediction.json": data.digest(PLAN)}
        or r["inputs"] != len(INPUTS)
        or not all(re.fullmatch(r"[a-f0-9]{40}", r[k]) for k in ("tag_object", "tree", "commit"))
    ):
        raise ValueError("invalid public record")


def scores():
    public()
    plan = issue()
    if data.canonical(plan) != PLAN.read_text():
        raise ValueError("published method or pilot changed")
    target = packet(measure("iq-b"))
    checks = [plan[k]["checks"]["1"] for k in ("source", "pilot")]
    r = target["checks"]["1"]
    return {
        "schema": "closure-comb-result/1",
        "prediction": data.digest(PLAN),
        "target": target,
        "primary_pass": r["gain_early"] >= 2
        and all(a["eligible_early"] == 5 and a["gain_early"] == 0 for a in checks),
        "phase_pass": r["phase_early"] >= 1 and all(a["phase_early"] == 0 for a in checks),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("issue", "scores", "replay"))
    stage = parser.parse_args().stage
    if stage == "issue":
        if TARGET.exists():
            raise ValueError("replay the published comparison")
        data.write(PLAN, issue())
    elif stage == "scores":
        data.write(TARGET, scores())
    else:
        if data.canonical(scores()) != TARGET.read_text():
            raise ValueError("scores changed")
        print("PASS all 30 tone steps")
