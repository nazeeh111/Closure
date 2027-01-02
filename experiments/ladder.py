"""Register 024. Odd-rank echo separation, with independent access gates for early and late rows."""

from __future__ import annotations

import argparse
import hashlib
import json

import numpy as np

from closure import return_gap as gap

from . import data, field_archive

CAT = json.loads((data.HERE / "ladder.json").read_bytes())
PILOT = tuple(range(32))
HELD = tuple(range(32, 133))
PLAN = data.EVIDENCE / "ladder-prediction.json"
RECEIPT = data.EVIDENCE / "ladder-readback.json"
ISSUE = data.EVIDENCE / "ladder-issued.json"
SECOND = data.EVIDENCE / "ladder-issued-readback.json"
OUTCOME = data.EVIDENCE / "ladder-outcome.json"
TAG = "predictions-024"
NEXT = "predictions-024a"
INPUTS = (
    "experiments/LADDER.md",
    "experiments/ladder.json",
    "experiments/ladder.py",
    "experiments/data.py",
    "experiments/field_archive.py",
    "src/closure/return_gap.py",
)


def check_public(local=False):
    if local:
        check_public()
        field_archive.check(NEXT, SECOND, [PLAN, RECEIPT, ISSUE], [OUTCOME], INPUTS)
    else:
        field_archive.check(TAG, RECEIPT, [PLAN], [ISSUE, OUTCOME], INPUTS)


def spec(i):
    if i not in PILOT and i not in HELD:
        raise ValueError("file outside the manifest")
    return CAT[f"{i:02}"]


def raw(i, offline):
    if i in HELD:
        check_public()
    return field_archive.source(spec(i), offline)


def points(d, window):
    # NPZ forces decompression of the entire matrix. The only operation on
    # late ranges before issue is the row mask. No other fields are used.
    if d.ndim != 2 or d.shape[1] != 10 or d.dtype.kind != "f":
        raise ValueError("expected a numerical ten-column track array")
    mask = (d[:, 1] >= window[0] / 1000) & (d[:, 1] < window[1] / 1000)
    subset = d[mask, :][:, [0, 1, 2, 4]]
    both = subset[np.isin(subset[:, 2], [-90, 90])]
    if not np.isfinite(both).all():
        raise ValueError("nonfinite selected values")
    for f, z, k, a in both:
        yield round(float(f) * 1000000), round(float(z) * 1000), int(k), round(float(a) * 1000)


def read(i, window, offline):
    if i in HELD and window != gap.LOW:
        check_public(True)
    with np.load(raw(i, offline), allow_pickle=False) as h:
        return gap.sweep(points(h["data"], window), window)


def digest(rows):
    return hashlib.sha256(data.canonical(rows).encode()).hexdigest()


def prepare(selection, offline):
    known = {}
    cases = []
    decisions = {}
    for i in PILOT + HELD:
        if i in HELD and selection == PILOT:
            break
        low = read(i, gap.LOW, offline)
        signature = digest(sorted(low.items()))
        same = known.setdefault(signature, i)
        if i not in selection:
            continue
        wanted = gap.predict(low) if i == same else []
        decisions[i] = wanted
        cases.append(
            {
                "id": i,
                "same_as": same if i != same else None,
                "requests": len(wanted),
                "early_sha256": signature,
                "prediction_sha256": digest(wanted),
            }
        )
    return cases, decisions


def measure(selection, decisions, offline):
    if selection != PILOT:
        check_public(True)
    for i in selection:
        targets = decisions[i]
        if targets:
            late = read(i, gap.HIGH, offline)
            paired = gap.observations(targets, late)
        else:
            paired = []
        yield i, paired


def score_rows(selection, decisions, offline):
    comparisons = []
    for i, pairs in measure(selection, decisions, offline):
        score = gap.evaluate(pairs)
        comparisons.append({"id": i, "matched": len(pairs), "score": score})
    totals = gap.summary([(s["matched"], s["score"]) for s in comparisons])
    totals.update(
        {
            "scheduled": len(selection),
            "requested": sum(map(len, decisions.values())),
            "measured": sum(s["matched"] for s in comparisons),
        }
    )
    return {"totals": totals, "files": comparisons}


def pilot(*, offline):
    cases, decisions = prepare(PILOT, offline)
    result = score_rows(PILOT, decisions, offline)
    return {"early": digest(cases), "summary": result["totals"]}


def plan(*, offline):
    return {
        "schema": "closure-ladder-plan/1",
        "inputs": field_archive.inputs(INPUTS),
        "development": pilot(offline=offline),
        "held": [32, 132],
        "dates": "see provider inventory",
    }


def issue(*, offline):
    check_public()
    cases, decisions = prepare(HELD, offline)
    return {
        "schema": "closure-ladder-issue/1",
        "unit": "signed early interpolated difference, quarter metres",
        "inputs": data.digest(PLAN),
        "requests": sum(map(len, decisions.values())),
        "ordered_list_sha256": digest([[i, decisions[i]] for i in HELD]),
        "files": cases,
    }


def score(*, offline):
    check_public(True)
    q = issue(offline=offline)
    if ISSUE.read_bytes() != data.canonical(q).encode():
        raise ValueError("issued early decisions changed")
    cases, decisions = prepare(HELD, True)
    if cases != q["files"]:
        raise ValueError("source changed")
    return {
        "schema": "closure-ladder-score/1",
        "commitment": data.digest(ISSUE),
        **score_rows(HELD, decisions, True),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["pilot", "plan", "issue", "reveal"])
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    if args.phase == "pilot":
        totals = pilot(offline=args.offline)["summary"]
    elif args.phase == "plan":
        q = plan(offline=args.offline)
        data.write(PLAN, q)
        totals = q["development"]["summary"]
    elif args.phase == "issue":
        q = issue(offline=args.offline)
        data.write(ISSUE, q)
        print(
            q["requests"],
            "requests",
            sum(r["same_as"] is not None for r in q["files"]),
            "duplicates",
        )
        return
    else:
        q = score(offline=args.offline)
        data.write(OUTCOME, q)
        totals = q["totals"]
    print(json.dumps(totals, sort_keys=True))


if __name__ == "__main__":
    main()
