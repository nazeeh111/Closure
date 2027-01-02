"""Solve many-fault difference constraints by learning a finite family of inconsistent cycles.

A negative cycle is a necessary disjunction of omissions. Relax the
calibration problem to exactly these disjunctions, test their smallest
solutions against the original network and add falsifying cycles. Each
failed iteration permanently rules out the candidate that produced it.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import cache
from math import prod

from . import mesh, repair


def _cap():
    raise ValueError("search limit reached. No minimum or partial repair list asserted")


def _hitting(sets, *, state_limit, answer_limit):
    """All least-cardinality hitting sets. Each branch hits one particular remaining cycle."""
    if any(not s for s in sets):
        return None, []
    edges = sorted(sets, key=lambda s: (len(s), sorted(s)))
    universe = sorted({k for group in edges for k in group})
    cover = {k: sum(1 << i for i, s in enumerate(edges) if k in s) for k in universe}
    budget = state_limit

    def pivot(mask):
        nonlocal budget
        budget -= 1
        if budget < 0:
            _cap()
        # Pick a smallest set containing a frequently recurring link.
        lead = max(universe, key=lambda k: ((cover[k] & mask).bit_count(), k))
        options = mask & cover[lead]
        idx = (options & -options).bit_length() - 1
        return sorted(edges[idx], key=lambda k: (-(cover[k] & mask).bit_count(), k))

    def lower(mask):
        # Greedily take a family of disjoint constraints.
        n = 0
        while mask:
            s = edges[(mask & -mask).bit_length() - 1]
            for k in s:
                mask &= ~cover[k]
            n += 1
        return n

    @cache
    def optimum(mask):
        if not mask:
            return 0
        best = mask.bit_count() + 1
        for k in pivot(mask):
            remaining = mask & ~cover[k]
            if lower(remaining) + 1 < best:
                best = min(best, 1 + optimum(remaining))
        return best

    @cache
    def all_best(mask):
        if not mask:
            return ((),)
        choices = set()
        n = optimum(mask)
        for k in pivot(mask):
            child = mask & ~cover[k]
            if lower(child) >= n or optimum(child) + 1 != n:
                continue
            for selection in all_best(child):
                choices.add(tuple(sorted((k, *selection))))
                if len(choices) > answer_limit:
                    _cap()
        return tuple(sorted(choices))

    start = (1 << len(edges)) - 1
    try:
        return optimum(start), all_best(start)
    finally:
        optimum.cache_clear()
        all_best.cache_clear()


def diagnose(
    bounds, *, extra=0, groups=None, state_limit=250000, answer_limit=50000, round_limit=300
):
    """Return an exact family and the necessary cycles sufficient to verify optimality."""
    b = mesh._validate(bounds)
    if len(b) > 2000 or any(
        type(n) is not int or n <= 0 for n in (state_limit, answer_limit, round_limit)
    ):
        raise ValueError("positive search budgets and at most 2000 constraints required")
    unit, arcs = repair.packed(b, extra)
    eligible = {e.key for e in b if e.removable}
    # A single cause may affect several comparisons. Never drop trusted
    # edges via group membership.
    if groups is None:
        groups = {k: (k,) for k in eligible}
    if set(groups) != eligible:
        raise ValueError("list fault groups once for every removable comparison")
    if any(
        not isinstance(v, (tuple, list, set, frozenset))
        or not v
        or not all(isinstance(k, str) and k for k in v)
        for v in groups.values()
    ):
        raise ValueError("supply one or more group IDs per removable comparison")
    membership = {k: frozenset(v) for k, v in groups.items()}

    def touched(key, faults):
        return key in membership and not faults.isdisjoint(membership[key])

    conflicts = {}
    fits = {}
    for step in range(round_limit):
        least, solutions = _hitting(conflicts, state_limit=state_limit, answer_limit=answer_limit)
        if least is None:
            return {
                "minimum": None,
                "repairs": [],
                "conflicts": list(conflicts.values()),
                "blocked": True,
            }
        if least > 128:
            _cap()
        changed = False
        for omitted in solutions:
            if omitted in fits:
                continue
            removed = set(omitted)
            if changed and any(s.isdisjoint(removed) for s in conflicts):
                continue
            left = [e for e in arcs if not touched(e[3], removed)]
            conflict = False
            while True:
                values, cycle = mesh._check(left)
                if not cycle:
                    if not conflict:
                        fits[omitted] = {k: F(v, unit) for k, v in values.items()}
                    break
                conflict = True
                changed = True
                links = {k for k, s in cycle["walk"]}
                key = frozenset(v for label in links & eligible for v in membership[label])
                if not any(q <= key for q in conflicts):
                    conflicts = {s: z for s, z in conflicts.items() if not key < s}
                    conflicts[key] = {"walk": cycle["walk"], "weight": F(cycle["weight"], unit)}
                if not key:
                    break
                # Get further disjoint constraints in one graph pass.
                left = [e for e in left if not touched(e[3], key)]
            if changed and len(conflicts) > 400:
                _cap()
        if not changed:
            freq = Counter(k for s in solutions for k in s)
            first = solutions[0]
            return {
                "minimum": least,
                "repairs": [list(s) for s in solutions],
                "necessary": sorted(k for k, v in freq.items() if v == len(solutions)),
                "counts": dict(freq),
                "potential": fits[first],
                "conflicts": list(conflicts.values()),
                "rounds": step + 1,
                "blocked": False,
            }
    _cap()


def classes(groups):
    # If two reports are always consumed together, they are
    # interchangeable for the omission problem. No minimum repair
    # ever contains more than one of them.
    effects = defaultdict(set)
    for row, tags in groups.items():
        for label in tags:
            effects[label].add(row)
    aliases = defaultdict(list)
    for label, hits in effects.items():
        aliases[tuple(sorted(hits))].append(label)
    representatives = {min(names): sorted(names) for names in aliases.values()}
    fast = {k: [] for k in groups}
    for hits, names in aliases.items():
        for q in hits:
            fast[q].append(min(names))
    return fast, representatives


def compressed(bounds, groups, *, extra=0, **kwargs):
    reduced, rep = classes(groups)
    result = diagnose(bounds, groups=reduced, extra=extra, **kwargs)
    if result["blocked"]:
        return result
    weights = [prod(len(rep[k]) for k in keys) for keys in result["repairs"]]
    total = sum(weights)
    counts = Counter()
    for mask, multiplicity in zip(result["repairs"], weights, strict=True):
        for key in mask:
            for label in rep[key]:
                counts[label] += multiplicity // len(rep[key])
    result.update(
        equivalent=rep,
        multiplicity=weights,
        number=total,
        mandatory_ids=sorted(k for k, v in counts.items() if v == total),
        id_counts=dict(counts),
    )
    return result
