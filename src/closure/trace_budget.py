"""Adversarial sensitivity of the direction test to missing and wrong labels.

Hold the earlier Doppler signs, scheduled days and all issue decisions
fixed. Unknown directions may be absent or have either sign. A reversal
of a recorded nonzero direction costs one. Recompute persistence and the
within-day order after filling gaps. No independence assumption.
"""

from __future__ import annotations

from itertools import product

from .trace_forecast import DAILY

SHIFTS = (-12, -8, -4, 4, 8, 12)


def series(rows):
    if len(rows) % DAILY or any(i != r["slot"] for i, r in enumerate(rows)):
        raise ValueError("use complete days in slot order")
    return [
        (
            r["slot"],
            (r["sign"] or {}).get("direction", 0),
            (r["sign"] or {}).get("vote", 0),
            r["truth"] or 0,
        )
        for r in rows
        if r["slot"] % DAILY != DAILY - 1
    ]


def _history(items, budget, orientation):
    """Minimum integer margin over adjacent pairs, with one witness for each budget."""
    # Scores are in twentieths of a point. A correct sign earns 20,
    # a control tie 10, and the required five-point margin costs 1.
    # Paths contain only changed labels. The prior value resets at midnight.
    states = {(0, 0): (0, ())}
    for slot, prediction, _, observed in items:
        updated = {}
        for (count, prior), (value, path) in states.items():
            history = orientation * prior if slot % DAILY else 0
            for y in (observed, -observed) if observed else (0, 1, -1):
                used = count + int(bool(observed) and observed != y)
                if used > budget:
                    continue
                add = 10 * y * (prediction - history) - 1 if prediction and y else 0
                key = (used, y)
                candidate = value + add, path + (((slot, y),) if y != observed else ())
                if key not in updated or candidate < updated[key]:
                    updated[key] = candidate
        states = updated
    return [min(v for (j, _), v in states.items() if j <= k) for k in range(budget + 1)]


def _rotations(items, limit=16):
    """All matched calendars, no sign assignments needed. Return the independent worst margins."""
    days = sorted({j // DAILY for j, *_ in items})
    out = [0] * len(SHIFTS)
    calendars = []
    for day in days:
        issued = [r for r in items if r[1] and r[0] // DAILY == day]
        gaps = [r[0] for r in issued if not r[-1]]
        if len(gaps) > limit:
            raise ValueError("too many free slots on one day to enumerate")
        calendars.append(1 << len(gaps))
        minimum = [None] * len(SHIFTS)
        for choice in product((False, True), repeat=len(gaps)):
            omit = {n for n, skip in zip(gaps, choice, strict=True) if skip}
            active = [r for r in issued if r[0] not in omit]
            for index, lag in enumerate(SHIFTS):
                cost = sum(
                    10 * (p - active[(j + lag) % len(active)][1]) * (y or -p) - 1
                    for j, (_, p, _, y) in enumerate(active)
                )
                if minimum[index] is None or cost < minimum[index]:
                    minimum[index] = cost
        out = [u + v for u, v in zip(out, minimum, strict=True)]
    return out, calendars


def altered_scores(items, changes):
    """Rebuild one complete challenge. An omitted gap can still affect later persistence."""
    data = [(j, p, v, changes.get(j, t)) for j, p, v, t in items]
    full = {j: y for j, _, _, y in data}
    valid = [r for r in data if r[1] and r[3]]
    n = len(valid)
    history = sum(1 + full.get(j - 1, 0) * y for j, _, _, y in valid)
    constant = 2 * max(sum(t == q for *_, t in valid) for q in (-1, 1))
    vote = sum(1 + v * y for _, _, v, y in valid)
    hits = sum(t == p for _, p, _, t in valid)
    shifted = []
    for lag in SHIFTS:
        total = 0
        for day in sorted({j // DAILY for j, *_ in valid}):
            sequence = [r for r in valid if r[0] // DAILY == day]
            total += sum(
                sequence[(i + lag) % len(sequence)][1] == v[3] for i, v in enumerate(sequence)
            )
        shifted.append(total)
    control = max(history, 2 * n - history, constant, vote, sum(sorted(shifted)[2:4]))
    return {
        "n": n,
        "hits": hits,
        "previous_half": history,
        "constant_half": constant,
        "vote_half": vote,
        "shifted": shifted,
        "strongest_half": control,
        "margin": 10 * (2 * hits - control) - n,
    }


def stability(rows, *, budget=4):
    if type(budget) is not int or not 0 <= budget <= 30:
        raise ValueError("use zero to thirty sign reversals")
    items = series(rows)
    issued = [v for v in items if v[1]]
    counts = [
        sum(bool(y) and j // DAILY == d for j, _, _, y in issued) for d in range(len(rows) // DAILY)
    ]
    if sum(counts) < 100 or sum(c >= 24 for c in counts) < 2:
        raise ValueError("insufficient measured support")
    persistence = _history(items, budget, 1)
    reversal = _history(items, budget, -1)
    rotations, cal = _rotations(items)
    # An unfavorable sign of an unknown is never better than omitting
    # it for these margins. A known reversal costs at most 40 ticks.
    simple = {
        name: sum(10 * (p - (k or v)) * (y or -p) - 1 for _, p, v, y in issued)
        for name, k in [("vote", 0), ("up", 1), ("down", -1)]
    }
    floor = sum(p == y for _, p, _, y in issued)
    bounds = []
    first = None
    for k in range(budget + 1):
        row = {
            "changes": k,
            "accuracy": 20 * (floor - k) - 12 * len(issued),
            **{name: v - 40 * k for name, v in simple.items()},
            "rotations": [r - 40 * k for r in rotations],
            "repeat": persistence[k][0],
            "reverse": reversal[k][0],
        }
        row["certified"] = (
            min(
                row["accuracy"],
                row["vote"],
                row["up"],
                row["down"],
                row["repeat"],
                row["reverse"],
                *row["rotations"],
            )
            >= 0
        )
        bounds.append(row)
        if first is None and min(row["repeat"], row["reverse"]) < 0:
            _, path = min(persistence[k], reversal[k])
            changes = dict(path)
            check = altered_scores(items, changes)
            if check["margin"] >= 0:
                raise ValueError("invalid witness")
            first = {
                "budget": k,
                "changed": [[j, y] for j, y in path],
                "flips": [j for j, _, _, y in items if y and j in changes],
                "outcome": check,
            }
    return {
        "issued": len(issued),
        "recorded": sum(counts),
        "calendar_counts": cal,
        "bounds": bounds,
        "first_history_failure": first,
    }
