"""Exploratory 28 October coincident-peak study on the sphere, after register 010."""

from __future__ import annotations

import json
import math
from itertools import product

from closure.geometry import Site
from closure.ring_plan import TX, plan
from closure.rings import fit

from .data import EVIDENCE, ROOT, digest, write
from .flash_inputs import grid

SPEC = ROOT / "examples/rings.json"
CORE = (29, 34, 4, 35)
WWV = (7, 8, 14, 29, 34, 36)
NODES = (*WWV, 4, 35)
SPAN = (
    0,
    0.025,
    0.05,
    0.075,
    0.08,
    0.09,
    0.1,
    0.11,
    0.12,
    0.125,
    0.13,
    0.131,
    0.14,
    0.15,
    0.175,
    0.2,
    0.225,
    0.25,
)
DEFAULT = {k: ("WWV" if k in WWV else "CHU") for k in NODES}


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounded(v) for v in value]
    if type(value) is float:
        return round(value, 9)
    return value


def select():
    result = json.loads((EVIDENCE / "flash-scores.json").read_bytes())
    peak = result["labels"][str(result["primary_trigger"])]
    ids = {int(k) for k, r in peak.items() if r["strong"]}
    if ids != set(NODES) or any(peak[str(k)]["peak_minute"] != 927 for k in ids):
        raise ValueError("unexpected time or path set")
    spec = json.loads(SPEC.read_text())
    if spec["coincident_utc"] != "2021-10-28T15:27:30Z" or len(spec["paths"]) != len(ids):
        raise ValueError("wrong example epoch")
    for k, path in zip(NODES, spec["paths"], strict=True):
        if (str(k), grid(k)) != (path["node"], path["grid"]):
            raise ValueError("unexpected example path")
    return spec


def experiment(codes, h, tolerance=0.02):
    rays = [(TX[tx], Site.grid(grid(k))) for k, tx in codes]
    ans = fit(rays, h, tolerance_km=tolerance)
    return {
        "paths": [[k, tx] for k, tx in codes],
        "half_span": h,
        "lower_km": math.floor(ans["lower_km"] * 1000) / 1000,
        "upper_km": math.ceil(ans["upper_km"] * 1000) / 1000,
        "witness": rounded(ans["witness"]),
    }


def launch_bound():
    """A necessary latest launch time from two separated arcs, no pole fitting."""
    u = Site.grid(grid(29))
    v = Site.grid(grid(35))
    a = TX["WWV"]
    b = TX["CHU"]
    separation = a.at(u).distance(b.at(v))
    free = 0.1 * (a.distance(u) + b.distance(v)) + 20
    lower = (separation - free) / 2
    # At 1 km/s, the latest arrival consistent with the observation is
    # 60 seconds later than its label. A slower front leaves earlier.
    return {
        "midpoints_km": round(separation, 5),
        "maximum_deduction_km": round(free, 5),
        "minimum_farther_radius_km": math.floor(lower * 1000) / 1000,
        "latest_launch_before_utc_s": math.ceil(927 * 60 + 30 + 60 - lower),
    }


def study():
    spec = select()
    regular = list(DEFAULT.items())
    curve = [experiment(regular, h) for h in SPAN]
    losses = {str(k): experiment([row for row in regular if row[0] != k], 0.1, 0.2) for k in NODES}
    basic = experiment(regular[:6], 0.0, 0.2)
    cases = {}
    for r, s in product(("WWV", "WWVH"), repeat=2):
        quartet = [(29, r), (34, s), (4, "CHU"), (35, "CHU")]
        both = quartet + [(k, v) for k in WWV if k not in CORE for v in ("WWV", "WWVH")]
        rec = {
            "middle": experiment(quartet, 0.0, 0.1),
            "inner": experiment(quartet, 0.1, 0.1),
            "limit": experiment(quartet, 0.13, 0.1),
            "broad": experiment(both, 0.25, 0.1),
        }
        if (r, s) == ("WWV", "WWVH"):
            for h, label in [(0.08, "possible"), (0.1, "possible_spare")]:
                rec[label] = experiment(both, h)
        if r == "WWVH":
            rec["beyond"] = experiment(quartet, 0.131, 0.1)
        if (r, s) == ("WWV", "WWV"):
            rec["transition"] = experiment(both, 0.131, 0.02)
        cases[r + "_" + s] = rec
    design = plan(spec)
    for row in design["assignments"]:
        a = row["transmitters"]
        verdict = "fits" if a["29"] == "WWV" and a["34"] == "WWVH" else "excluded"
        if row["decision"] != verdict:
            raise ValueError("assignment counterexample")
    return {
        "status": "post-reveal geometric sensitivity analysis",
        "source_score_sha256": digest(EVIDENCE / "flash-scores.json"),
        "spec_sha256": digest(SPEC),
        "launch_bound": launch_bound(),
        "nominal": curve,
        "without": losses,
        "wwv_only": basic,
        "four_paths": cases,
        "survey": rounded(design),
    }


if __name__ == "__main__":
    write(EVIDENCE / "circles.json", study())
