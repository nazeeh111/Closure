"""013c. Two translated carriers left unlabelled by the direct reader."""

from __future__ import annotations

import argparse
import json
from datetime import datetime

from closure import low_if, receiver_clock

from . import clock_amend as prior
from . import clock_followup as side
from . import clock_holdout as h
from . import data

FILES = (
    *prior.FILES,
    "experiments/CLOCK-IF.md",
    "experiments/clock_if.py",
    "src/closure/low_if.py",
)
METHOD = data.EVIDENCE / "clock-if-method.json"
ISSUE = data.EVIDENCE / "clock-if-issue.json"
RESULT = data.EVIDENCE / "clock-if-scores.json"
FILES_TO_TEST = ("tone-b", "tone-c")


def note(stage):
    return data.EVIDENCE / f"clock-if-{stage}-readback.json"


def public(stage):
    r = json.loads(note(stage).read_text())
    required = [METHOD] if stage == "method" else [METHOD, note("method"), ISSUE]
    if (
        r["tag"] != ("methods-013c" if stage == "method" else "predictions-013c")
        or r["target_names_opened"]
        or r["input_count"] != len(FILES)
        or r["fetched_sha256"] != {str(p.relative_to(data.ROOT)): data.digest(p) for p in required}
    ):
        raise ValueError("low-IF registration not verified")


def method():
    prior.public("issue")
    if data.canonical(prior.method()) != prior.METHOD.read_text():
        raise ValueError("earlier method has changed")
    return {
        "schema": "closure-if-method/1",
        "parent": data.digest(prior.ISSUE),
        "parent_receipt": data.digest(prior.note("issue")),
        "files": {f: data.digest(data.ROOT / f) for f in FILES},
    }


def issue():
    public("method")
    if data.canonical(method()) != METHOD.read_text():
        raise ValueError("inconsistent IF method")
    actual = {}
    for k in FILES_TO_TEST:
        raw = h.acquire(k, offline=True).read_bytes()
        x, fs, m = receiver_clock.read(raw, prefix=True)
        q = low_if.examine(x, fs)
        actual[k] = {"layout": m, "sha256": h.sha(raw), **q}
    return {
        "schema": "closure-if-issue/1",
        "method_sha256": data.digest(METHOD),
        "status": "targeted translated carrier follow-up before opening the recording names",
        "files": actual,
    }


def score(issued, names):
    h.check_names(names)
    result = {}
    for k, report in issued["files"].items():
        truth = h.reference_time(k, names[k])
        rows = {}
        for mode, row in report["readings"].items():
            q = side._estimate(row)
            err = [
                round((datetime.fromisoformat(v) - truth).total_seconds() * 1000)
                for v in q["starts"]
            ]
            rows[mode] = {
                "status": q["status"],
                "labels": q.get("calendar", {}).get("count"),
                "signed_error_ms": err[0] if q["status"] == "unique" else None,
                "any_match": any(abs(v) <= 2000 for v in err),
                "hit": q["status"] == "unique" and abs(err[0]) <= 2000,
            }
        result[k] = rows
    return {
        "files": result,
        "issue_sha256": data.digest(ISSUE),
        "names_sha256": data.digest(h.TARGET),
    }


def replay():
    public("issue")
    q = issue()
    if data.canonical(q) != ISSUE.read_text():
        raise ValueError("translated carrier decisions differ")
    return score(q, json.loads(h.TARGET.read_bytes()))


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
