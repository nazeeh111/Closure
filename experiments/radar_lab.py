"""Reduce the measured, matched four-mode comparisons for a self-contained lab.

No example is drawn from a hypothetical completion. The all-eligible score uses
a different sample. Check both sets of denominators before building the page.
"""

from __future__ import annotations

import json
from datetime import timedelta
from statistics import fmean

from .data import EVIDENCE
from .radar_check import load

SITES = {
    "oregon": ("Christmas Valley", "CVE", "CVW", "oregon"),
    "kansas": ("Fort Hays", "FHE", "FHW", "radar"),
    "virginia": ("Virginia", "BKS", "WAL", "radar"),
}


def observation(value):
    return [value[2], value[3], value[4], value[0]]


def comparisons(x, y, offset):
    rows = []
    pairs = []
    raw = []
    for t, r in sorted(x.items()):
        u = t + timedelta(hours=offset)
        if u not in y:
            continue
        v = y[u]
        if not (r[3] > 0 and v[3] > 0):
            continue
        for i, (d, a, b) in enumerate(raw):
            if (
                d.month == t.month
                and d.hour == t.hour
                and 2 <= (t - d).days <= 28
                and max(abs(r[0] - a[0]), abs(v[0] - b[0])) <= 0.1000000001
            ):
                pairs.append([i, len(rows)])
        rows.append([t.strftime("%Y-%m-%d"), t.hour, observation(r), observation(v)])
        raw.append((t, r, v))
    return rows, pairs


def dataset():
    def read(key):
        return json.loads((EVIDENCE / f"{key}.json").read_text())

    oregon = read("oregon-scores")
    original = read("radar-scores")["scores"]
    audit = read("radar-check")
    bounds = read("selection")
    checks = read("witnesses")
    out = {}
    for key, (name, src, dest, study) in SITES.items():
        left, right = load(study + "-issued.csv"), load(study + "-observed.csv")
        label = (src + "-" + dest).lower()
        site = out[key] = {
            "name": name,
            "source": src,
            "target": dest,
            "gaps": {
                "lower": bounds[label]["shared_floor_ppm"] / 1e6,
                "restricted": bounds[label]["terminator_excluded_ppm"] / 1e6,
                "gains": [checks[label][arm]["gain"] for arm in ("low", "high")],
            },
        }
        for lag in (0, 4):
            code = f"{label}/{lag}/0.10"
            rec = oregon[str(lag)] if key == "oregon" else original[code]
            summary = rec["summary"]
            years = []
            for year, z in rec["seasons"].items():
                if z["mode_pairs"] < 20 or z["mode_days"] < 8:
                    continue
                y = int(year)
                rows, pairs = comparisons(left[y, src.lower()], right[y, dest.lower()], lag)
                if len(pairs) != z["mode_pairs"]:
                    raise ValueError("inconsistent support")
                power = (
                    z["mode_power"]
                    if key == "oregon"
                    else audit[code]["winters"][year]["same_mode_sample_power"]
                )
                years.append(
                    {
                        "start": y,
                        "rows": rows,
                        "pairs": pairs,
                        "rates": [power, z["period_concordance"], z["direction_concordance"]],
                    }
                )
            if sum(len(y["pairs"]) for y in years) != summary["eligible_mode_pairs"]:
                raise ValueError("mode count changed")
            rates = [fmean(y["rates"][j] for y in years) for j in range(3)]
            if (
                abs(
                    rates[0]
                    - (
                        summary["mode_power"]
                        if key == "oregon"
                        else audit[code]["summary"]["power_on_mode_pairs"]
                    )
                )
                > 1e-8
            ):
                raise ValueError("wrong four-mode average")
            site[str(lag)] = {
                "years": years,
                "rates": rates,
                "activity": summary["concordance"],
                "rival": summary["control"],
                "n": summary["eligible_pairs"],
                "seasons": summary["winters"],
            }
    return out
