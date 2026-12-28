"""Exploratory checks on the hourly variation in matching accuracy."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from closure.geometry import BEACONS, R, Site
from closure.robustness import boundary, permutation_distribution, schedule_envelope

from .data import EVIDENCE, write

ROUTES = {"ohio": ("WWV", "EN91fl", "EN91fh"), "netherlands": ("CHU", "JO33kg", "JO33lg")}


def sun(minute):
    """Subsolar latitude and longitude, 15 January 2022, NOAA fractional-year approximation."""
    g = 2 * math.pi / 365 * (14 + (minute / 60 - 12) / 24)
    c, s = math.cos, math.sin
    eq = 229.18 * (
        0.000075 + 0.001868 * c(g) - 0.032077 * s(g) - 0.014615 * c(2 * g) - 0.040849 * s(2 * g)
    )
    d = (
        0.006918
        - 0.399912 * c(g)
        + 0.070257 * s(g)
        - 0.006758 * c(2 * g)
        + 0.000907 * s(2 * g)
        - 0.002697 * c(3 * g)
        + 0.00148 * s(3 * g)
    )
    return Site(math.degrees(d), (360 - (minute + eq) / 4) % 360 - 180)


def intervals(mask):
    """Half-open intervals on a UTC day. Daylight may straddle midnight."""
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return [[int(lo), int(hi)] for lo, hi in edges.reshape(-1, 2)]


def solar(route):
    tx, a, b = route
    sender = BEACONS[tx]
    end = Site.grid(b)
    samples = {
        "transmitter": sender,
        "receiver": end,
        **{str(f): sender.at(end, f) for f in (0.25, 0.5, 0.75)},
    }
    noon = [sun(m).unit for m in range(1440)]
    groups = {}
    for key, site in samples.items():
        angles = np.rad2deg(np.arcsin(np.array(noon) @ site.unit))
        days = {}
        for height in (0, 90, 250, 350):
            threshold = -math.degrees(math.acos(R / (R + height)))
            days[str(height)] = intervals(angles > threshold)
        groups[key] = {"coordinates": [site.lat, site.lon], "sunlit_min": days}
    return {
        "ray_km": sender.distance(end),
        "grid_km": Site.grid(a).distance(end),
        "positions": groups,
    }


def analyze(ref, target, scores):
    p = scores["doppler"]["rows"]
    choices = [[v["choice"] for v in q["independent"]] for q in p]
    wins = []
    metrics = []
    radii = []
    for i, h in enumerate(p):
        labels = choices[i]
        a = ref["doppler"][4 * i : 4 * i + 4]
        y = target["doppler"][4 * i : 4 * i + 4]
        wall = [boundary(a, z) for z in y]
        for k, b in enumerate(wall):
            wins.append(int(labels[k] == k))
            if b and b["winner"] != labels[k]:
                raise ValueError("boundary and registered choice differ")
            radii.append(round(b["angle_deg"], 4) if b else None)
        truth = [w["scores"][k] for k, w in enumerate(h["independent"])]
        other = [w["scores"][j] for k, w in enumerate(h["independent"]) for j in range(4) if k != j]
        metrics.append(
            {
                "hits": sum(wins[-4:]),
                "median_same": round(float(np.median(truth)), 6),
                "median_other": round(float(np.median(other)), 6),
                "reference_step": round(
                    float(np.nanmedian(np.abs(np.diff(np.asarray(a, float))))), 6
                ),
                "target_step": round(float(np.nanmedian(np.abs(np.diff(np.asarray(y, float))))), 6),
            }
        )
    groups = {}
    for threshold in (0, 5, 10, 15, 20, 30):
        which = [k for k, v in enumerate(radii) if v is not None and v >= threshold]
        groups[str(threshold)] = {"hits": sum(wins[k] for k in which), "n": len(which)}
    return {
        "hourly": metrics,
        "conditional": permutation_distribution(choices),
        "angular_margins": radii,
        "margin_groups": groups,
        "drop_run": [schedule_envelope(choices, h) for h in (1, 3, 5, 6, 8)],
        "start_of_longest_streak": best_run(wins),
    }


def best_run(wins):
    best = (0, 0)
    run = 0
    for i, a in enumerate(wins):
        run = run + 1 if a else 0
        if run > best[1]:
            best = (i + 1 - run, run)
    return {"quarter": best[0], "length": best[1]}


def daylight_scores(route, choices):
    """Descriptive comparison only. Heights are alternatives, never an inversion."""
    midpoints = np.arange(96) * 15 + 7.5
    out = {}
    for height in (0, 90, 250, 350):
        visible = np.ones(96, bool)
        for loc in route["positions"].values():
            light = np.zeros(96, bool)
            for lo, hi in loc["sunlit_min"][str(height)]:
                light |= (midpoints >= lo) & (midpoints < hi)
            visible &= light
        hits = np.array([v["choice"] == i for r in choices for i, v in enumerate(r["independent"])])
        out[str(height)] = {
            "quarters": np.flatnonzero(visible).tolist(),
            "n": int(visible.sum()),
            "hits": int(hits[visible].sum()),
            "other_n": int((~visible).sum()),
            "other_hits": int(hits[~visible].sum()),
        }
    return out


def study():
    f = json.loads((EVIDENCE / "neighbor-forecast.json").read_text())["cases"]
    y = json.loads((EVIDENCE / "neighbor-scores.json").read_text())
    result = {}
    for name, value in ROUTES.items():
        route = solar(value)
        summary = analyze(f[name]["reference"], y[name]["target"], y[name]["comparisons"])
        by_light = daylight_scores(route, y[name]["comparisons"]["doppler"]["rows"])
        result[name] = {"route": route, "illumination": by_light, **summary}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    write(p.parse_args().out, study())
