"""Independent challenge of the October small-circle exclusions and constructive fits.

No calls to the instrument's geometry, triangle solver, projection or path reader.
Use a latitude-longitude cover, endpoint derivatives and the triangle inequality.
"""

from __future__ import annotations

import csv
import json
import math
from itertools import product
from statistics import median

import numpy as np

from .data import EVIDENCE, ROOT, digest, write

R = 6371.0088
ANTENNAS = {
    "WWV": (40.679, -105.042),
    "CHU": (45.295, -75.755),
    "WWVH": ((21 * 3600 + 59 * 60 + 18.2) / 3600, -(159 * 3600 + 45 * 60 + 51.3) / 3600),
}
GRIDS = {
    4: "EN91FL",
    7: "EN91FH",
    8: "EN91FL",
    14: "FN21EI",
    29: "DM45DC",
    34: "FN13WD",
    35: "JO33LG",
    36: "FN42HP",
}
TEN = (7, 8, 14, 29, 34, 36)


def locate(s):
    e, n, i, j, u, v = s
    lat = -90 + 10 * (ord(n) - 65) + int(j) + (ord(v) - 65 + 0.5) / 24
    lon = -180 + 20 * (ord(e) - 65) + 2 * int(i) + (ord(u) - 65 + 0.5) / 12
    return lat, lon


def vector(pair):
    lat, lon = map(math.radians, pair)
    return np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)])


def point(node, tx, fraction):
    a = vector(ANTENNAS[tx])
    b = vector(locate(GRIDS[node]))
    arc = math.atan2(np.linalg.norm(np.cross(a, b)), a @ b)
    v = math.sin((1 - fraction) * arc) * a + math.sin(fraction * arc) * b
    return v / np.linalg.norm(v)


def recalculate(record):
    w = record["witness"]
    pole = vector(w["pole_deg"])
    d = []
    for (node, tx), f in zip(record["paths"], w["fractions"], strict=True):
        if abs(f - 0.5) > record["half_span"] + 1e-10:
            raise ValueError("footprint outside arc")
        unit = point(node, tx, f)
        d.append(R * math.atan2(np.linalg.norm(np.cross(unit, pole)), unit @ pole))
    error = (max(d) - min(d)) / 2
    if (
        max(abs(a - b) for a, b in zip(w["radii_km"], d, strict=True)) > 0.0001
        or abs(w["achieved_km"] - error) > 0.0001
        or abs(w["common_radius_km"] - (max(d) + min(d)) / 2) > 0.0001
        or not all(
            math.isfinite(a) for a in (*d, *w["radii_km"], w["common_radius_km"], w["achieved_km"])
        )
        or not record["lower_km"] - 0.0001 <= error <= record["upper_km"]
    ):
        raise ValueError("ring witness does not reproduce")
    return error


def endcaps(paths, w):
    a, b = map(
        np.array,
        zip(*[(point(i, tx, 0.5 - w), point(i, tx, 0.5 + w)) for i, tx in paths], strict=True),
    )
    if w == 0:
        return lambda poles: (poles @ a.T, poles @ a.T)
    normal = np.cross(a, b)
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    left, right = np.cross(normal, a), np.cross(normal, b)

    def extrema(poles):
        one, two = poles @ a.T, poles @ b.T
        s, t = poles @ left.T, poles @ right.T
        extreme = np.sqrt(np.maximum(0, 1 - (poles @ normal.T) ** 2))
        mx = np.where((s > 0) & (t < 0), extreme, np.maximum(one, two))
        mn = np.where((s < 0) & (t > 0), -extreme, np.minimum(one, two))
        return mx, mn

    return extrema


def reject(paths, w, km):
    """Show that boxes covering every pole have residual > km, or raise."""
    bounds = endcaps(paths, w)
    latstep, lonstep = np.pi / 16, np.pi / 16
    x, y = map(
        np.array,
        zip(
            *[((a + 0.5) * latstep, (b + 0.5) * lonstep) for a in range(8) for b in range(32)],
            strict=True,
        ),
    )
    seen = 0
    for _ in range(29):
        seen += len(x)
        if seen > 3_000_000:
            raise ValueError("unresolved challenge, increase tolerance or subdivision budget")
        centres = np.column_stack([np.cos(x) * np.cos(y), np.cos(x) * np.sin(y), np.sin(x)])
        mx, mn = bounds(centres)
        nearest = np.arccos(np.clip(mx.min(axis=1), -1, 1))
        farthest = np.arccos(np.clip(mn.max(axis=1), -1, 1))
        error = R * (nearest - farthest) / 2
        radius = R * np.hypot(latstep, lonstep * np.cos(np.maximum(0, x - latstep / 2))) / 2
        if np.min(error) < km - 0.002:
            raise ValueError("circle violates claimed lower bound")
        keep = error - radius <= km + 0.002
        if not keep.any():
            return seen
        latstep /= 2
        lonstep /= 2
        x = (x[keep, None] + np.array([-1, -1, 1, 1]) * (latstep / 2)).ravel()
        y = (y[keep, None] + np.array([-1, 1, -1, 1]) * (lonstep / 2)).ravel()
    raise ValueError("uncertainty exceeds budget")


def conditions(record, paths, w):
    if record["half_span"] != w or sorted(map(tuple, record["paths"])) != sorted(paths):
        raise ValueError("wrong path assumptions")


def check_inputs(example, scores, data, csv_hash):
    if (
        example.get("fastest_m_s") != 1000
        or example.get("timing_s") != 60
        or example.get("position_km") != 10
        or example.get("half_span") != 0.10
        or example.get("coincident_utc") != "2021-10-28T15:27:30Z"
    ):
        raise ValueError("different observation assumptions")
    for k, row in zip((*TEN, 4, 35), example["paths"], strict=True):
        if (
            row["node"] != str(k)
            or row["grid"].upper() != GRIDS[k]
            or row["carrier_hz"] != {4: 7850000, 35: 14670000}.get(k, 10000000)
            or row["transmitters"] != (["WWV", "WWVH"] if k in TEN else ["CHU"])
        ):
            raise ValueError("different path assumptions")
    if scores["primary_trigger"] != 925 or scores["traces_sha256"] != csv_hash:
        raise ValueError("wrong day, trigger or measurement digest")
    if len(data) != 1440 or any(
        row["start_utc"] != f"2021-10-28T{i // 60:02d}:{i % 60:02d}:00Z"
        for i, row in enumerate(data)
    ):
        raise ValueError("unexpected clock grid")
    labels = scores["labels"]["925"]
    if set(map(int, labels)) != {1, 2, 3, 4, 7, 8, 9, 10, 13, 14, 15, 29, 34, 35, 36}:
        raise ValueError("different station list")
    selected = set()
    for name, label in labels.items():
        key = f"node{name}_offset_hz"
        valid = [i for i in range(885, 966) if data[i][key]]
        base = [float(data[i][key]) for i in range(915, 925) if data[i][key]]
        pick = strong = None
        if len(valid) >= 65 and len(base) >= 8 and all(i in valid for i in range(925, 932)):
            pick = max(valid, key=lambda i: float(data[i][key]))
            strong = round((float(data[pick][key]) - median(base)) * 2e7) >= 10000000
        if (len(valid), pick, strong) != (label["support"], label["peak_minute"], label["strong"]):
            raise ValueError("peak or coverage mismatch")
        if strong:
            if (
                len(valid) != 81
                or pick != 927
                or any(float(data[i][key]) >= float(data[pick][key]) for i in valid if i != pick)
            ):
                raise ValueError("expected a unique supported maximum in the same minute")
            selected.add(int(name))
    if selected != set(GRIDS):
        raise ValueError("wrong path set")


def check_launch(record):
    def distance(a, b):
        return R * 2 * math.asin(np.linalg.norm(a - b) / 2)

    x, y = point(29, "WWV", 0.5), point(35, "CHU", 0.5)
    spans = [
        distance(vector(ANTENNAS[t]), vector(locate(GRIDS[k])))
        for k, t in [(29, "WWV"), (35, "CHU")]
    ]
    separation = distance(x, y)
    free = 0.1 * sum(spans) + 20
    lower = (separation - free) / 2
    if (
        abs(record["midpoints_km"] - separation) > 1e-4
        or abs(record["maximum_deduction_km"] - free) > 1e-4
        or not lower - 0.001 <= record["minimum_farther_radius_km"] <= lower
        or math.ceil(55650 + 60 - lower) != record["latest_launch_before_utc_s"]
    ):
        raise ValueError("incorrect source-time bound")


def validate():
    r = json.loads((EVIDENCE / "circles.json").read_bytes())
    example = json.loads((ROOT / "examples/rings.json").read_bytes())
    if r["source_score_sha256"] != digest(EVIDENCE / "flash-scores.json") or r[
        "spec_sha256"
    ] != digest(ROOT / "examples/rings.json"):
        raise ValueError("changed evidence input")
    if r["survey"]["assumptions"] != example:
        raise ValueError("inconsistent problem")
    with (EVIDENCE / "flash-measurements.csv").open() as f:
        data = list(csv.DictReader(f))
    check_inputs(
        example,
        json.loads((EVIDENCE / "flash-scores.json").read_bytes()),
        data,
        digest(EVIDENCE / "flash-measurements.csv"),
    )
    check_launch(r["launch_bound"])
    pair_tx = ("WWV", "WWVH")
    checked = 0
    exclusions = []
    full = [(k, "WWV") for k in TEN] + [(4, "CHU"), (35, "CHU")]
    for rec in r["nominal"]:
        conditions(rec, full, rec["half_span"])
        error = recalculate(rec)
        if rec["half_span"] == 0.131 and error >= 60:
            raise ValueError("nominal transition unverified")
        checked += 1
    if 0.131 not in [rec["half_span"] for rec in r["nominal"]]:
        raise ValueError("missing upper witness")
    conditions(r["wwv_only"], full[:6], 0.0)
    recalculate(r["wwv_only"])
    checked += 1
    for key, rec in r["without"].items():
        conditions(rec, [row for row in full if row[0] != int(key)], 0.1)
        recalculate(rec)
        checked += 1
    scenarios = r["four_paths"]
    for v, z in product(pair_tx, repeat=2):
        base = [(29, v), (34, z), (4, "CHU"), (35, "CHU")]
        full_both = base + [(node, tx) for node in (7, 8, 14, 36) for tx in pair_tx]
        doc = scenarios[v + "_" + z]
        tests = [(0.0, 70.0)]
        if (v, z) != ("WWV", "WWVH"):
            tests.extend(((0.1, 70.0), (0.13, 60.0)))
        else:
            for field, width, upper in (("possible", 0.08, 60), ("possible_spare", 0.1, 50)):
                conditions(doc[field], full_both, width)
                if recalculate(doc[field]) >= upper:
                    raise ValueError("unverified mixed-transmitter fit")
                checked += 1
        if v == "WWVH":
            tests.append((0.131, 60.0))
            conditions(doc["beyond"], base, 0.131)
            recalculate(doc["beyond"])
            checked += 1
        if (v, z) == ("WWV", "WWV"):
            conditions(doc["transition"], full_both, 0.131)
            if recalculate(doc["transition"]) >= 60:
                raise ValueError("unverified transition")
            checked += 1
        for tag, width in (("middle", 0), ("inner", 0.1), ("limit", 0.13)):
            conditions(doc[tag], base, width)
            recalculate(doc[tag])
            checked += 1
        conditions(doc["broad"], full_both, 0.25)
        if recalculate(doc["broad"]) >= 50:
            raise ValueError("unverified wide fit")
        checked += 1
        if (v, z) == ("WWV", "WWV"):
            tests.extend(((0, 114.9), (0.1, 73.3), (0.13, 60.25), (0.25, 6.05)))
        for width, criterion in tests:
            reject(base, width, criterion)
            exclusions.append(
                {"node29": v, "node34": z, "half_span": width, "exceeds_km": criterion}
            )
    outcomes = {}
    for rec in r["survey"]["assignments"]:
        choices = rec["transmitters"]
        assign = tuple(choices[str(k)] for k in TEN)
        if (
            assign in outcomes
            or any(name not in pair_tx for name in assign)
            or any(choices[str(k)] != "CHU" for k in (35, 4))
        ):
            raise ValueError("unexpected or duplicate transmitter assignment")
        expected = assign[TEN.index(29)] == "WWV" and assign[TEN.index(34)] == "WWVH"
        if rec["decision"] != ("fits" if expected else "excluded"):
            raise ValueError("identity rule fails")
        w = {
            "paths": [(k, choices[str(k)]) for k in (*TEN, 4, 35)],
            "half_span": 0.1,
            "witness": rec["witness"],
            "lower_km": rec["nominal_lower_km"],
            "upper_km": rec["nominal_upper_km"],
        }
        recalculate(w)
        checked += 1
        node = r["survey"]["tree"]
        while "observe" in node:
            node = node["if"][choices[node["observe"]]]
        if node["decision"] != rec["decision"]:
            raise ValueError("decision tree disagrees")
        outcomes[assign] = expected
    if (
        r["survey"]["counts"] != {"fits": 16, "excluded": 48}
        or r["survey"]["radial_allowance_km"] != 60
    ):
        raise ValueError("wrong verdict summary")
    if len(outcomes) != 64:
        raise ValueError("incomplete enumeration")
    return {
        "all_64_assignments_checked": True,
        "fits": sum(outcomes.values()),
        "witnesses_checked": checked,
        "lower_checks": exclusions,
    }


if __name__ == "__main__":
    write(EVIDENCE / "circle-check.json", validate())
