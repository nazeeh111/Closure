"""Restore original RIFF sample boundaries before examining markers."""

from __future__ import annotations

import argparse
import json

from closure import receiver_clock

from . import clock_followup as side
from . import clock_holdout as h
from . import data

FILES = (*h.INPUTS, *side.FILES, "experiments/clock_amend.py", "experiments/CLOCK-AMENDMENT.md")
METHOD = data.EVIDENCE / "clock-amend-method.json"
ISSUE = data.EVIDENCE / "clock-amend-issue.json"
RESULT = data.EVIDENCE / "clock-amend-scores.json"


def note(stage):
    return data.EVIDENCE / f"clock-amend-{stage}-readback.json"


def public(stage):
    r = json.loads(note(stage).read_text())
    required = [METHOD] if stage == "method" else [METHOD, note("method"), ISSUE]
    if (
        r["tag"] != ("methods-013b" if stage == "method" else "predictions-013b")
        or r["target_names_opened"]
        or r["input_count"] != len(FILES)
        or r["fetched_sha256"] != {str(p.relative_to(data.ROOT)): data.digest(p) for p in required}
    ):
        raise ValueError("amended registration not verified")


def method():
    side.preflight("method")
    if data.canonical(side.method()) != side.METHOD.read_text():
        raise ValueError("secondary definition changed")
    if side.ISSUE.exists() or side.RESULT.exists():
        raise ValueError("unexpected intervening prediction or result")
    return {
        "schema": "closure-clock-amend/1",
        "parent": data.digest(side.METHOD),
        "parent_receipt": data.digest(side.note("method")),
        "files": {f: data.digest(data.ROOT / f) for f in FILES},
        "unused_bytes": {"iq-a": 22528, "iq-b": 12288},
    }


def issue():
    public("method")
    reference = method()
    if data.canonical(reference) != METHOD.read_text():
        raise ValueError("inconsistent amendment")
    parent = json.loads(h.ISSUE.read_bytes())["predictions"]
    actual = {}
    for key in h.BLIND:
        raw = h.acquire(key, offline=True).read_bytes()
        if h.sha(raw) != parent[key]["sha256"]:
            raise ValueError("waveform changed")
        stop = len(raw)
        if key in reference["unused_bytes"]:
            stop = int.from_bytes(raw[4:8], "little") + 8
            if len(raw) - stop != reference["unused_bytes"][key]:
                raise ValueError("different declared container end")
        try:
            q = receiver_clock.examine(raw[:stop], iq=h.CAT[key]["mode"] == "iq", prefix=True)
        except ValueError as ex:
            q = {"status": "unsupported", "reason": str(ex)}
        if key in reference["unused_bytes"]:
            for field in ("phase_ms", "frames", "calendar"):
                if q.get(field) != parent[key][field]:
                    raise ValueError("inconsistent I/Q measurement")
        q["unused_bytes"] = len(raw) - stop
        actual[key] = q
    return {
        "schema": "closure-clock-amend-issue/1",
        "method_sha256": data.digest(METHOD),
        "status": "secondary decisions before timestamp reveal",
        "readings": actual,
    }


def score(issue, names):
    h.check_names(names)
    scores = {}
    for kind in ("file_layout", "marker"):
        decisions = {}
        for k, row in issue["readings"].items():
            item = side._estimate(row)
            q = row.get("marker")
            if kind == "marker" and q is not None and q["status"] != "unsupported":
                item = {
                    "starts": side._starts(row, q["labels"]),
                    "status": q["status"],
                    "calendar": {"count": len(q["labels"])},
                }
            decisions[k] = item
        r = h.score({"predictions": decisions}, names)
        del r["passes"]
        r["issue_sha256"] = data.digest(ISSUE)
        scores[kind] = r
    return scores


def replay():
    public("issue")
    q = issue()
    if data.canonical(q) != ISSUE.read_text():
        raise ValueError("amended decisions differ")
    return score(q, json.loads(h.TARGET.read_text()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["method", "issue", "score"])
    args = p.parse_args()
    if args.action != "score" and any(f.exists() for f in [h.TARGET, h.RESULT, RESULT]):
        raise ValueError("reference already opened")
    if args.action == "method":
        if ISSUE.exists():
            raise ValueError("predictions already present")
        data.write(METHOD, method())
    elif args.action == "issue":
        data.write(ISSUE, issue())
    else:
        data.write(RESULT, replay())
