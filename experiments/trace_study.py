"""Register 017. Remote peak timing and a separate sign-only transfer experiment."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from datetime import date
from pathlib import Path

from closure import ionogram, trace_forecast

from . import data

DAY = date(2025, 9, 2)
DAYS = 4
PILOT = "AL945"
HELD = "MHJ45"
MANIFEST = data.HERE / "trace.json"
FILES = json.loads(MANIFEST.read_bytes())
PLAN = data.EVIDENCE / "trace-prediction.json"
SECOND = data.EVIDENCE / "trace-local.json"
OUTCOME = data.EVIDENCE / "trace-outcome.json"
INPUTS = (
    "experiments/TRACES.md",
    "experiments/trace_study.py",
    "experiments/trace.json",
    "src/closure/ionogram.py",
    "src/closure/trace_sign.py",
    "src/closure/trace_forecast.py",
)


def readback(local):
    return data.EVIDENCE / ("trace-local-readback.json" if local else "trace-readback.json")


def path(site):
    return data.RAW / Path(FILES[site]["path"]).name


def acquire(site, offline):
    if site == HELD:
        check_public(False)
    spec = FILES[site]
    out = path(site)
    if not out.exists() and not offline:
        if (
            not re.fullmatch("[a-f0-9]{40}", spec["blob"])
            or spec["repo"] != "shibaji7/LWS_AGW_TID_Analysis"
        ):
            raise ValueError("unknown source")
        raw = subprocess.check_output(
            [
                "gh",
                "api",
                "-H",
                "Accept: application/vnd.github.raw+json",
                f"repos/{spec['repo']}/git/blobs/{spec['blob']}",
            ]
        )
        if (
            len(raw) != spec["bytes"]
            or hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != spec["blob"]
        ):
            raise ValueError("station identity mismatch")
        out.parent.mkdir(exist_ok=True, parents=True)
        with out.open("xb") as f:
            f.write(raw)
    data.check(out, spec)
    return out


def records(site, mode, *, offline):
    if site == HELD and mode == "ranges":
        check_public(True)
    return ionogram.local(acquire(site, offline), mode, site)[1]


def _snapshots():
    return {k: data.digest(data.ROOT / k) for k in INPUTS}


def check_public(local):
    plan = json.loads(PLAN.read_bytes())
    if plan["inputs"] != _snapshots():
        raise ValueError("registered method changed")
    paths = [PLAN]
    if local:
        paths.extend((readback(False), SECOND))
    note = json.loads(readback(local).read_bytes())
    if (
        note["tag"] != ("predictions-017a" if local else "predictions-017")
        or note["files"] != {str(p.relative_to(data.ROOT)): data.digest(p) for p in paths}
        or note["inputs"] != len(INPUTS)
        or note["absent"] != ([OUTCOME.name] if local else [SECOND.name, OUTCOME.name])
        or not all(re.fullmatch(r"[a-f0-9]{40}", note[k]) for k in ("tree", "commit", "tag_object"))
    ):
        raise ValueError("public receipt required")


def _summary(q):
    return {k: v for k, v in q.items() if k != "rows"}


def issue(*, offline=True):
    """Only Alpena is read. The other file is not a training or calibration input."""
    ranges = records(PILOT, "ranges", offline=offline)
    signs = records(PILOT, "signs", offline=offline)
    local = trace_forecast.issue(signs, DAY, DAYS)
    return {
        "schema": "closure-trace-remote/1",
        "inputs": _snapshots(),
        "source": PILOT,
        "target": HELD,
        "pilot_sha256": data.digest(path(PILOT)),
        "scheduled_days": DAYS,
        "start": DAY.isoformat(),
        "pilot_records": len(signs),
        "pilot_local": _summary(trace_forecast.score_local(local, ranges, DAY, DAYS)),
        "arrivals": trace_forecast.arrivals(ranges, DAY, DAYS),
    }


def issue_local(*, offline=True):
    check_public(False)
    signs = records(HELD, "signs", offline=offline)
    return {
        "schema": "closure-trace-local/1",
        "registration": data.digest(PLAN),
        "target_sha256": data.digest(path(HELD)),
        "records": len(signs),
        "decisions": trace_forecast.issue(signs, DAY, DAYS),
    }


def score(*, offline=True):
    check_public(False)
    check_public(True)
    remote = issue(offline=offline)
    local = issue_local(offline=offline)
    if data.canonical(remote) != PLAN.read_text() or data.canonical(local) != SECOND.read_text():
        raise ValueError("issued values changed")
    target = records(HELD, "ranges", offline=offline)
    return {
        "schema": "closure-trace-score/1",
        "remote_issue": data.digest(PLAN),
        "local_issue": data.digest(SECOND),
        "remote": trace_forecast.score_arrivals(remote["arrivals"], target, DAY, DAYS),
        "local": trace_forecast.score_local(local["decisions"], target, DAY, DAYS),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("issue", "local", "score", "replay"))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if args.stage == "issue":
        if any(p.exists() for p in (path(HELD), SECOND, OUTCOME)):
            raise ValueError("station present. Use replay to reproduce the prior commitment")
        data.write(PLAN, issue(offline=args.offline))
    elif args.stage == "local":
        if OUTCOME.exists():
            raise ValueError("results present. Use replay")
        data.write(SECOND, issue_local(offline=args.offline))
    elif args.stage == "score":
        data.write(OUTCOME, score(offline=args.offline))
    else:
        if data.canonical(score(offline=args.offline)) != OUTCOME.read_text():
            raise ValueError("trace results changed")
        print("PASS both issued decisions and all scores")
