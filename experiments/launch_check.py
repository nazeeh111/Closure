"""Independent rectangular pole cover. Enumerate all identities without merging intervals."""

from __future__ import annotations

import csv
import json
import math
from datetime import UTC, datetime, timedelta
from itertools import product

import numpy as np

from .data import EVIDENCE, ROOT, digest, write
from .ring_check import TEN, R, check_inputs, endcaps, point, vector

NODES = (*TEN, 4, 35)
CHOICES = [("WWV", "WWVH") if i in TEN else ("CHU",) for i in NODES]
TX = [(i, tx) for i, names in zip(NODES, CHOICES, strict=True) for tx in names]
UNIQUE = ("WWVH", "WWVH", "WWVH", "WWV", "WWVH", "WWVH", "CHU", "CHU")
WHEN = datetime(2021, 10, 28, 15, 27, 30, tzinfo=UTC)
PARAMETERS = {
    # half-span, timing in s, position in km and fastest speed in m/s
    "middle": (0, 60, 10, 1000),
    "default": (0.10, 60, 10, 1000),
    "wide": (0.25, 60, 10, 1000),
    "no_displacement": (0.10, 60, 0, 1000),
    "perfect": (0.10, 0, 0, 1000),
    "eight_seconds": (0.10, 8, 10, 1000),
    "slow": (0.10, 60, 10, 200),
}


def distance(p, node, tx, f):
    q = point(node, tx, f)
    return R * math.atan2(np.linalg.norm(np.cross(p, q)), p @ q)


def reject(params, max_age=math.inf, *, omit_unique=False):
    h, dt, offset, limit = params
    margin = dt * limit / 1000 + offset
    max_distance = max_age * limit / 1000 + margin
    evaluate = endcaps(TX, h)
    combos = np.asarray(
        [
            [TX.index((k, t)) for k, t in zip(NODES, names, strict=True)]
            for names in product(*CHOICES)
            if not omit_unique or names != UNIQUE
        ]
    )
    # Cover both hemispheres. Reversing all distances changes launch time.
    a, b = np.mgrid[-8:8, 0:32]
    step = math.pi / 16
    lat, lon = (a.ravel() + 0.5) * step, (b.ravel() + 0.5) * step
    cells = 0
    for _ in range(27):
        cells += len(lat)
        if cells > 500_000:
            break
        xyz = np.column_stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])
        x1, x2 = evaluate(xyz)
        near = np.arccos(np.clip(x1, -1, 1)) * R
        far = np.arccos(np.clip(x2, -1, 1)) * R
        # Length of the straight coordinate path using the largest possible
        # cosine over the cell, plus a separate 2 m numerical tolerance.
        cover = R * step / 2 * np.hypot(1, np.cos(np.maximum(0, abs(lat) - step / 2))) + 0.002
        keep = np.zeros(len(lat), dtype=bool)
        for i in range(0, len(lat), 768):
            rows = slice(i, i + 768)
            highest = near[rows][:, combos].max(axis=2)
            lowest = far[rows][:, combos].min(axis=2)
            rho = cover[rows, None]
            # For the same assignment, both inequalities are necessary.
            keep[rows] = np.any(
                (highest <= max_distance + rho) & (highest - lowest <= 2 * (margin + rho)), axis=1
            )
        if not np.any(keep):
            return len(combos)
        step /= 2
        lat = (lat[keep, None] + np.array([-1, -1, 1, 1]) * step / 2).ravel()
        lon = (lon[keep, None] + np.array([-1, 1, -1, 1]) * step / 2).ravel()
    raise ValueError("unproved launch exclusion")


def close(x, y):
    return math.isclose(x, y, abs_tol=1e-5, rel_tol=0)


def location(x):
    y, z = x
    if not (-90 <= y <= 90 and -180 <= z <= 180):
        raise ValueError("invalid source")
    return vector(x)


def example(record, params):
    h, dt, offset, limit = params
    age, achieved = record["youngest_age_s"]
    witness = record["example"]
    label = [
        (WHEN - timedelta(seconds=s)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for s in [math.ceil(achieved), math.floor(age)]
    ]
    if (
        not 0 <= (achieved - age) * limit / 1000 <= 0.251
        or record["decision"] != "bounded"
        or witness["speed_m_s"] != limit
        or not close(witness["age_s"], achieved)
        or record["latest_launch_interval_utc"] != label
    ):
        raise ValueError("age or UTC interval inconsistent")
    p = location(witness["pole_deg"])
    for k, allowed, row in zip(NODES, CHOICES, witness["paths"], strict=True):
        f = row["fraction"]
        if row["node"] != str(k) or row["from"] not in allowed or not 0.5 - h <= f <= 0.5 + h:
            raise ValueError("invalid path example")
        d = distance(p, k, row["from"], f)
        shift = row["radial_shift_km"]
        delta = (d + shift) * 1000 / limit - achieved
        if (
            not close(d, row["nominal_km"])
            or not close(delta, row["arrival_offset_s"])
            or not 0 <= d + shift <= math.pi * R
            or abs(shift) > offset + 1e-6
            or abs(delta) > dt + 1e-5
        ):
            raise ValueError("launch example fails")


def interval(rec):
    p = location(rec["pole_deg"])
    if rec["nominal_common_interval_km"] != [3750, 3796] or rec[
        "common_interval_km_if_connected_within_10_km"
    ] != [3760, 3786]:
        raise ValueError("wrong interior interval")
    for k, t, row in zip(NODES, UNIQUE, rec["paths"], strict=True):
        endpoints = [distance(p, k, t, f) for f in (0.4, 0.6)]
        if (
            row["node"] != str(k)
            or row["from"] != t
            or not all(close(x, y) for x, y in zip(endpoints, row["endpoints_km"], strict=True))
            or min(endpoints) > 3749.5
            or max(endpoints) < 3796.2
        ):
            raise ValueError("common interval fails")


def validate():
    data = json.loads((EVIDENCE / "launch.json").read_bytes())
    spec = ROOT / "examples/rings.json"
    scores = EVIDENCE / "flash-scores.json"
    traces = EVIDENCE / "flash-measurements.csv"
    if digest(spec) != data["assumptions_sha256"] or digest(scores) != data["source_score_sha256"]:
        raise ValueError("source changed")
    with traces.open() as f:
        check_inputs(
            json.loads(spec.read_bytes()),
            json.loads(scores.read_bytes()),
            list(csv.DictReader(f)),
            digest(traces),
        )
    interval(data["common_interval"])
    if set(PARAMETERS) != set(data["cases"]):
        raise ValueError("wrong launch cases")
    results = {}
    for name, params in PARAMETERS.items():
        r = data["cases"][name]
        if r["assumptions"] != {
            "coincident_utc": "2021-10-28T15:27:30Z",
            "half_span": params[0],
            "timing_s": params[1],
            "position_km": params[2],
            "fastest_m_s": params[3],
        }:
            raise ValueError("changed assumptions")
        if name == "middle":
            if r["decision"] != "excluded":
                raise ValueError("unexpected midpoint outcome")
            results[name] = {"excluded": reject(params)}
            continue
        example(r, params)
        age = math.floor(r["youngest_age_s"][0])
        results[name] = {"excludes_age_at_most_s": age, "identities_checked": reject(params, age)}
    return {
        "launch": results,
        "excluded_other_identities_at_8_s": reject(PARAMETERS["eight_seconds"], omit_unique=True),
        "all_endpoints_checked": True,
    }


if __name__ == "__main__":
    write(EVIDENCE / "launch-check.json", validate())
