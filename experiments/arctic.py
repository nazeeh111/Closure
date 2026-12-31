"""Register 018. Sign transfer and the direction of time at a high-latitude station."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date

from closure import sao4, trace_forecast, trace_time

from . import arctic_inputs as inputs
from . import data

DAY = date(2020, 4, 4)
DAYS = 5
TARGET = "TR169"
PLAN = data.EVIDENCE / "arctic-prediction.json"
SECOND = data.EVIDENCE / "arctic-local.json"
OUTCOME = data.EVIDENCE / "arctic-outcome.json"
INPUTS = (
    "experiments/ARCTIC.md",
    "experiments/arctic.json",
    "experiments/arctic.py",
    "experiments/arctic_inputs.py",
    "src/closure/sao4.py",
    "src/closure/ionogram.py",
    "src/closure/trace_forecast.py",
    "src/closure/trace_sign.py",
    "src/closure/trace_time.py",
)


def readback(local):
    return data.EVIDENCE / ("arctic-local-readback.json" if local else "arctic-readback.json")


def issue():
    return {
        "schema": "closure-arctic-plan/1",
        "inputs": {k: data.digest(data.ROOT / k) for k in INPUTS},
        "site": TARGET,
        "start": DAY.isoformat(),
        "days": DAYS,
        "files": len(inputs.paths()),
        "bytes": sum(v["bytes"] for v in inputs.NAMES.values()),
        "local": {"accuracy_pct": 60, "margin_pp": 5, "pairs": 100, "days": 2, "per_day": 24},
        "orientation": {"margin_pp": 5, "pairs": 80, "days": 2, "per_day": 20},
    }


def check_public(local):
    if data.canonical(issue()) != PLAN.read_text():
        raise ValueError("registered method changed")
    paths = [PLAN, readback(False), SECOND] if local else [PLAN]
    note = json.loads(readback(local).read_bytes())
    if (
        note["tag"] != ("predictions-018a" if local else "predictions-018")
        or note["files"] != {str(p.relative_to(data.ROOT)): data.digest(p) for p in paths}
        or note["inputs"] != len(INPUTS)
        or note["absent"] != ([OUTCOME.name] if local else [SECOND.name, OUTCOME.name])
        or not all(re.fullmatch(r"[a-f0-9]{40}", note[k]) for k in ("tree", "commit", "tag_object"))
    ):
        raise ValueError("public receipt required")


def issue_local(*, offline=True):
    check_public(False)
    paths = inputs.acquire(offline=offline)
    _, signs = sao4.batch(paths, "signs", TARGET)
    return {
        "schema": "closure-arctic-local/1",
        "registration": data.digest(PLAN),
        "target_sha256": inputs.fingerprint(paths),
        "records": len(signs),
        "decisions": trace_forecast.issue(signs, DAY, DAYS),
    }


def score(*, offline=True):
    check_public(True)
    local = issue_local(offline=offline)
    if data.canonical(local) != SECOND.read_text():
        raise ValueError("local forecasts changed")
    paths = inputs.paths()
    _, ranges = sao4.batch(paths, "ranges", TARGET)
    if inputs.fingerprint(paths) != local["target_sha256"]:
        raise ValueError("station inputs changed")
    return {
        "schema": "closure-arctic-score/1",
        "local_issue": data.digest(SECOND),
        "local": trace_forecast.score_local(local["decisions"], ranges, DAY, DAYS),
        "orientation": trace_time.contrast(local["decisions"], ranges, DAY, DAYS),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("issue", "local", "score", "replay"))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    if args.stage == "issue":
        if any(p.exists() for p in [*inputs.paths(), SECOND, OUTCOME]):
            raise ValueError("data already present. Use replay")
        data.write(PLAN, issue())
    elif args.stage == "local":
        if OUTCOME.exists():
            raise ValueError("results present. Use replay")
        data.write(SECOND, issue_local(offline=args.offline))
    elif args.stage == "score":
        data.write(OUTCOME, score(offline=args.offline))
    else:
        if data.canonical(score(offline=args.offline)) != OUTCOME.read_text():
            raise ValueError("arctic results changed")
        print("PASS all Tromsø forecasts and scores")
