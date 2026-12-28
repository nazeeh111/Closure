"""Robust phase-array design when one proposed receiver may fail."""

from __future__ import annotations

import math

from .aliases import joint_design


def tradeoff(rows, size):
    """Compute the upper envelope of the affine payoffs by exact pairwise line cuts.

    Require every proper one-deletion subset to have been rescored. The weakest
    alternatives and their error covariance can change when a site is missing.
    """
    if size not in (2, 3):
        raise ValueError("loss analysis needs two or three planned additions")
    by_set = {tuple(sorted(row["sites"])): row for row in rows}
    trials = []
    for ids, row in sorted(by_set.items()):
        if len(ids) != size:
            continue
        losses = []
        for failed in ids:
            subset = tuple(v for v in ids if v != failed)
            if subset not in by_set:
                raise ValueError("missing subset score")
            remaining = by_set[subset]
            losses.append(
                {
                    "offline": failed,
                    "margin": remaining["worst_alias_sigma"],
                    "binding_pair": remaining["binding_pair"],
                }
            )
        after = min(x["margin"] for x in losses)
        nominal = row["worst_alias_sigma"]
        if nominal + 1e-8 < after:
            raise ValueError("nominal margin fell when adding a site")
        trials.append(
            {"sites": list(ids), "all_working": nominal, "one_offline": after, "losses": losses}
        )

    # Dominated pairs of scores can never strictly win for any weight in (0,1).
    pareto = []
    peak = -math.inf
    for x in sorted(trials, key=lambda z: (-z["all_working"], -z["one_offline"], z["sites"])):
        if x["one_offline"] > peak:
            peak = x["one_offline"]
            pareto.append(x)
    intervals = []
    # The tied boundary belongs to both neighbouring designs. Suppress point-only ties.
    for row in pareto:
        a = row["all_working"]
        b = row["one_offline"] - a
        lo, hi = 0.0, 1.0
        for other in pareto:
            p = other["all_working"]
            delta = b - (other["one_offline"] - p)
            if delta > 0:
                lo = max(lo, (p - a) / delta)
            elif delta < 0:
                hi = min(hi, (p - a) / delta)
            elif p > a:
                hi = -1.0
        if hi > lo:
            intervals.append({"from": lo, "to": hi, **row})
    return {"size": size, "tested": len(trials), "pareto": pareto, "envelope": intervals}


def robust_design(obj, *, sites=3):
    """Conditional lower bound with exactly the named number of working candidates.

    The only failure considered is the loss of at most one *new* receiver.
    An unstated cost or availability equals one, as in design().
    """
    if sites not in (2, 3):
        raise ValueError("loss analysis needs two or three planned additions")
    eligible = {k: c for k, c in obj["candidates"].items() if c.get("availability", 1) != 0}
    if len(eligible) < sites:
        raise ValueError("not enough available sites")
    if len({c.get("cost", 1.0) for c in eligible.values()}) != 1:
        raise ValueError("compare equal-cost additions for this fixed-size design")
    table = joint_design({**obj, "candidates": eligible}, max_sites=sites, all_sets=True)
    if not table:
        raise ValueError("no distinct phase windings to compare")
    return tradeoff(table, sites)
