"""Audit the automatic placement and all issued frequency tests without the solver."""

from __future__ import annotations

import json
import sys
from fractions import Fraction as F
from pathlib import Path

if __package__:
    from . import ray_check as rc
    from . import ray_observations as obs
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ray_check as rc
    import ray_observations as obs

ROOT = Path(__file__).resolve().parents[1]


def angles(data, raw=False):
    rows = []
    rc.require(
        data["samples"] == [[745403, 749453], [755528, 759578]]
        and data["rate"] == 20250
        and data["carrier_eighths"] == 143,
        "automatic windows",
    )
    rx = obs.source("target") if raw else None
    for entry in data["channels"]:
        k = entry["khz"]
        first, second = entry["first"], entry["second"]
        if rx:
            for window, r in zip(data["samples"], (first, second), strict=True):
                rc.require(obs.project(rx, window, 8000 * k + 143) == r, "new projection")
        a, b = first["amplitude"], second["amplitude"]
        g, h = max(first["guards"]), max(second["guards"])
        rc.require(a > 0 and b > 0 and a >= 3 * g and b >= 3 * h, "invalid coverage")
        t = second["phase_mdeg"] - first["phase_mdeg"]
        rows.append((k, a, b, g, h, rc.cosine(t), rc.cosine(t - 90000)))
    rc.require(tuple(v[0] for v in rows) == (-5, -4, -3, -2, 0, 2, 3, 4, 5), "frequency list")
    return rows


def certificate(record, tones, limit, kind, constraint=None):
    tree = record["cover"]
    options = record["multipliers"]
    indices = rc.indices(tree)
    rc.require(len(tree) == 2 and set(indices) <= set(range(len(options))), "missing matrix")
    leaves = 0
    for j, proposal in enumerate(options):
        if j not in indices:
            continue
        current = proposal.copy()
        mult = current.pop("constraint", 0)
        terms = rc.weights(tones, current, limit, kind)
        if mult:
            rc.require(constraint and mult * constraint[0] > 0 and 0 not in terms, "bad constraint")
            value = mult * rc.Q
            terms[0] = ((-value * constraint[1] ** 2) // 1, value, 0, 0)
        span = max(abs(r[0]) for r in tones)
        a = rc.control(terms, span)
        leaves += rc.leaves(tree[0], j, a)
        for table in a[2:]:
            for row in table:
                row[1::2] = [-x for x in row[1::2]]
        leaves += rc.leaves(tree[1], j, a)
    rc.require(leaves == len(indices), "missing rectangle")
    return leaves


def audit(raw=False, progress=False):
    packet = rc.read("evidence/path-automatic.json")
    all9 = packet["relative"]["measurement"]
    rows = angles(all9, raw)
    rc.require(all9 == packet["guard"]["measurement"], "mismatched channels")
    n = 0
    repairs = {}
    for kind, limit in (("relative", F(9, 100)), ("guard", F(1))):
        q = packet[kind]
        rc.require(q["allowance"] == limit * 10000 and q["basis"] == kind, "changed allowance")
        tests = q["comparison"]
        possible = []
        for k, result in zip(
            [None, *(r[0] for r in rows)], [tests["together"], *tests["omissions"]], strict=True
        ):
            rc.require(result.get("omit_khz") == k, "wrong omission")
            observed = [z for z in rows if z[0] != k]
            if result["status"] == "possible":
                rc.validate_fit(result["fit"], observed, limit, guards=kind == "guard")
                possible.append(k)
            else:
                rc.require(result["status"] == "excluded", "unverified exclusion")
                n += certificate(result["proof"], observed, limit, kind)
            if progress:
                print("PASS", kind, k, flush=True)
        repairs[kind] = possible
    rc.require(repairs == {"relative": [0], "guard": []}, "changed omissions")
    plan = packet["plan"]
    research = [x for x in all9["channels"] if abs(x["khz"]) in (2, 3, 4)]
    rc.require(plan["measurement"] == dict(all9, channels=research), "wrong forecast inputs")
    t = [r for r in rows if abs(r[0]) in (2, 3, 4)]
    tol = F(3, 40)
    rc.require(plan["basis"] == "relative" and plan["allowance"] == 750, "forecast allowance")
    design = plan["design"]
    rc.validate_fit(design["training"]["fit"], t, tol)
    rc.require(design["selected_khz"] == 0, "selection")
    a, b, c = design["choices"]
    for k, o in [(-5, a), (5, c)]:
        rc.require(o["khz"] == k and o["status"] == "unchanged_possible", "unproven alternative")
        rc.validate_fit(o["example"], t, tol)
        rc.require(
            F(37, 43) ** 2 < rc.magnitude(o["example"], k) < F(43, 37) ** 2, "equal amplitudes"
        )
    rc.require(b["khz"] == 0 and b["status"] == "bounded", "center interval")
    lo = F(*b["lower"]["ratio"])
    hi = F(*b["upper"]["ratio"])
    rc.require((lo, hi) == (F(214011, 100000), F(81889, 25000)), "new ratios")
    for key, sign, threshold in (("lower", 1, lo), ("upper", -1, hi)):
        n += certificate(b[key]["proof"], t, tol, "relative", constraint=(sign, threshold))
    center = all9["channels"][4]
    r = F(center["second"]["amplitude"], center["first"]["amplitude"])
    rc.require(1 < lo * 37 / 43 < hi * 43 / 37 < r, "carrier miss")
    rc.require(
        packet["score"]["status"] == "miss"
        and packet["score"]["observation"] == center
        and F(*packet["score"]["amplitude_ratio"]) == r,
        "score",
    )
    return {
        "schema": "closure-path-auto-check/1",
        "rectangles": n,
        "automatic_carrier_miss": True,
        "possible_single_omissions": repairs,
        "center_bounds": 2,
        "comparisons": 20,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", action="store_true")
    args = parser.parse_args()
    result = audit(raw=args.raw, progress=True)
    rc.require(result == rc.read("evidence/path-auto-check.json"), "summary changed")
    print(json.dumps(result, sort_keys=True))
