"""Register 025. Cross-channel, cross-frequency predictions into the higher gate."""

from __future__ import annotations

import argparse
from collections import defaultdict

import numpy as np

from closure import intercept as ci
from closure import return_gap as gap

from . import data, field_archive, ladder

TAG = "predictions-025"
NEXT = "predictions-025a"
PLAN = data.EVIDENCE / "intercept-prediction.json"
RECEIPT = data.EVIDENCE / "intercept-readback.json"
ISSUE = data.EVIDENCE / "intercept-issued.json"
SECOND = data.EVIDENCE / "intercept-issued-readback.json"
OUTCOME = data.EVIDENCE / "intercept-outcome.json"
INPUTS = (
    "experiments/INTERCEPT.md",
    "experiments/intercept.py",
    "src/closure/intercept.py",
    *ladder.INPUTS,
)
HELD = ladder.HELD
PILOT = ladder.PILOT


def check_public(local=False):
    field_archive.check(TAG, RECEIPT, [PLAN], [ISSUE, OUTCOME], INPUTS)
    if local:
        field_archive.check(NEXT, SECOND, [PLAN, RECEIPT, ISSUE], [OUTCOME], INPUTS)


def locations(matrix, window):
    if window not in (gap.LOW, gap.HIGH, ci.UPPER):
        raise ValueError("unknown return gate")
    points = defaultdict(list)
    for f, z, p, amp in ladder.points(matrix, window):
        points[f, p].append((z, amp))
    return {key: x for key, v in points.items() if (x := gap.peak(v)) is not None}


def read(i, windows, offline):
    if i in HELD:
        check_public(ci.UPPER in windows)
    with np.load(ladder.raw(i, offline), allow_pickle=False) as archive:
        a = archive["data"]
        return [locations(a, w) for w in windows]


def prepare(selection, offline):
    known = {}
    results = []
    ordered = {}
    for i in PILOT + HELD:
        if i in HELD and selection == PILOT:
            break
        a, b = read(i, (gap.LOW, gap.HIGH), offline)
        paired = [(f, (a[f, 90], a[f, -90])) for f, p in sorted(a) if p == 90 and (f, -90) in a]
        first = known.setdefault(ladder.digest(paired), i)
        if i not in selection:
            continue
        observed = ci.predict(a, b) if first == i else []
        ordered[i] = observed
        checked = sum("middle" in item[3] for item in observed)
        results.append(
            {
                "id": i,
                "same_as": first if first != i else None,
                "requested": len(observed),
                "checked": checked,
                "sha256": ladder.digest(observed),
            }
        )
    return results, ordered


def commitment(cases, forecasts):
    return {
        "schema": "closure-intercept-issue/1",
        "files": cases,
        "unit": "Hz, channel, donor intercept in quarter metres and predictions in eighth metres",
        "requests": sum(s["requested"] for s in cases),
        "verified_middle": sum(s["checked"] for s in cases),
        "ordered_list_sha256": ladder.digest(sorted(forecasts.items())),
        "plan": data.digest(PLAN),
    }


def score(selection, forecasts, offline):
    summary = []
    for i in selection:
        measured = read(i, (ci.UPPER,), offline)[0] if forecasts[i] else {}
        summary.append({"id": i, **ci.score(forecasts[i], measured)})
    return {
        "totals": {s: ci.aggregate(summary, s) for s in ci.SERIES},
        "files": summary,
    }


def plan(*, offline):
    items, q = prepare(PILOT, offline)
    dev = score(PILOT, q, offline)
    return {
        "schema": "closure-intercept-plan/1",
        "inputs": field_archive.inputs(INPUTS),
        "held": [32, 132],
        "development_sha256": ladder.digest(items),
        "development": dev["totals"],
    }


def issue(*, offline):
    check_public()
    rows, d = prepare(HELD, offline)
    return commitment(rows, d)


def checked(*, offline):
    check_public(True)
    rows, d = prepare(HELD, offline)
    if data.canonical(commitment(rows, d)).encode() != ISSUE.read_bytes():
        raise ValueError("issued predictions changed")
    return d


def reveal(*, offline):
    d = checked(offline=offline)
    return {
        "schema": "closure-intercept-score/1",
        "commitment": data.digest(ISSUE),
        **score(HELD, d, True),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["pilot", "plan", "issue", "reveal"])
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    fn, path = {
        "pilot": (plan, None),
        "plan": (plan, PLAN),
        "issue": (issue, ISSUE),
        "reveal": (reveal, OUTCOME),
    }[args.phase]
    report = fn(offline=args.offline)
    if path:
        data.write(path, report)
    if args.phase == "issue":
        print(report["requests"], report["verified_middle"], report["ordered_list_sha256"])
    else:
        for k, v in (report.get("development") or report["totals"]).items():
            print(
                k, v["requested"], v["measured"], v["files"], v["scored"], v["status"], flush=True
            )
            for key, val in v["models"].items():
                print(key, val["wins"], val["ties"], val["error32"] / 32000, val["within5"])
