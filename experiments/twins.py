"""Prospectively specified historical transfer to the Christmas Valley radar pair."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from datetime import datetime
from hashlib import sha256
from statistics import fmean

import numpy as np

from closure.exchange import combine, common, evaluate, match_days, outcome

from . import data, radar_check, radars
from .data import EVIDENCE, HERE, RAW, ROOT, digest

CAT = json.loads((HERE / "oregon.json").read_text())
EAST = "cve"
WEST = "cvw"
ROLES = {EAST: "sources", WEST: "targets"}
PLAN = EVIDENCE / "oregon-plan.json"
PRED = EVIDENCE / "oregon-forecast.json"
NAMES = {"sources": "oregon-issued", "targets": "oregon-observed"}
RULES = (
    "src/closure/exchange.py",
    "experiments/radars.py",
    "experiments/data.py",
    "experiments/radar_check.py",
    "experiments/twins.py",
    "experiments/OREGON.md",
    "experiments/oregon.json",
    "evidence/radar-issued.csv",
)


def plan():
    expected = {radars.name(y, c) for y in radars.WINTERS for c in ROLES}
    if set(CAT) != expected:
        raise ValueError("unexpected radar files")
    for site, phase in ROLES.items():
        for year in radars.WINTERS:
            k = radars.name(year, site)
            row = CAT[k]
            if not row["path"].endswith("/" + k) or row["phase"] != phase:
                raise ValueError("wrong source or target")
    return {
        "rules": {name: digest(ROOT / name) for name in RULES},
        "predictions": ["activity", "activity_on_mode_pairs"],
        "operating_pair": [EAST, WEST],
        "comparison": "fhe",
        "start_offsets_h": [0, 4],
        "windows_per_radar": sum(len(list(radars.timeline(y))) for y in radars.WINTERS),
    }


def check_plan(sha):
    if not sha or digest(PLAN) != sha or json.loads(PLAN.read_text()) != plan():
        raise ValueError("wrong planning commitment")


def fetch(site, gh=False):
    phase = ROLES[site]
    old = data.CAT
    try:
        data.CAT = {k: v for k, v in CAT.items() if v["phase"] == phase}
        data.download(phase, gh)
    finally:
        data.CAT = old


def table(site):
    """Read only the named radar. The columns contain no seasonal-mean subtraction."""
    buf = io.StringIO(newline="")
    out = csv.writer(buf, lineterminator="\n")
    out.writerow([*radars.COLUMNS, "echo_std"])
    for year in radars.WINTERS:
        k = radars.name(year, site)
        if CAT[k]["phase"] != ROLES[site]:
            raise ValueError("wrong radar")
        data.check(RAW / k, CAT[k])
        calendar = list(radars.timeline(year))
        rec = {}
        with (RAW / k).open(encoding="utf-8-sig") as f:
            for v in csv.DictReader(q for q in f if not q.startswith("#")):
                t = datetime.fromisoformat(v["datetime_ut"])
                if t.hour not in radars.TIMES:
                    continue
                if t in rec:
                    raise ValueError("duplicate slot")
                q = v["reject_code"]
                if q == "0" and v["good_period"] == "True":
                    records = [
                        format(float(v[key]), fmt)
                        for key, fmt in (
                            ("orig_rti_fraction", ".8f"),
                            ("orig_rti_mean", ".8f"),
                            ("intSpect_by_rtiCnt", ".10f"),
                        )
                    ]
                    sigma = float(v["orig_rti_std"] or "nan")
                    records.extend(
                        [*radars.mode(v), f"{sigma:.8f}" if math.isfinite(sigma) else ""]
                    )
                elif q in {"1", "2", "3", "4"} and v["good_period"] == "False":
                    records = [""] * 6
                else:
                    raise ValueError("unknown quality state")
                rec[t] = [q, *records]
        if set(rec) != set(calendar):
            raise ValueError("missing calendar entries")
        for t in calendar:
            out.writerow([year, site, t.strftime("%Y-%m-%dT%H:%M:%SZ"), *rec[t]])
    return buf.getvalue()


def decode(text, site):
    clean = io.StringIO(newline="")
    writer = csv.writer(clean, lineterminator="\n")
    it = csv.reader(io.StringIO(text))
    if next(it) != [*radars.COLUMNS, "echo_std"]:
        raise ValueError("wrong table")
    writer.writerow(radars.COLUMNS)
    std = {}
    for row in it:
        if len(row) != 10 or row[1] != site:
            raise ValueError("wrong radar or columns")
        writer.writerow(row[:-1])
        if row[-1]:
            std[datetime.strptime(row[2], "%Y-%m-%dT%H:%M:%SZ")] = float(row[-1])
    groups = radars.read_table(clean.getvalue(), (site,))
    return {y: groups[y, site] for y in radars.WINTERS}, std


def published_input(site):
    return EVIDENCE / (NAMES[ROLES[site]] + ".csv")


def receipt(text):
    groups, _ = decode(text, EAST)
    return {
        "plan_sha256": digest(PLAN),
        "source_sha256": sha256(text.encode()).hexdigest(),
        "usable": sum(len(v) for v in groups.values()),
        "modes": sum(q.period is not None for v in groups.values() for q in v.values()),
        "forecast": "Larger source activity predicts larger held activity in each matched date pair",
    }


def issue(plan_sha):
    check_plan(plan_sha)
    text = table(EAST)
    doc = receipt(text)
    radars.exclusive(published_input(EAST), text)
    data.write(PRED, doc)
    return doc


def frozen(plan_sha, sha):
    check_plan(plan_sha)
    if not sha or digest(PRED) != sha:
        raise ValueError("wrong issue digest")
    raw = published_input(EAST).read_bytes().decode()
    if receipt(raw) != json.loads(PRED.read_text()):
        raise ValueError("changed radar predictions")
    return raw


def average(values):
    return round(fmean(values), 9) if values else None


def extra(source, target, far, std):
    """Use the same target pair for every direct comparison of local versus distant predictions."""
    near_score, far_score, sigma_score = [], [], []
    dates = set()
    for a, b, c, d in match_days(common(source, target, 0), 0.1):
        t, u = a.start, b.start
        change = d.power - c.power
        sigma_score.append(outcome(std[u] - std[t], change) if t in std and u in std else 0.5)
        if t not in far or u not in far or abs(far[t].fraction - far[u].fraction) > 0.1000000001:
            continue
        near_score.append(outcome(b.power - a.power, change))
        far_score.append(outcome(far[u].power - far[t].power, change))
        dates.update((t.date(), u.date()))
    return {
        "local": average(near_score),
        "distant": average(far_score),
        "days": len(dates),
        "comparisons": len(near_score),
        "echo_variability": average(sigma_score),
    }


def summarize(runs, offset):
    summary = combine(list(runs.values()))
    s = [d for d in runs.values() if d["mode_pairs"] >= 20 and d["mode_days"] >= 8]
    pm = average([v["mode_power"] for v in s])
    summary["mode_power"] = pm
    summary["mode_criterion"] = None
    if len(s) >= 5 and summary["eligible_mode_pairs"] >= 500:
        k = sum(
            r["mode_power"] > max(r["period_concordance"], r["direction_concordance"]) for r in s
        )
        delta = pm - max(summary["period_concordance"], summary["direction_concordance"])
        summary["mode_criterion"] = pm >= 0.65 and round(delta, 9) >= 0.10 and k * 3 >= 2 * len(s)
    valid = [r for r in runs.values() if "floors" in r]
    summary["gain_floor"] = None
    summary["positive_gain_floor"] = None
    if len(valid) >= 6:
        summary["gain_floor"] = min(
            average([v["floors"][k] for v in valid]) for k in valid[0]["floors"]
        )
        summary["positive_gain_floor"] = summary["gain_floor"] > 0
    if offset == 0:
        eligible = [v for v in runs.values() if v["pairs"] >= 100 and v["paired_days"] >= 30]
        with_distant = [
            v["extra"]
            for v in runs.values()
            if v["extra"]["comparisons"] >= 100 and v["extra"]["days"] >= 30
        ]
        summary.update(
            {
                "std": average([v["extra"]["echo_variability"] for v in eligible]),
                "matched_local": average([x["local"] for x in with_distant]),
                "matched_far": average([x["distant"] for x in with_distant]),
                "matched_winters": len(with_distant),
                "matched_comparisons": sum(x["comparisons"] for x in with_distant),
            }
        )
        summary["distant_criterion"] = None
        if len(with_distant) >= 6:
            summary["distant_criterion"] = (
                round(summary["matched_local"] - summary["matched_far"], 9) >= 0.05
            )
        summary["std_criterion"] = None
        if len(eligible) >= 6:
            summary["std_criterion"] = (
                round(summary["concordance"] - max(summary["std"], 1 - summary["std"]), 9) >= 0.03
            )
    return summary


def results(source, target, std, far):
    report = {}
    for offset in (0, 4):
        runs = {}
        for y in radars.WINTERS:
            a, b = source[y], target[y]
            r = evaluate(a, b, lead=offset)
            mode = [
                outcome(xx.power - x.power, yy.power - z.power)
                for x, xx, z, yy in match_days(common(a, b, offset), 0.1)
                if all(v.period is not None for v in (x, xx, z, yy))
            ]
            if len(mode) != r["mode_pairs"]:
                raise ValueError("matched subset changed")
            r["mode_power"] = average(mode)
            r["source_count"] = len(a)
            r["target_count"] = len(b)
            if r["pairs"] >= 100 and r["paired_days"] >= 30:
                times = sorted(a)
                x = np.array(
                    [
                        [
                            a[t].fraction,
                            a[t].strength,
                            a[t].power,
                            a[t].period if a[t].period is not None else np.nan,
                            a[t].azimuth if a[t].azimuth is not None else np.nan,
                        ]
                        for t in times
                    ]
                )
                held = {
                    t: [
                        q.fraction,
                        q.strength,
                        q.power,
                        q.period if q.period is not None else np.nan,
                        q.azimuth if q.azimuth is not None else np.nan,
                    ]
                    for t, q in b.items()
                }
                cross = radar_check.audit(
                    times, x, radar_check.fit_earlier(times, x), held, offset, r
                )
                if (
                    r["mode_pairs"]
                    and abs(cross["same_mode_sample_power"] - r["mode_power"]) > 1e-8
                ):
                    raise ValueError("activity calculation mismatch")
                r["floors"] = cross["rival_gain_floors"]
            if offset == 0:
                r["extra"] = extra(a, b, far[y, "fhe"], std)
            runs[str(y)] = r
        report[str(offset)] = {"seasons": runs, "summary": summarize(runs, offset)}
    tests = [report["0"]["summary"][k] for k in ("criterion", "mode_criterion")]
    report["primary_decision"] = False if False in tests else True if all(tests) else None
    return report


def score(plan_sha, sha):
    text = frozen(plan_sha, sha)
    source, std = decode(text, EAST)
    far = radars.read_table((EVIDENCE / "radar-issued.csv").read_text(), radars.SOURCE)
    held = table(WEST)
    target, _ = decode(held, WEST)
    report = results(source, target, std, far)
    report.update({"issued_sha256": sha, "target_sha256": sha256(held.encode()).hexdigest()})
    radars.exclusive(published_input(WEST), held)
    data.write(EVIDENCE / "oregon-scores.json", report)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["plan", "sources", "issue", "targets", "score", "check"])
    p.add_argument("--plan-sha")
    p.add_argument("--sha256")
    p.add_argument("--gh", action="store_true")
    a = p.parse_args()
    if a.phase == "plan":
        data.write(PLAN, plan())
    elif a.phase == "sources":
        check_plan(a.plan_sha)
        fetch(EAST, a.gh)
    elif a.phase == "issue":
        print(issue(a.plan_sha))
    elif a.phase == "targets":
        frozen(a.plan_sha, a.sha256)
        fetch(WEST, a.gh)
    elif a.phase == "score":
        score(a.plan_sha, a.sha256)
    else:
        control = (EVIDENCE / "oregon-plan.sha256").read_text().split()[0]
        key = (EVIDENCE / "oregon.sha256").read_text().split()[0]
        frozen(control, key)
        issue(control)
        score(control, key)
        print("PASS Oregon replay")


if __name__ == "__main__":
    main()
