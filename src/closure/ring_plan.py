"""Optimal next transmitter identification for an explicitly coincident feature."""

from __future__ import annotations

import math
import re
from collections import Counter
from copy import deepcopy
from functools import cache
from itertools import product

from .geometry import BEACONS, CARRIERS, Site
from .inputs import utc
from .rings import fit

# NIST WWVH primary 10 MHz antenna, https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwvh
TX = {**BEACONS, "WWVH": Site(21 + 59 / 60 + 18.2 / 3600, -(159 + 45 / 60 + 51.3 / 3600))}
FREQUENCIES = {**CARRIERS, "WWVH": (10e6,)}


def decision_tree(names, assignments, verdicts):
    """Minimax number of perfect individual identifications, then uniform average.

    If some leaves are undecided this separates the three labels only. We
    cannot make the physical models distinguishable by acquiring more IDs.
    """
    if not assignments or len(assignments) != len(verdicts):
        raise ValueError("need a verdict per assignment")

    # First minimize the worst number of questions. Under that single
    # global budget a shallower subtree can use its spare depth to improve
    # mean cost. Accumulate integer total depths to resolve ties exactly.
    @cache
    def solve(rows, budget):
        labels = {verdicts[i] for i in rows}
        if len(labels) == 1:
            return 0, {"decision": labels.pop(), "worst": 0, "mean": 0.0, "scenarios": len(rows)}
        if budget == 0:
            return None
        choices = []
        for j, name in enumerate(names):
            options = sorted({assignments[i][j] for i in rows})
            if len(options) < 2:
                continue
            children = {}
            total = len(rows)
            for value in options:
                group = tuple(i for i in rows if assignments[i][j] == value)
                result = solve(group, budget - 1)
                if result is None:
                    break
                cost, children[value] = result
                total += cost
            else:
                choices.append(
                    (
                        total,
                        {
                            "observe": name,
                            "worst": 1 + max(c["worst"] for c in children.values()),
                            "mean": total / len(rows),
                            "scenarios": len(rows),
                            "if": children,
                        },
                    )
                )
        if not choices:
            return None
        score = min(c for c, _ in choices)
        tied = [v for c, v in choices if c == score]
        return score, {**tied[0], "equally_good_first": [v["observe"] for v in tied]}

    for budget in range(len(names) + 1):
        solution = solve(tuple(range(len(assignments))), budget)
        if solution is not None:
            return solution[1]
    raise ValueError("inconsistent repeated assignment")


def _number(x, lo, hi):
    if type(x) not in (float, int) or not math.isfinite(x) or not lo <= x <= hi:
        raise ValueError(f"expected a number in [{lo}, {hi}]")
    return float(x)


def parse(doc):
    keys = {"paths", "coincident_utc", "half_span", "fastest_m_s", "timing_s", "position_km"}
    if type(doc) is not dict or set(doc) != keys:
        raise ValueError("wrong ring experiment fields")
    utc(doc["coincident_utc"])
    width = _number(doc["half_span"], 0, 0.5)
    speed = _number(doc["fastest_m_s"], 10, 5000)
    timing = _number(doc["timing_s"], 0, 86400)
    position = _number(doc["position_km"], 0, 2000)
    if type(doc["paths"]) is not list or not 2 <= len(doc["paths"]) <= 32:
        raise ValueError("use 2 to 32 paths")
    names = []
    sites = []
    variants = []
    for row in doc["paths"]:
        if type(row) is not dict or set(row) != {"node", "grid", "carrier_hz", "transmitters"}:
            raise ValueError("invalid path fields")
        label = row["node"]
        if (
            type(label) is not str
            or not re.fullmatch(r"[a-zA-Z0-9_-]{1,24}", label)
            or label in names
        ):
            raise ValueError("need unique path identifiers")
        names.append(label)
        sites.append(Site.grid(row["grid"]))
        options = row["transmitters"]
        if (
            type(options) is not list
            or not 1 <= len(options) <= 2
            or not all(
                type(k) is str and k in TX and row["carrier_hz"] in FREQUENCIES[k] for k in options
            )
            or len(set(options)) != len(options)
        ):
            raise ValueError("unsupported transmitter or carrier")
        variants.append(tuple(options))
    if math.prod(map(len, variants)) > 64:
        raise ValueError("use up to 64 discrete transmitter assignments")
    return names, sites, variants, width, speed, timing, position


def plan(doc, *, tolerance_km=0.2):
    names, sites, variants, width, speed, timing, position = parse(doc)
    threshold = timing * speed / 1000
    possibilities = []
    assignments = list(product(*variants))
    for assignment in assignments:
        paths = [(TX[name], receiver) for name, receiver in zip(assignment, sites, strict=True)]
        result = fit(paths, width, tolerance_km=tolerance_km)
        lower = max(0, result["lower_km"] - position)
        upper = result["upper_km"] + position
        verdict = (
            "excluded" if lower > threshold else ("fits" if upper <= threshold else "unresolved")
        )
        possibilities.append(
            {
                "transmitters": dict(zip(names, assignment, strict=True)),
                "decision": verdict,
                "nominal_lower_km": result["lower_km"],
                "nominal_upper_km": result["upper_km"],
                "witness": result["witness"],
            }
        )
    verdicts = [p["decision"] for p in possibilities]
    return {
        "schema": "closure-rings/1",
        "assumptions": deepcopy(doc),
        "radial_allowance_km": threshold,
        "counts": dict(Counter(verdicts)),
        "tree": decision_tree(names, assignments, verdicts),
        "all_classified": "unresolved" not in verdicts,
        "assignments": possibilities,
    }
