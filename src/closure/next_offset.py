"""Rank a direct calibration across many explanations without assuming any prior."""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations
from math import lcm

from . import mesh, repair


def survivors(intervals, weights):
    """Most explanations surviving any answer. Closed endpoints count twice on contact."""
    events = defaultdict(lambda: [0, 0])
    baseline = 0
    for interval, w in zip(intervals, weights, strict=True):
        if interval is None:
            baseline += w
        else:
            a, b = interval
            if a > b:
                raise ValueError("invalid predicted interval")
            events[a][0] += w
            events[b][1] += w
    count = most = baseline
    witness = None
    for x, (opening, closing) in sorted(events.items()):
        count += opening
        if count > most:
            most = count
            witness = x
        count -= closing
    return most, witness


def choices(bounds, family, *, extra=0, error=0, candidates=None):
    """Minimize the number of repairs still compatible in the worst case.

    Count concrete omissions and distinct comparison patterns separately.
    Equal weight here is cardinality, not an assertion of equal probability.
    """
    if mesh.exact(error) < 0 or family.get("blocked") or not family["repairs"]:
        raise ValueError("supply a nonnegative check error and a feasible repair family")
    b = mesh._validate(bounds)
    unit, arcs = repair.packed(b, extra)
    nodes = sorted({u for u, v, *_ in arcs})
    if candidates is None:
        candidates = list(combinations(nodes, 2))
    if not candidates or any(x == y or x not in nodes or y not in nodes for x, y in candidates):
        raise ValueError("a measurement must link two distinct known radios")
    checked = family["groups"]
    by_id = defaultdict(set)
    for row, s in checked.items():
        for key in s:
            by_id[key].add(row)
    configurations = defaultdict(int)
    for repair_ids, copies in zip(family["repairs"], family["multiplicity"], strict=True):
        active = frozenset().union(*(by_id[k] for k in repair_ids))
        configurations[active] += copies
    scale = lcm(unit, F(error).denominator)
    pad = int(error * scale)
    factor = scale // unit
    if len(candidates) * len(configurations) > 2000000:
        raise ValueError("use fewer candidate checks")
    spans = [[] for _ in candidates]
    for ignored in configurations:
        graph = [e for e in arcs if e[3] not in ignored]
        if mesh._check(graph)[1] is not None:
            raise ValueError("claimed repair leaves a contradiction")
        paths = repair._component_paths(graph)
        for k, (a, c) in enumerate(candidates):
            spans[k].append(
                (-paths[c][a] * factor - pad, paths[a][c] * factor + pad)
                if c in paths.get(a, {})
                else None
            )
    output = {"error": error, "checked": len(candidates)}
    for name, weights in [
        ("concrete", list(configurations.values())),
        ("patterns", [1] * len(configurations)),
    ]:
        n = sum(weights)
        best = []
        fixed = 0
        maxgain = -1
        informative = 0
        for (a, c), ranges in zip(candidates, spans, strict=True):
            remains, x = survivors(ranges, weights)
            gain = n - remains
            informative += gain > 0
            if all(item and item[0] > 0 for item in ranges) or all(
                item and item[1] < 0 for item in ranges
            ):
                fixed += 1
            if gain > maxgain:
                maxgain = gain
                best = []
            if gain == maxgain and gain > 0:
                best.append(
                    {"minus": a, "plus": c, "most_ambiguous": None if x is None else F(x, scale)}
                )
        output[name] = {
            "total": n,
            "guaranteed_exclusions": maxgain,
            "best": best,
            "informative": informative,
            "one_sign": fixed,
        }
    return output
