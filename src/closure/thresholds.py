"""Exact tolerance at every omission budget and a proof that no other choice does better."""

from __future__ import annotations

from . import repair


def frontier(bounds, depth, *, limit=4096):
    """All budgets through depth. Branch on a limiting cycle only.

    Any strict improvement must remove a member of the current cycle.
    This suffices to determine the least radius, not every tied omission.
    """
    if type(depth) is not int or not 0 <= depth <= 12 or type(limit) is not int or limit < 1:
        raise ValueError("use a depth from 0 to 12 and a positive search limit")
    edges = list(bounds)
    allowed = {e.key for e in edges if e.removable}
    seen = set()
    best = []
    proof = []
    todo = {()}
    winner = None
    for k in range(depth + 1):
        following = set()
        for skipped in sorted(todo):
            if len(seen) >= limit:
                raise ValueError("search limit reached before certifying the requested budgets")
            seen.add(skipped)
            fit = repair.minimize([edge for edge in edges if edge.key not in skipped])
            e = fit["extra"]
            proof.append({"omitted": list(skipped), "bound": e, "cycle": fit["limiting"]})
            if e is not None and (winner is None or e < winner["extra"]):
                winner = {"extra": e, "omitted": list(skipped), "values": fit["values"]}
            if fit["limiting"] and k < depth:
                for name, _ in fit["limiting"]["walk"]:
                    if name in allowed:
                        following.add(tuple(sorted((*skipped, name))))
        best.append(winner)
        todo = following
    return {"profile": best, "proof": proof}
