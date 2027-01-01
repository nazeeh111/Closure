"""Register 020. Matched weekday SuperDARN predictions of amateur fit amplitude."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from fractions import Fraction as F
from statistics import median

from . import data, field_archive

TAG = "predictions-020"
PLAN = data.EVIDENCE / "season-prediction.json"
RECEIPT = data.EVIDENCE / "season-readback.json"
OUTCOME = data.EVIDENCE / "season-outcome.json"
INPUTS = (
    "experiments/SEASON.md",
    "experiments/season.json",
    "experiments/season.py",
    "experiments/data.py",
    "experiments/field_archive.py",
    "experiments/radar_windows.json",
    "experiments/external.json",
)
SITES = ("bks", "fhe", "fhw", "wal")
YEARS = range(2018, 2022)
SEEN = {"2021-01-11", "2021-11-03", "2021-12-09"}
FIELDS = ("meanSubIntSpect_by_rtiCnt", "orig_rti_fraction")


def check_public():
    field_archive.check(TAG, RECEIPT, [PLAN], [OUTCOME], INPUTS)


def calendar():
    for year in YEARS:
        start = date(year, 11, 1)
        end = date(year + 1, 5, 1)
        for k in range((end - start).days - 14):
            if k // 14 % 2:
                continue
            a = (start + timedelta(days=k)).isoformat()
            b = (start + timedelta(days=k + 14)).isoformat()
            if {a, b}.isdisjoint(SEEN):
                yield year, a, b


def radars(offline):
    cat = {}
    for name in ("radar_windows", "external"):
        cat.update(json.loads((data.HERE / f"{name}.json").read_bytes()))
    keys = {
        f"sdMSTIDindex_{year}1101_{year + 1}0501_{site}.csv": site
        for year in YEARS
        for site in SITES
    }
    logs = defaultdict(dict)
    files = {}
    for name, site in sorted(keys.items()):
        path = field_archive.source(cat[name], offline)
        files[name] = data.digest(path)
        with path.open() as h:
            for row in csv.DictReader(line for line in h if not line.startswith("#")):
                t = datetime.fromisoformat(row["datetime_ut"])
                if t.hour not in (14, 16, 18, 20) or t.minute or t.second or t.microsecond:
                    continue
                if (
                    row["good_period"] != "True"
                    or F(row["reject_code"])
                    or not all(row[x] for x in FIELDS)
                ):
                    continue
                slot = f"{site}-{t.hour}"
                day = logs[t.date().isoformat()]
                if slot in day:
                    raise ValueError("repeated site-hour")
                day[slot] = tuple(F(row[x]) for x in FIELDS)
    return logs, files


def sign(value):
    return int(value > 0) - int(value < 0)


def matched(x, y):
    slots = sorted(set(x) & set(y))
    if len(slots) < 3 or len({s[:3] for s in slots}) < 2:
        return None
    signals = [median(y[k][j] - x[k][j] for k in slots) for j in range(2)]
    return {
        "cells": slots,
        "radar": sign(signals[0]),
        "coverage": sign(signals[1]),
        "difference": [str(s) for s in signals],
    }


def forecast(*, offline):
    logs, files = radars(offline)
    predictions = []
    for year, a, b in calendar():
        values = matched(logs[a], logs[b])
        if values is not None:
            predictions.append({"winter": year, "first": a, "second": b, **values})
    return {
        "schema": "closure-season-forecast/1",
        "inputs": field_archive.inputs(INPUTS),
        "radars": files,
        "calendar_pairs": len(list(calendar())),
        "pairs": predictions,
    }


def measurements(days, offline):
    check_public()
    path = field_archive.source(json.loads((data.HERE / "season.json").read_bytes()), offline)
    out = {}
    with path.open() as h:
        for row in csv.DictReader(h):
            d = row[""]
            if d not in days or row["selected"] != "True":
                continue
            if d in out:
                raise ValueError("multiple selected rows on test day")
            value = F(row["amplitude_km"])
            out[d] = abs(value)
    return out, data.digest(path)


def tally(rows):
    def twice(x, y):
        return 1 + x * y

    totals = {"radar": 0, "coverage": 0, "reverse_coverage": 0, "earlier": 0, "later": 0}
    signs = Counter()
    for r in rows:
        z = r["observed"]
        x, y = r["radar"], r["coverage"]
        for k, p in zip(totals, (x, y, -y, -1, 1), strict=True):
            totals[k] += twice(p, z)
        signs[x, y, z] += 1
    n = len(rows)
    wins = {
        "55_percent": 100 * totals["radar"] >= 110 * n,
        "three_points": 100 * (totals["radar"] - max(totals["earlier"], totals["later"])) >= 6 * n,
        "coverage": totals["radar"] > max(totals["coverage"], totals["reverse_coverage"]),
    }
    return {
        "n": n,
        "points": {k: v / 2 for k, v in totals.items()},
        "criteria": wins,
        "joint": [[x, y, z, v] for (x, y, z), v in sorted(signs.items())],
    }


def score(*, offline):
    check_public()
    plan = forecast(offline=offline)
    if data.canonical(plan).encode() != PLAN.read_bytes():
        raise ValueError("wrong season prediction")
    days = {r[k] for r in plan["pairs"] for k in ("first", "second")}
    target, digest = measurements(days, offline)
    kept = []
    missing = []
    for j, r in enumerate(plan["pairs"]):
        if r["first"] not in target or r["second"] not in target:
            missing.append(j)
            continue
        z = sign(target[r["second"]] - target[r["first"]])
        kept.append(
            {
                "index": j,
                "winter": r["winter"],
                "observed": z,
                "radar": r["radar"],
                "coverage": r["coverage"],
            }
        )
    winters = {str(y): tally([r for r in kept if r["winter"] == y]) for y in YEARS}
    total = tally(kept)
    enough = total["n"] >= 140 and sum(q["n"] >= 25 for q in winters.values()) >= 3
    decision = (
        "insufficient" if not enough else ("pass" if all(total["criteria"].values()) else "fail")
    )
    return {
        "schema": "closure-season-score/1",
        "forecast": data.digest(PLAN),
        "archive": digest,
        "missing_days": sorted(days - set(target)),
        "missing_indices": missing,
        "measured": kept,
        "all": total,
        "winter": winters,
        "decision": decision,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["predict", "reveal"])
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()
    if a.phase == "predict":
        f = forecast(offline=a.offline)
        data.write(PLAN, f)
        print("issued", len(f["pairs"]), "from", f["calendar_pairs"])
        print(Counter(row["winter"] for row in f["pairs"]))
    else:
        r = score(offline=a.offline)
        data.write(OUTCOME, r)
        print(r["decision"], r["all"])
        print({k: (v["n"], v["points"]) for k, v in r["winter"].items()})


if __name__ == "__main__":
    main()
