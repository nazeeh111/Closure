"""Post-reveal sensitivity to internally consistent unknown radar windows."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

from closure.selection import lower_ppm, star

from .data import EVIDENCE, write
from .radar_check import CONTROLS, fit_earlier, load

NAMES = tuple(sign + c for sign in ("+", "-") for c in CONTROLS)
STEP = 100_000_000
TOL = STEP // 10


def eligible_indices(t, x):
    hours = np.array([v.hour for v in t])
    months = np.array([v.month for v in t])
    dates = np.array([v.date().toordinal() for v in t])
    f = np.rint(x[:, 0] * STEP).astype(int)
    a, b = np.triu_indices(len(t), 1)
    gap = dates[b] - dates[a]
    keep = (
        (hours[a] == hours[b])
        & (months[a] == months[b])
        & (gap >= 2)
        & (gap <= 28)
        & (np.abs(f[a] - f[b]) <= TOL)
    )
    return a[keep], b[keep]


def tighter(source, target, registered, terminator):
    times = sorted(source)
    x = np.array([source[t] for t in times])
    a, b = eligible_indices(times, x)
    fraction = np.rint(x[:, 0] * STEP).astype(int)
    v = np.c_[x[:, 2], fraction, x[:, 1], np.abs(fraction - STEP // 2), fit_earlier(times, x)]
    orders = np.sign(np.nan_to_num(v[b] - v[a])).astype(int)
    delta = orders[:, 0, None] - np.c_[orders[:, 1:], -orders[:, 1:]]
    y = np.array([target.get(t, [np.nan] * 5) for t in times])
    seen = np.isfinite(y[:, 0])
    observed = seen[a] & seen[b] & (np.abs(np.rint((y[b, 0] - y[a, 0]) * STEP)) <= TOL)
    both = ~seen[a] & ~seen[b]
    single = seen[a] ^ seen[b]
    truth = np.sign(y[b[observed], 2] - y[a[observed], 2]).astype(int)
    base = (delta[observed] * truth[:, None]).sum(axis=0)
    n = int(observed.sum())
    if n != registered["pairs"] or int(both.sum() + single.sum()) != registered["unknown_pairs"]:
        raise ValueError("different comparison population")
    if n < 100 or registered["paired_days"] < 30:
        raise ValueError("only use admitted winters")
    # Orient each edge from the known date to the missing date.
    exclude = np.array([t in terminator for t in times])
    if np.any(exclude & seen):
        raise ValueError("accepted target excluded")
    veto = exclude[a] | exclude[b]
    parts = defaultdict(list)
    for i in np.flatnonzero(single):
        if seen[a[i]]:
            parts[b[i]].append((a[i], delta[i]))
        else:
            parts[a[i]].append((b[i], -delta[i]))
    sets = []
    admitted = []
    for u, edges in parts.items():
        dates = [j for j, d in edges]
        cov = np.rint(y[dates, 0] * STEP).astype(int)
        mag = y[dates, 2]
        sets.append(star(cov, mag, [d for j, d in edges], TOL, maximum=STEP))
        if not exclude[u]:
            admitted.append(sets[-1])
    adjusted = lower_ppm(base, n, admitted, abs(delta[both & ~veto]))
    enhanced = lower_ppm(base, n, sets, abs(delta[both]))
    relaxed = lower_ppm(base, n, [], abs(delta[both | single]))
    if (enhanced < relaxed).any():
        raise ValueError("bound weakened")
    return {
        "terminator_pairs": int(veto.sum()),
        "terminator_excluded_ppm": dict(zip(NAMES, adjusted.tolist(), strict=True)),
        "one_missing": int(single.sum()),
        "two_missing": int(both.sum()),
        "shared_groups": len(parts),
        "max_group": max(map(len, parts.values()), default=0),
        "enhanced_ppm": dict(zip(NAMES, enhanced.tolist(), strict=True)),
        "free_ppm": dict(zip(NAMES, relaxed.tolist(), strict=True)),
    }


def assess(src, dst, pair, records, old):
    results = {}
    left, right = pair
    file = "oregon-observed.csv" if right == "cvw" else "radar-observed.csv"
    with (EVIDENCE / file).open() as f:
        blocked = {
            datetime.strptime(q["utc"], "%Y-%m-%dT%H:%M:%SZ")
            for q in csv.DictReader(f)
            if q["site"] == right and q["state"] == "1"
        }
    for year in range(2010, 2020):
        tag = str(year)
        truth = records[tag]
        if truth["pairs"] < 100 or truth["paired_days"] < 30:
            continue
        r = tighter(src[year, left], dst[year, right], truth, blocked)
        for k, v in r["free_ppm"].items():
            if abs(v / 1e6 - old[tag][k]) > 1.01e-6:
                raise ValueError("disagreement with independent pair calculation")
        results[tag] = r

    def floor(key):
        return min(
            sum(result[key][k] for result in results.values()) // len(results) for k in NAMES
        )

    return {
        "seasons": results,
        "original_floor_ppm": floor("free_ppm"),
        "shared_floor_ppm": floor("enhanced_ppm"),
        "terminator_excluded_ppm": floor("terminator_excluded_ppm"),
    }


def study():
    official = json.loads((EVIDENCE / "radar-scores.json").read_text())["scores"]
    check = json.loads((EVIDENCE / "radar-check.json").read_text())
    o = json.loads((EVIDENCE / "oregon-scores.json").read_text())["0"]["seasons"]
    out = {}
    x = load("radar-issued.csv")
    y = load("radar-observed.csv")
    for pair in (("bks", "wal"), ("fhe", "fhw")):
        k = "-".join(pair)
        site = k + "/0/0.10"
        previous = {w: v["rival_gain_floors"] for w, v in check[site]["winters"].items()}
        out[k] = assess(x, y, pair, official[site]["seasons"], previous)
    out["cve-cvw"] = assess(
        load("oregon-issued.csv"),
        load("oregon-observed.csv"),
        ("cve", "cvw"),
        o,
        {k: v["floors"] for k, v in o.items() if "floors" in v},
    )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    data = study()
    write(p.parse_args().out, data)
    for name, case in data.items():
        print(
            name,
            len(case["seasons"]),
            case["original_floor_ppm"],
            case["shared_floor_ppm"],
            case["terminator_excluded_ppm"],
        )
