"""Certificates for undoing a winner or confirming one by closing gaps.

The lower bound credits an adversary for every incident comparison, even when
the same edge is credited twice. The upper bound always names an attainable
set of rows. Equality is a certificate of the smallest possible intervention.
"""

from __future__ import annotations

from fractions import Fraction as F
from itertools import combinations

from . import matched_orders, order_analysis


def _ordered(items):
    return sorted(items, key=lambda pair: (-pair[0], pair[1]))


def _prefix(gains, margin, *, strict=False):
    """Fewest independent gains needed. Ties count only when erasing a lead."""
    total = F(0)
    if margin < 0 or (not strict and not margin):
        return []
    chosen = []
    for gain, i in _ordered(gains):
        if gain <= 0:
            break
        total += gain
        chosen.append(i)
        if total > margin or (not strict and total == margin):
            return chosen
    return None


def recovery(lo, hi, advice):
    """Minimum possible number of *favorable* exact responses to secure A or B."""
    benefits = [(v, i) for v, group, name, i, p in advice if name == "recover"]
    return [
        None if (choice := _prefix(benefits, target, strict=True)) is None else len(choice)
        for target in (-lo, hi)
    ]


def _rank_loss(group, chosen, side):
    """Reoptimize all missing ranks in an affected stratum, including tied dates."""
    idx, a, b, y, q = group
    if chosen.isdisjoint(idx):
        return 0
    released = [None if j in chosen else v for j, v in zip(idx, y, strict=True)]
    changed = (
        matched_orders.analyze(a, b, released, q["matched"], design=False)
        if "matched" in q
        else order_analysis.analyze(a, b, released)
    )["limits"][side]
    return (1 - 2 * side) * (q["limits"][side] - changed)


def _rank_choice(groups, best, lower, gains, side, margin):
    """Try a fixed deletion order, then exhaust small schedules by cardinality."""
    size = sum(len(g[0]) for g in groups)
    ordered = [row for v, row in _ordered(gains)]

    def reaches(rows):
        chosen = set(rows)
        return sum(_rank_loss(g, chosen, side) for g in groups) >= margin

    # Feasibility is monotone along any fixed ordering. A failed prefix says
    # nothing about other sets of the same size.
    left, right = lower, len(best)
    while left < right:
        middle = (left + right) // 2
        proposal = ordered[:middle]
        if reaches(proposal):
            best = proposal
            right = middle
        else:
            left = middle + 1
    if size <= 10:
        for k in range(lower, len(best)):
            for subset in combinations(ordered, k):
                if reaches(subset):
                    return k, list(subset)
        lower = len(best)
    return lower, best


def breakdown(groups, lo, hi, *, rank, shared):
    """Smallest number of arbitrary labels capable of removing a guaranteed win.

    Return bounds if no proof of equality is available. One set of corrections
    must be used throughout, while the preexisting missing responses remain free.
    """
    if lo <= 0 <= hi:
        return None
    side = 0 if lo > 0 else 1
    direction = 1 - 2 * side
    margin = lo if not side else -hi
    credits = []
    gains = []
    constructive = []
    independent = []
    for idx, a, b, _y, q in groups:
        best = []
        for i, left, right in q["replacements"]:
            cost = abs(a[i] - b[i])
            actual = direction * (q["limits"][side] - (left, right)[side])
            if rank:
                cap = q["incident"][i][side]
            else:
                # Validate several edits at one common extremizing calibration.
                r = q["outcomes"][side][i]
                loss = cost + direction * (abs(b[i] - r) - abs(a[i] - r))
                constructive.append((loss, idx[i]))
                cap = 2 * cost if shared else actual
            if not 0 <= actual <= cap:
                raise ArithmeticError("inconsistent single-record certificate")
            gains.append((actual, idx[i]))
            credits.append((cap, idx[i]))
            best.append((actual, idx[i]))
        if best:
            independent.append(_ordered(best)[0])
    necessary = _prefix(credits, margin)
    if not necessary:
        raise ArithmeticError("no attainable upper bound on error effects")
    lower = len(necessary)
    best = _prefix(independent, margin)
    if best is None or len(best) > 1:
        lower = max(lower, 2)
    if not rank:
        fixed = _prefix(constructive, margin)
        if fixed is None:
            raise ArithmeticError("unable to construct a loss of the absolute-error lead")
        if best is None or len(fixed) < len(best):
            best = fixed
    if best is None:
        best = [index for _, index in _ordered(gains)]
    if rank and lower < len(best):
        lower, best = _rank_choice(groups, best, lower, gains, side, margin)
    if lower > len(best):
        raise ArithmeticError("certificate contradicts feasible set")
    return {"minimum": lower, "sufficient": len(best), "rows": best}
