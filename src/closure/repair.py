"""Identify all smallest repairs of a radio calibration network.

Signed, rational difference constraints. A failing cycle has to lose at
least one of its removable measurements, even if every other measurement
is changed. Branch on those IDs and return either every minimum repair or
an explicit search limit. Quantify which additional *trusted* difference
could distinguish the surviving models.
"""

from __future__ import annotations

from fractions import Fraction as F
from itertools import combinations
from math import lcm

from . import mesh


def packed(bounds, extra):
    """Lift the interval endpoints to one common integer grid without changing them."""
    q = mesh._arcs(mesh._validate(bounds), extra)
    unit = lcm(*(F(e[2]).denominator for e in q))
    return unit, [(i, j, int(c * unit), key, s, 0) for i, j, c, key, s, _ in q]


def _component_paths(arcs):
    nodes = sorted({a for a, b, *_ in arcs})
    return {a: mesh._dist(arcs, a)[0] for a in nodes}


def search(bounds, *, extra=0, limit=2, max_cases=4096):
    """Iterative deepening with explicit proofs. Never return a partial optimum."""
    if (
        type(limit) is not int
        or not 0 <= limit <= 12
        or type(max_cases) is not int
        or max_cases < 1
    ):
        raise ValueError("use a repair depth from 0 to 12 and a positive case limit")
    b = mesh._validate(bounds)
    unit, arcs = packed(b, extra)
    eligible = {e.key for e in b if e.removable}
    proofs = {}
    front = {()}
    conflicts = []
    for depth in range(limit + 1):
        if len(front) + len(proofs) > max_cases:
            raise ValueError("exact case budget exceeded. No minimum repair asserted")
        answers = []
        next_front = set()
        for omitted in sorted(front):
            taken = set(omitted)
            remaining = [e for e in arcs if e[3] not in taken]
            values, cycle = mesh._check(remaining)
            if cycle is None:
                answers.append(
                    {
                        "removed": list(omitted),
                        "potential": {k: F(v, unit) for k, v in values.items()},
                    }
                )
            else:
                conflicts.append(
                    {
                        "removed": list(omitted),
                        "walk": cycle["walk"],
                        "weight": F(cycle["weight"], unit),
                    }
                )
                if depth < limit:
                    for key, _ in cycle["walk"]:
                        if key in eligible:
                            next_front.add(tuple(sorted((*omitted, key))))
                            if len(next_front) + len(proofs) > max_cases:
                                raise ValueError(
                                    "exact case budget exceeded. No minimum repair asserted"
                                )
            proofs[omitted] = True
        if answers:
            forced = set(answers[0]["removed"])
            for ans in answers:
                forced.intersection_update(ans["removed"])
            return {
                "minimum": depth,
                "necessary": sorted(forced),
                "answers": answers,
                "conflicts": conflicts,
            }
        if not next_front:
            break
        front = next_front
    return {"minimum": None, "ruled_out_through": limit, "answers": [], "conflicts": conflicts}


def discriminate(bounds, repairs, *, extra=0, candidates=None):
    """Maximize the smallest distance between any two predicted intervals.

    A pair is guaranteed diagnostic with independent target error e exactly
    when the minimum gap is strictly greater than 2e. Report also which
    pairs of explanations can be distinguished when this fails.
    """
    b = mesh._validate(bounds)
    unit, arcs = packed(b, extra)
    answers = repairs["answers"]
    if len(answers) < 2:
        raise ValueError("two or more feasible explanations required")
    if len(answers) > 100:
        raise ValueError("use a smaller set of explanations for exhaustive separation")
    nodes = sorted({u for u, v, *_ in arcs})
    if candidates is None:
        candidates = list(combinations(nodes, 2))
    matrices = []
    for ans in answers:
        trimmed = [e for e in arcs if e[3] not in ans["removed"]]
        if mesh._check(trimmed)[1]:
            raise ValueError("a proposed repair does not restore consistency")
        matrices.append(_component_paths(trimmed))
    options = []
    for left, right in candidates:
        if left == right or left not in nodes or right not in nodes:
            raise ValueError("choose two different receiver nodes")
        values = []
        for ds in matrices:
            values.append(
                (-ds[right][left], ds[left][right]) if left in ds and right in ds[left] else None
            )
        gaps = []
        for v, w in combinations(values, 2):
            if v is None or w is None:
                gaps.append(0)
            else:
                gaps.append(max(0, v[0] - w[1], w[0] - v[1]))
        smallest = min(gaps)
        options.append(
            {
                "nodes": [left, right],
                "separated": sum(z > 0 for z in gaps),
                "gap": F(smallest, unit),
                "error_supremum": F(smallest, 2 * unit),
                "intervals": [[F(x, unit) for x in v] if v else [None, None] for v in values],
            }
        )
    options.sort(key=lambda x: (-x["gap"], -x["separated"], x["nodes"]))
    if not options:
        raise ValueError("empty candidate list")
    lead = options[0]
    return {
        "checked": len(options),
        "any_separation": sum(v["separated"] > 0 for v in options),
        "full_separation": sum(v["gap"] > 0 for v in options),
        "best": [v for v in options if lead["gap"] > 0 and v["gap"] == lead["gap"]],
        "options": options,
    }


def minimize(bounds):
    """Fast exact common error from simple negative cycles, keeping an assignment."""
    b = mesh._validate(bounds)
    extra = 0
    limiting = None
    by_id = {e.key: e for e in b}
    while True:
        unit, arcs = packed(b, extra)
        values, cycle = mesh._check(arcs)
        if cycle is None:
            return {
                "extra": extra,
                "values": {k: F(v, unit) for k, v in values.items()},
                "limiting": limiting,
            }
        scale = sum(by_id[name].scale for name, s in cycle["walk"])
        weight = F(cycle["weight"], unit) - extra * scale
        limiting = {"walk": cycle["walk"], "weight": weight, "scale": scale}
        if not scale:
            return {"extra": None, "values": None, "limiting": limiting}
        extra = F(-weight, scale)


def transfer(key, low, high, donor, reply, ratio, *, minutes=None):
    """Remove an arbitrary per-comparison frequency-proportional nuisance.

    low and high name receivers in the direction subtrahend to minuend.
    Bounds are in hertz. With minutes supplied minimize a donor-frequency
    drift rate per receiver under a half-hertz rounding allowance.
    """
    d, y, s = map(mesh.exact, (donor, reply, ratio))
    if s <= 0 or s == 1:
        raise ValueError("use distinct positive reference frequencies")
    denom = abs(1 - s)
    center = F(y - s * d, 1 - s)
    spread = F(1 + s, denom)
    if minutes is None:
        return mesh.Band(key, low, high, center, 0, 2 * spread)
    if mesh.exact(minutes) < 0:
        raise ValueError("elapsed minutes must be nonnegative")
    return mesh.Band(key, low, high, center, spread, F(2 * s * minutes, denom))
