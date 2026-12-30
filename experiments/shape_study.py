"""Register 014a. Carrier correction and phase-sensitive replication."""

from __future__ import annotations

import argparse
import json
import re

from closure import repeat, shape

from . import data
from . import repeat_study as old

INPUTS = (
    *old.INPUTS,
    "experiments/SHAPE.md",
    "experiments/shape_study.py",
    "src/closure/shape.py",
    "evidence/repeat-issue.json",
    "evidence/repeat-issue-readback.json",
)
METHOD = data.EVIDENCE / "shape-method.json"
ISSUE = data.EVIDENCE / "shape-issue.json"
SCORES = data.EVIDENCE / "shape-scores.json"
check = old.check


def receipt(stage):
    return data.EVIDENCE / f"shape-{stage}-readback.json"


def public(stage):
    if stage not in ("method", "issue"):
        raise ValueError("unknown receipt stage")
    issue_stage = stage == "issue"
    files = [METHOD] + ([receipt("method"), ISSUE] if issue_stage else [])
    obj = json.loads(receipt(stage).read_bytes())
    required = {
        "tag": "predictions-014a" if issue_stage else "methods-014a",
        "files": {str(p.relative_to(data.ROOT)): data.digest(p) for p in files},
        "inputs": len(INPUTS),
        "absent": [old.SCORES.name, SCORES.name] + ([] if issue_stage else [ISSUE.name]),
    }
    if not all(obj.get(k) == v for k, v in required.items()) or not all(
        re.fullmatch(r"[a-f0-9]{40}", obj[k]) for k in ("tag_object", "tree", "commit")
    ):
        raise ValueError("unexpected public receipt")
    return obj


def method():
    old.public("issue")
    return {
        "schema": "closure-shape-method/1",
        "files": {p: data.digest(data.ROOT / p) for p in INPUTS},
        "previous_use": "All selection intervals examined. Both halves of the N6GN pilot available. Earlier time-code processing and names known.",
        "minute_ms": old.TIMES,
        "nominal_centers_hz": list(shape.CENTERS),
        "retained_indices": list(shape.ACTIVE),
        "delay_steps": shape.GRID,
        "score_thresholds_millionths": {"own": 600000, "lead": 100000, "between": 800000},
        "phase_strictly_over_mdeg": 80000,
    }


def measure(prior=None):
    original = json.loads(old.ISSUE.read_bytes())["first"]
    out = {}
    ref = old.source.acquire("unlabeled", offline=True).read_bytes()
    for key, t in old.TIMES.items():
        rx = repeat.Receiver(old.source.acquire(key, offline=True).read_bytes())
        z = repeat.reference(ref, rx.rate)
        out[key] = shape.measure(rx, z, t, prior[key] if prior else None)
        expected = original[key]["intervals"][::5]
        target = [[a + rx.rate, b + rx.rate] for a, b in expected] if prior else expected
        if rx.intervals != target:
            raise ValueError("unexpected receiver sample access")
        if prior and any(a < d and c < b for a, b in target for c, d in expected):
            raise ValueError("selection and scoring overlap")
    return out


def issue():
    public("method")
    check(METHOD, method())
    train = measure()
    return {
        "schema": "closure-shape-issue/1",
        "method": data.digest(METHOD),
        "first": train,
        "choice": shape.forecast(train["iq-b"], train["iq-open"]),
    }


def scores():
    public("issue")
    check(ISSUE, issue())
    packet = json.loads(ISSUE.read_bytes())
    train = packet["first"]
    held = measure(train)
    return {
        "schema": "closure-shape-scores/1",
        "issue": data.digest(ISSUE),
        "second": held,
        "outcome": shape.evaluate(
            packet["choice"],
            shape.network(train["iq-b"], train["iq-open"]),
            shape.network(held["iq-b"], held["iq-open"]),
        ),
    }


def replay(offline):
    for key in (*old.TIMES, "unlabeled"):
        old.source.acquire(key, offline=offline)
    check(old.SCORES, old.scores())
    return scores()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("method", "issue", "scores", "replay"))
    stage = parser.parse_args().stage
    if stage == "method":
        data.write(METHOD, method())
    elif stage == "issue":
        if SCORES.exists() or old.SCORES.exists():
            raise ValueError("replay the public records instead")
        data.write(ISSUE, issue())
    elif stage == "scores":
        public("issue")
        data.write(old.SCORES, old.scores())
        data.write(SCORES, scores())
    else:
        check(SCORES, replay(True))
        print("PASS original comparison and phase follow-up")
