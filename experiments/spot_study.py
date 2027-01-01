"""Register 019. Path panels and matched SuperDARN roughness predictions."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
from datetime import datetime
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path
from statistics import median

from closure import spot_path as model

from . import data

META = json.loads((data.HERE / "spots.json").read_bytes())
CAT = json.loads((data.HERE / "external.json").read_bytes())
FILES = META["files"]
PILOT = "2016-01-11"
HELD = ("2021-01-11", "2021-11-03", "2021-12-09")
PLAN = data.EVIDENCE / "spot-prediction.json"
SECOND = data.EVIDENCE / "spot-local.json"
OUTCOME = data.EVIDENCE / "spot-outcome.json"
INPUTS = (
    "experiments/SPOTS.md",
    "experiments/spots.json",
    "experiments/spot_study.py",
    "experiments/external.json",
    "src/closure/spot_path.py",
)


def readback(local):
    return data.EVIDENCE / ("spot-local-readback.json" if local else "spot-readback.json")


def path(day):
    return data.RAW / Path(FILES[day]["path"]).name


def check_public(local):
    if json.loads(PLAN.read_bytes())["inputs"] != {k: data.digest(data.ROOT / k) for k in INPUTS}:
        raise ValueError("spot protocol changed")
    paths = [PLAN, readback(False), SECOND] if local else [PLAN]
    note = json.loads(readback(local).read_bytes())
    if (
        note["tag"] != ("predictions-019a" if local else "predictions-019")
        or note["files"] != {str(p.relative_to(data.ROOT)): data.digest(p) for p in paths}
        or note["inputs"] != len(INPUTS)
        or note["absent"] != ([OUTCOME.name] if local else [SECOND.name, OUTCOME.name])
        or not all(re.fullmatch(r"[a-f0-9]{40}", note[k]) for k in ("tree", "commit", "tag_object"))
    ):
        raise ValueError("public receipt required")


def acquire(day, offline):
    if day != PILOT:
        check_public(False)
    out = path(day)
    spec = FILES[day]
    if not out.exists() and not offline:
        if META["repo"] != "HamSCI/spot_curve_analysis" or not re.fullmatch(
            r"[0-9a-f]{40}", spec["blob"]
        ):
            raise ValueError("unexpected source")
        raw = subprocess.check_output(
            [
                "gh",
                "api",
                "-H",
                "Accept: application/vnd.github.raw+json",
                f"repos/{META['repo']}/git/blobs/{spec['blob']}",
            ]
        )
        if (
            len(raw) != spec["bytes"]
            or hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != spec["blob"]
        ):
            raise ValueError("unexpected matrix")
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("xb") as f:
            f.write(raw)
    data.check(out, spec)
    return out


def records(day, side, offline):
    if day != PILOT and side == "B":
        check_public(True)
    source = acquire(day, offline)
    return model.reduce_day(source.read_bytes(), day, side)


def radars(offline):
    if not offline:
        from . import external

        external.download("radar", True)
    cells = {}
    files = {}
    for name, v in sorted(CAT.items()):
        if v["phase"] != "radar":
            continue
        source = data.RAW / name
        data.check(source, v)
        files[name] = data.digest(source)
        site = name[-7:-4]
        with source.open() as h:
            for r in csv.DictReader(line for line in h if not line.startswith("#")):
                t = datetime.fromisoformat(r["datetime_ut"])
                day = t.date().isoformat()
                if day not in HELD or t.hour not in (14, 16, 18, 20) or t.minute or t.second:
                    continue
                if (
                    r["good_period"] != "True"
                    or F(r["reject_code"]) != 0
                    or not r["meanSubIntSpect_by_rtiCnt"]
                ):
                    continue
                bucket = cells.setdefault((day, t.hour), {})
                if site in bucket:
                    raise ValueError("duplicated radar observation")
                bucket[site] = F(r["meanSubIntSpect_by_rtiCnt"])
    if len(files) != 20:
        raise ValueError("unexpected radar file count")
    comparisons = []
    for hour in (14, 16, 18, 20):
        for first, second in combinations(HELD, 2):
            a, b = cells.get((first, hour), {}), cells.get((second, hour), {})
            sites = sorted(a.keys() & b.keys())
            diff = [a[k] - b[k] for k in sites]
            m = median(diff) if len(sites) >= 2 else None
            comparisons.append(
                {
                    "hour": hour,
                    "first": first,
                    "second": second,
                    "radars": sites,
                    "median": None if m is None else [m.numerator, m.denominator],
                    "direction": None if m is None else model.direction(m),
                }
            )
    return files, comparisons


def bands(day, side, offline):
    if day != PILOT and side == "B":
        check_public(True)
    return [model.envelope(h) for h in model.panel(acquire(day, offline).read_bytes(), side)]


def assess(source, held):
    examples = {day: model.paired_marks(source[day], v) for day, v in held.items()}
    valid = [r for r in examples.values() if r is not None]
    successes = sum(r["matched"] for r in valid)
    return {
        "days": examples,
        "paired": len(valid),
        "matched": successes,
        "supported": len(valid) >= 2,
        "pass": successes >= 2,
    }


def issue(*, offline=True):
    a, b = [records(PILOT, key, offline) for key in ("A", "B")]
    demo = model.schedule(a)
    runs = {}
    for k, advance in [("same", False), ("next", True)]:
        rows = {PILOT: model.matched(demo, b, advance)}
        r = model.scores(rows, next_change=advance)
        runs[k] = {k: r[k] for k in ("paired", "issued", "twice_hits", "ties", "controls_twice")}
    files, choices = radars(offline)
    return {
        "schema": "closure-spot-plan/1",
        "inputs": {k: data.digest(data.ROOT / k) for k in INPUTS},
        "reserved": list(HELD),
        "pilot": {
            "day": PILOT,
            "digest": data.digest(path(PILOT)),
            "source": a,
            "target": b,
            "scores": runs,
            "turns": model.paired_marks(
                model.markers(bands(PILOT, "A", offline)), bands(PILOT, "B", offline)
            ),
        },
        "radar": files,
        "choices": choices,
    }


def issue_local(*, offline=True):
    check_public(False)
    source = {k: records(k, "A", offline) for k in HELD}
    return {
        "schema": "closure-spot-issue/1",
        "registration": data.digest(PLAN),
        "digests": {k: data.digest(path(k)) for k in HELD},
        "source": source,
        "turns": {k: model.markers(bands(k, "A", True)) for k in HELD},
        "issued": {k: model.schedule(v) for k, v in source.items()},
    }


def compare_radar(choices, targets):
    blocks = {
        k: {str(h): model.roughness(r, h) for h in (14, 16, 18, 20)} for k, r in targets.items()
    }
    output = []
    for q in choices:
        a, b = [blocks[q[s]][str(q["hour"])] for s in ("first", "second")]
        y = None if a is None or b is None else model.direction(a - b)
        used = bool(q["direction"] and y is not None)
        output.append(
            {
                **q,
                "actual": y,
                "paired": used,
                "twice_hits": 1 + y * q["direction"] if used else None,
            }
        )
    scored = [r for r in output if r["paired"]]
    points = sum(r["twice_hits"] for r in scored)
    enough = len(scored) >= 4 and len({r["hour"] for r in scored}) >= 2
    return {
        "rows": output,
        "roughness": blocks,
        "twice_hits": points,
        "paired": len(scored),
        "supported": enough,
        "pass": enough and 3 * points >= 4 * len(scored),
    }


def score(*, offline=True):
    check_public(True)
    plan = issue(offline=offline)
    earlier = issue_local(offline=offline)
    if data.canonical(plan) != PLAN.read_text() or data.canonical(earlier) != SECOND.read_text():
        raise ValueError("spot predictions changed")
    target = {k: records(k, "B", True) for k in HELD}
    report = {
        "schema": "closure-spot-score/1",
        "local_issue": data.digest(SECOND),
        "target": target,
        "turns": assess(earlier["turns"], {k: bands(k, "B", True) for k in HELD}),
        "radar": compare_radar(plan["choices"], target),
    }
    for k, advance in [("same", False), ("next", True)]:
        panels = {d: model.matched(earlier["issued"][d], target[d], advance) for d in HELD}
        report[k] = {"rows": panels, **model.scores(panels, next_change=advance)}
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("issue", "local", "score", "replay"))
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()
    if a.stage == "issue":
        if any(z.exists() for z in [*(path(d) for d in HELD), SECOND, OUTCOME]):
            raise ValueError("data already present. Use replay")
        data.write(PLAN, issue(offline=a.offline))
    elif a.stage == "local":
        if OUTCOME.exists():
            raise ValueError("results available. Use replay")
        data.write(SECOND, issue_local(offline=a.offline))
    elif a.stage == "score":
        data.write(OUTCOME, score(offline=a.offline))
    else:
        if OUTCOME.read_text() != data.canonical(score(offline=a.offline)):
            raise ValueError("replay differs")
        print("PASS forecasts and targets in all three spot matrices")
