"""Build a standalone report from recorded scores. No raw inputs or network required."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from closure.geometry import BEACONS, Site
from closure.report import page

from .data import EVIDENCE, write
from .forecast import DAYS, WINDOW, minute_series, stacked


def traces():
    result = {}
    for day, targets in DAYS.items():
        lo, hi = WINDOW[day]
        stop = min(hi, 790) if day.startswith("2022") else hi

        def values(v):
            return [round(float(x), 5) if np.isfinite(x) else None for x in v]

        result[day] = {"training": values(stacked(day, stop)[lo:]), "range": [lo, hi]}
        for n in targets:
            result[day][str(n)] = values(minute_series(day, n, {"reveal"})[lo:hi])
    return result


def study():
    def load(name):
        return json.loads((EVIDENCE / (name + ".json")).read_text())

    d = load("design")
    power = load("power-forecast")["predictions"]
    labels = load("power-scores")
    spacing = []
    for site, day in (("N8GA", "2024-07-26"), ("G4HZX", "2025-03-29")):
        for f in sorted(labels[site], key=float):
            raw = labels[site][f]
            card = {"station": site, "day": day, "mhz": f}
            for i, key in enumerate(("same", "later")):
                points = [
                    [j, pred["difference_hz"], pair[i][0]]
                    for j, (pred, pair) in enumerate(
                        zip(power[site][f], raw["labels"], strict=True)
                    )
                    if pred and "difference_hz" in pred and pair and pair[i]
                ]
                card[key] = {"summary": raw[key], "points": points}
            spacing.append(card)
    tx = BEACONS[d["input"]["beacon"]]
    d["footprints"] = {}
    for f in d["input"]["fractions"]:
        points = [tx.at(Site.grid(s["grid"]), f) for s in d["input"]["observations"]]
        origin = Site.from_unit(sum(p.unit for p in points))
        d["footprints"][str(f)] = [origin.xy(p).tolist() for p in points]
    out = {
        "kind": "archive",
        "spacing": spacing,
        "days": {day: load(day) for day in ("2024-04-08", "2024-05-10", "2024-05-11")},
        "design": d,
        "radar": [
            z
            for z in load("external-scores")["radar"]["comparisons"]
            if z["radar"] == "bks" and "bearing_error" in z
        ],
        "forecasts": [],
    }
    traces = load("crest-traces")
    stations = load("scores")["station"]
    pulses = load("pulse-scores")
    anchor = load("forecast")["observables"]
    for day in reversed(DAYS):
        for node, grid in DAYS[day].items():
            site = f"N{node:07d}"
            info = stations[day + " " + site]
            out["forecasts"].append(
                {
                    **info,
                    "name": f"{day} · {site}",
                    "grid": grid,
                    "site": site,
                    "training": traces[day]["training"],
                    "range": traces[day]["range"],
                    "target": traces[day][str(node)],
                    "issue": anchor[day]["issue_min"],
                    "tests": pulses[f"{day}/{node}"]["summary"][
                        "radial" if day.startswith("2022") else "solar"
                    ],
                }
            )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--traces", action="store_true", help="reconstruct the chart table from station files"
    )
    a = p.parse_args()
    if a.traces:
        write(a.out, traces())
    else:
        with a.out.open("x") as f:
            f.write(page(study()))
