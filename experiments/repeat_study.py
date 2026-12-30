"""Register 014. Choose signed spectral contrasts before opening the held windows."""

from __future__ import annotations

import argparse
import json
import re

from closure import repeat

from . import clock_holdout as source
from . import data

INPUTS = (
    "experiments/REPEAT.md",
    "experiments/clock-holdout.json",
    "experiments/clock_holdout.py",
    "src/closure/audio_code.py",
    "src/closure/repeat.py",
    "experiments/repeat_study.py",
)
TIMES = {"iq-open": 10310, "iq-a": 277160, "iq-b": 23640}
CASES = {
    "network": ("iq-b", "iq-open"),
    "pilot": ("iq-open",),
    "w2naf": ("iq-b",),
    "kiwi": ("iq-a",),
}
METHOD = data.EVIDENCE / "repeat-method.json"
ISSUE = data.EVIDENCE / "repeat-issue.json"
SCORES = data.EVIDENCE / "repeat-scores.json"


def receipt(stage):
    return data.EVIDENCE / f"repeat-{stage}-readback.json"


def public(stage):
    if stage not in {"method", "issue"}:
        raise ValueError("unknown stage")
    extra = stage == "issue"
    names = [METHOD] + ([receipt("method"), ISSUE] if extra else [])
    observed = json.loads(receipt(stage).read_bytes())
    required = {
        "tag": "predictions-014" if extra else "methods-014",
        "files": {str(p.relative_to(data.ROOT)): data.digest(p) for p in names},
        "absent": [SCORES.name] + ([] if extra else [ISSUE.name]),
        "inputs": len(INPUTS),
    }
    if not all(observed.get(k) == v for k, v in required.items()) or not all(
        re.fullmatch(r"[a-f0-9]{40}", observed[k]) for k in ("commit", "tree", "tag_object")
    ):
        raise ValueError("unexpected public receipt")
    return observed


def read(key, half, prior=None):
    raw = source.acquire(key, offline=True).read_bytes()
    rx = repeat.Receiver(raw)
    z = repeat.reference(source.acquire("unlabeled", offline=True).read_bytes(), rx.rate)
    ctx = repeat.measure(rx, z, TIMES[key], half, prior)
    spans = ctx["intervals"]
    if len(spans) != 10:
        raise ValueError("unexpected interval count")
    for n, s in enumerate(repeat.STARTS):
        m = repeat.at(TIMES[key] + 1000 * (s + half), rx.rate)
        if any(a < m or b > m + rx.rate for a, b in spans[5 * n : 5 * n + 5]):
            raise ValueError("read across a reserved second boundary")
    if prior and any(a < d and c < b for a, b in spans for c, d in prior["intervals"]):
        raise ValueError("scoring depends on a selection sample")
    return ctx


def method():
    # No target spectra during development. Only the pilot and reference.
    a = read("iq-open", 0)
    b = read("iq-open", 1, a)
    selection = repeat.select(a)
    return {
        "schema": "closure-repeat-method/1",
        "inputs": {k: data.digest(data.ROOT / k) for k in INPUTS},
        "minute_ms": TIMES,
        "band_starts_hz": list(repeat.BANDS),
        "threshold_mdb": repeat.MARGIN,
        "previous_use": "All files previously processed for timing. Both N6GN halves used for development.",
        "pilot": {
            "first": a,
            "second": b,
            "choice": selection,
            "score": repeat.evaluate(selection, b),
        },
    }


def check(path, value):
    if path.read_text() != data.canonical(value):
        raise ValueError(f"{path.name} does not reproduce")


def issue():
    public("method")
    check(METHOD, method())
    readings = {k: read(k, 0) for k in TIMES}
    return {
        "schema": "closure-repeat-issue/1",
        "method": data.digest(METHOD),
        "first": readings,
        "choices": {k: repeat.select(*(readings[r] for r in files)) for k, files in CASES.items()},
    }


def scores():
    public("issue")
    check(ISSUE, issue())
    given = json.loads(ISSUE.read_bytes())
    held = {k: read(k, 1, given["first"][k]) for k in TIMES}
    results = {
        k: repeat.evaluate(given["choices"][k], *(held[r] for r in files))
        for k, files in CASES.items()
    }
    return {
        "schema": "closure-repeat-scores/1",
        "issue": data.digest(ISSUE),
        "second": held,
        "results": results,
        "primary_pass": results["network"]["pass"],
    }


def replay(offline):
    for key in (*TIMES, "unlabeled"):
        source.acquire(key, offline=offline)
    return scores()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("method", "issue", "scores", "replay"))
    stage = parser.parse_args().stage
    if stage == "method":
        data.write(METHOD, method())
    elif stage == "issue":
        if SCORES.exists():
            raise ValueError("replay the published decisions")
        data.write(ISSUE, issue())
    elif stage == "scores":
        data.write(SCORES, scores())
    else:
        check(SCORES, replay(True))
        print("PASS both transmitted copies and the four fixed comparisons")
