"""After reveal. Count paired changes and determine the exact closure error on every failed slot."""

from __future__ import annotations

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations

from closure import mesh

from . import burst_check, data


def analyze(target, answer, visible):
    edges = sorted({**visible, target: answer}.items())
    # Internal labels never appear in outputs. Number them afresh per slot.
    tx = {v: f"t{n}" for n, v in enumerate(sorted({i for (i, j), y in edges}))}
    rx = {v: f"r{n}" for n, v in enumerate(sorted({j for (i, j), y in edges}))}
    bands = [mesh.Band(str(k), tx[a], rx[b], y, 0) for k, ((a, b), y) in enumerate(edges)]
    q = mesh.minimum(bands)
    d = q["extra"]
    if d <= F(1, 2):
        raise ValueError("independent interval conflict not reproduced")
    # Largest absolute four-term residual, divided by four, is a lower
    # bound even if a longer cycle is limiting. Check attainment here.
    raw = dict(edges)
    maximum = 0
    for a, b in combinations(tx, 2):
        values = [raw[a, r] - raw[b, r] for r in rx if (a, r) in raw and (b, r) in raw]
        if values:
            maximum = max(maximum, max(values) - min(values))
    if maximum != d * 4:
        raise ValueError("a longer cycle determines the minimum")
    repairs = []
    for j in range(len(bands)):
        if mesh.diagnose([b for i, b in enumerate(bands) if i != j], F(1, 2))["conflict"] is None:
            repairs.append(j)
    return {
        "reports": len(bands),
        "receivers": len(rx),
        "transmitters": len(tx),
        "gap_hz": maximum,
        "least_error_hz": [d.numerator, d.denominator],
        "possible_single_faults": len(repairs),
        "held_might_explain": any(edges[j][0] == target for j in repairs),
    }


def robust_support(counts):
    """Fix the issued predictions. Which groups of target labels could erase the pooled lead?"""
    n = sum(counts.values())
    if n <= 0:
        return None
    accum = 0
    for i, value in enumerate(sorted(counts.values(), reverse=True)):
        accum += value
        if accum >= n:
            return {
                "net_hits": n,
                "fewest_target_labels": i + 1,
                "margin_before": n - accum + value,
                "margin_after": n - accum,
                "weakest_after_one": n - max(counts.values()),
            }
    raise ArithmeticError("missing support")


def study():
    exceptions = []
    groups = defaultdict(Counter)
    net = defaultdict(Counter)
    pops = defaultdict(Counter)
    for j, _t, target, y, visible, p in burst_check.events():
        mode = p["stratum"]
        if mode == "loop" and (p["low"] is None or not p["low"] <= y <= p["high"]):
            item = analyze(target, y, visible)
            if item["held_might_explain"] != (p["low"] is not None):
                raise ValueError("contradiction survives deleting the target")
            exceptions.append(
                {
                    "forecast_row": j + 1,
                    "day": p["day"],
                    "paths": p["paths"],
                    "point_error_hz": abs(p["loop"] - y),
                    "visible_conflict": p["low"] is None,
                    **item,
                }
            )
        calls = (
            ["loop", "fresh", "last", "static", "newest"]
            if mode == "loop"
            else ["fresh", "last", "static", "newest"]
        )
        methods = [(mode + "_" + a + "_" + b, a, b) for a, b in combinations(calls, 2)]
        if p["match_peers"]:
            methods.append((mode + "_matched", "updated", "frozen"))
        for key, a, b in methods:
            left, right = abs(p[a] - y) <= 1, abs(p[b] - y) <= 1
            groups[key][
                "both" if left and right else "first" if left else "second" if right else "neither"
            ] += 1
            net[key][target[1]] += int(left) - int(right)
            pops[key][target[1]] += 1
    pairs = {
        k: {
            "counts": dict(v),
            "receivers": len(net[k]),
            "receiver_net_signs": {
                "positive": sum(x > 0 for x in net[k].values()),
                "negative": sum(x < 0 for x in net[k].values()),
                "equal": sum(x == 0 for x in net[k].values()),
            },
            "largest_receiver": max(pops[k].values()),
            "support": robust_support(net[k]),
        }
        for k, v in groups.items()
    }
    return {"schema": "closure-burst-details/1", "exceptions": exceptions, "paired": pairs}


if __name__ == "__main__":
    report = study()
    data.write(data.EVIDENCE / "burst-details.json", report)
    print(report["paired"]["history_matched"])
    print(
        [
            (r["forecast_row"], r["gap_hz"], r["possible_single_faults"])
            for r in report["exceptions"]
        ]
    )
