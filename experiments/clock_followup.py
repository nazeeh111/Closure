"""013a. Format and minute-marker checks after issue and before name reveal."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta

from closure import receiver_clock

from . import clock_holdout as h
from . import data

METHOD = data.EVIDENCE / "clock-compat-method.json"
ISSUE = data.EVIDENCE / "clock-compat-issue.json"
RESULT = data.EVIDENCE / "clock-compat-scores.json"
FILES = (
    "src/closure/receiver_clock.py",
    "experiments/clock_followup.py",
    "experiments/CLOCK-SIDES.md",
)


def note(stage):
    return data.EVIDENCE / f"clock-compat-{stage}-readback.json"


def preflight(stage):
    h.ensure_public("issue")
    r = json.loads(note(stage).read_bytes())
    files = [METHOD] if stage == "method" else [METHOD, ISSUE, note("method")]
    if (
        r["tag"] != ("methods-013a" if stage == "method" else "predictions-013a")
        or r["fetched_sha256"] != {str(f.relative_to(data.ROOT)): data.digest(f) for f in files}
        or r["target_names_opened"]
        or r["input_count"] != len(FILES) + len(h.INPUTS)
    ):
        raise ValueError("readback mismatch")


def method():
    h.ensure_public("issue")
    if data.canonical(h.method(offline=True)) != h.METHOD.read_text():
        raise ValueError("parent method differs")
    return {
        "schema": "closure-clock-compat-method/1",
        "parent_issue": data.digest(h.ISSUE),
        "parent_readback": data.digest(h.readback("issue")),
        "files": {p: data.digest(data.ROOT / p) for p in FILES},
    }


def _estimate(record):
    c = record.get("calendar")
    if c is None:
        return {"status": record["status"], "starts": []}
    return {
        "status": c["status"],
        "starts": _starts(record, c["labels"]),
        "calendar": {"count": c["count"]},
    }


def _starts(record, labels):
    return [
        (datetime.fromisoformat(t) - timedelta(milliseconds=record["frames"][0]["start_ms"]))
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
        for t in labels
    ]


def forecast():
    preflight("method")
    if data.canonical(method()) != METHOD.read_text():
        raise ValueError("published side check differs")
    primary = json.loads(h.ISSUE.read_bytes())["predictions"]
    rows = {}
    for key in h.BLIND:
        raw = h.acquire(key, offline=True).read_bytes()
        if h.sha(raw) != primary[key]["sha256"]:
            raise ValueError("waveform has changed")
        try:
            q = receiver_clock.examine(raw, iq=h.CAT[key]["mode"] == "iq", prefix=True)
        except ValueError as ex:
            q = {"status": "unsupported", "reason": str(ex)}
        if key in ("iq-a", "iq-b") and q.get("calendar") != primary[key]["calendar"]:
            raise ValueError("primary calendar changed")
        rows[key] = q
    return {
        "schema": "closure-clock-compat-issue/1",
        "method_sha256": data.digest(METHOD),
        "status": "after first predictions and an input layout review, before name reveal",
        "readings": rows,
    }


def score(issue, names):
    h.check_names(names)
    scores = {}
    for kind in ("file_layout", "marker"):
        decisions = {}
        for k, row in issue["readings"].items():
            item = _estimate(row)
            q = row.get("marker")
            if kind == "marker" and q is not None and q["status"] != "unsupported":
                item = {
                    "starts": _starts(row, q["labels"]),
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
    preflight("issue")
    q = forecast()
    if data.canonical(q) != ISSUE.read_text():
        raise ValueError("side predictions differ")
    return score(q, json.loads(h.TARGET.read_bytes()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["method", "issue", "score"])
    a = p.parse_args()
    if a.action != "score" and any(f.exists() for f in (h.TARGET, h.RESULT, RESULT)):
        raise ValueError("names or scores already present")
    if a.action == "method":
        if ISSUE.exists():
            raise ValueError("predictions already present")
        data.write(METHOD, method())
    elif a.action == "issue":
        data.write(ISSUE, forecast())
    else:
        data.write(RESULT, replay())
