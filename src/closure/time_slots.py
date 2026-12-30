"""Which whole seconds are worth keeping, and how soon can we stop?

For a single pair, k selected differences can lose at most r = k-d to
a burst, where d is the required distance. Thus the difference r places
ahead must be at least the burst width away. The earliest feasible sequence
is componentwise minimal. Sweep starts and only the endpoints where a
pair's minimum cost drops. A disjoint packing of pairs certifies lower
bounds. Witnesses may do better than simply adding costs for overlapping
pairs. Never report optimality across a gap.
"""

from __future__ import annotations

from bisect import bisect_left
from datetime import datetime, timedelta

from . import time_window, timecode

# This cap affects only sparse optimization. The continuous solution and
# the calendar list remain available if there are too many constraints.
MAX_SUPPORTS = 96


def _options(v, start, d, fade):
    """Fewest differences for each distinct attainable finish of this pair."""
    pos = bisect_left(v, start)
    if not fade:
        return [v[pos : pos + d]] if pos + d <= len(v) else []
    options = []
    # First d and last d of any feasible selection suffice. A burst
    # either misses one group, or covers every middle point as well.
    for k in range(d + 1, min(len(v) - pos, d * 2) + 1):
        r = k - d
        chosen = []
        p = pos
        for j in range(k):
            if j >= r:
                p = bisect_left(v, chosen[j - r] + fade, p)
            if p >= len(v):
                break
            chosen.append(v[p])
            p += 1
        if len(chosen) == k and (not options or chosen[-1] < options[-1][-1]):
            options.append(chosen)
    return options


def _survivors(v, fade):
    left = most = 0
    for i, p in enumerate(v):
        while left <= i and p - v[left] >= fade:
            left += 1
        most = max(most, i + 1 - left)
    return len(v) - most


def _prune(witness, groups, d, fade):
    """Delete unneeded seconds without assuming a deletion order is optimal."""
    current = set(witness)
    for slot in sorted(witness, reverse=True):
        current.remove(slot)
        if any(_survivors([s for s in v if s in current], fade) < d for v in groups if slot in v):
            current.add(slot)
    return sorted(current)


def _components(groups):
    """Separate independent calendar questions before branching."""
    parts = []
    for v in groups:
        slots = set(v)
        merged = [v]
        keep = []
        for used, members in parts:
            if slots.isdisjoint(used):
                keep.append((used, members))
            else:
                slots.update(used)
                merged.extend(members)
        parts = [*keep, (slots, merged)]
    return [members for _, members in parts]


class _Limit(Exception):
    pass


def _component(members, d, fade, budget):
    """Exact cost versus deadline, for a component with overlapping supports.

    A burst can always be advanced to the first difference that it
    erases. The remaining differences are ordinary multicover constraints.
    Branch on one unresolved slot, taking every forced slot before branching.
    """
    if len(members) == 1:
        return lambda start: _options(members[0], start, d, fade)
    slots = sorted(set().union(*members))
    if len(slots) > 30:
        raise _Limit
    index = {s: 1 << i for i, s in enumerate(slots)}
    masks = {
        sum(index[s] for s in v if not cut <= s < cut + fade)
        for v in members
        for cut in (v if fade else [0])
    }
    rows = []
    for mask in sorted(masks, key=lambda z: (z.bit_count(), z)):
        if not any(row & mask == row for row in rows):
            rows.append(mask)
    priority = sorted(index.values(), key=lambda bit: -sum(bool(bit & row) for row in rows))
    memo = {}

    def solve(available):
        if available in memo:
            return memo[available]
        best, size = 0, 1 + available.bit_count()

        def visit(chosen, free):
            nonlocal best, size
            budget[0] -= 1
            if budget[0] < 0:
                raise _Limit
            cost = chosen.bit_count()
            if cost >= size:
                return
            forced = tight = packed = low = 0
            slack = len(slots) + 1
            for row in rows:
                need = d - (row & chosen).bit_count()
                if need <= 0:
                    continue
                mask = row & free
                spare = mask.bit_count() - need
                if spare < 0:
                    return
                if spare == 0:
                    forced |= mask
                if spare < slack:
                    slack, tight = spare, mask
                if not (packed & mask):
                    packed |= mask
                    low += need
                    if cost + low >= size:
                        return
            if not tight:
                best, size = chosen, cost
            elif forced:
                visit(chosen | forced, free ^ forced)
            else:
                bit = next(b for b in priority if b & tight)
                visit(chosen | bit, free ^ bit)
                if cost + low < size:
                    visit(chosen, free ^ bit)

        visit(0, available)
        memo[available] = best
        return best

    def options(start):
        # Every unreported trade-off must finish before the current
        # optimum finishes. A faster tie supersedes its predecessor.
        left = bisect_left(slots, start)
        limit = len(slots)
        out = []
        while left < limit:
            mask = solve((1 << limit) - (1 << left))
            if not mask:
                break
            v = [s for s in slots if index[s] & mask]
            if out and len(out[-1]) == len(v):
                out.pop()
            out.append(v)
            limit = mask.bit_length() - 1
        return out

    return options


def _exact(groups, d, fade, budget):
    parts = _components(groups)
    functions = [_component(g, d, fade, budget) for g in parts]
    plans = {}
    for start in sorted(set().union(*groups)):
        choices = [f(start) for f in functions]
        if not all(choices):
            break
        earliest = max(o[-1][-1] for o in choices)
        for end in sorted({v[-1] for o in choices for v in o if v[-1] >= earliest}):
            selected = sorted(s for o in choices for s in next(v for v in o if v[-1] <= end))
            duration = selected[-1] - selected[0] + 1
            if duration not in plans or (len(selected), selected) < (
                len(plans[duration]),
                plans[duration],
            ):
                plans[duration] = selected
    return plans


def _solve(groups, d, fade, *, nodes=30000):
    """Bound the required number of samples at every possible elapsed span."""
    groups = sorted(groups, key=lambda v: (len(v), v))
    used, packing = set(), []
    for i, v in enumerate(groups):
        if used.isdisjoint(v):
            packing.append(i)
            used.update(v)
    # If a component exceeds the exact search budget, pairwise
    # minima still give lower bounds and feasible unions give upper bounds.
    try:
        plans = _exact(groups, d, fade, [nodes])
        costs = {span: len(v) for span, v in plans.items()}
        method = "components"
    except _Limit:
        method = "packing"
        costs, plans = _bounded(groups, d, fade, packing)
    # At any span, permit every schedule of that length or shorter.
    lower, points = [], []
    for span in sorted(costs.keys() | plans.keys()):
        if span in costs and (not lower or costs[span] < lower[-1][1]):
            lower.append([span, costs[span]])
        if span in plans and (not points or len(plans[span]) < points[-1]["count"]):
            v = plans[span]
            points.append(
                {
                    "span": span,
                    "count": len(v),
                    "slots": v,
                    "lower_bound": lower[-1][1],
                }
            )
    exact = lower == [[q["span"], q["count"]] for q in points]
    return {
        "complete": exact,
        "method": method,
        "bounds": lower,
        "plans": points,
        "support_count": len(groups),
        "disjoint_count": len(packing),
    }


def _bounded(groups, d, fade, packing):
    disjoint = len(packing) == len(groups)
    costs = {}
    plans = {}
    for start in sorted(set().union(*groups)):
        options = [_options(v, start, d, fade) for v in groups]
        if not all(options):
            break  # Starting later can never help.
        earliest = max(o[-1][-1] for o in options)
        for end in sorted({v[-1] for o in options for v in o if v[-1] >= earliest}):
            choices = [next(v for v in o if v[-1] <= end) for o in options]
            bound = max(sum(len(choices[i]) for i in packing), max(map(len, choices)))
            span = end - start + 1
            costs[span] = min(costs.get(span, bound), bound)
            selected = sorted(set().union(*choices))
            if not disjoint and len(selected) > bound and len(selected) <= 128:
                selected = _prune(selected, groups, d, fade)
            duration = selected[-1] - selected[0] + 1
            if duration not in plans or (len(selected), selected) < (
                len(plans[duration]),
                plans[duration],
            ):
                plans[duration] = selected
    return costs, plans


def design(labels, *, step=1, minutes=4, fade=0, errors=0):
    """Return continuous and sparse designs on one known grid.

    'complete' refers only to the optimal span/count trade-off. Every
    returned schedule works, including when the lower bounds are loose.
    """
    groups = []

    def collect(v):
        if len(groups) <= MAX_SUPPORTS:
            groups.append(v)

    p = time_window.design(
        labels, step=step, minutes=minutes, fade=fade, errors=errors, _visit=collect
    )
    p["sparse"] = None
    if p["clip"] is None or len(groups) > MAX_SUPPORTS:
        return p
    result = _solve(groups, 2 * errors + 1, fade)
    if not result["plans"] or result["plans"][0]["span"] != p["clip"]["seconds"]:
        raise ArithmeticError("sparse and continuous minimum spans disagree")
    p["sparse"] = result
    return p


def signature(label, step, slots):
    """Air-order answers to a sparse follow-up, including calendar carries."""
    dt = datetime.fromisoformat(label)
    if not slots:
        raise ValueError("a schedule must select at least one second")
    words = {}
    for m in sorted({s // 60 for s in slots}):
        t = dt + timedelta(minutes=step + m)
        # Follow-up may extend just beyond 2099. January 1, 2100 and
        # January 1, 2000 have the same transmitted year and day bits.
        words[m] = timecode.word(t if t.year < 2100 else t.replace(year=2000))
    return "".join(words[s // 60][timecode.SECONDS.index(s % 60)] for s in slots)


def readback(labels, plan, index, answers):
    """Compare observed bits with every label. '?' denotes a marked erasure."""
    sparse = plan.get("sparse")
    if not sparse or type(index) is not int or not 0 <= index < len(sparse["plans"]):
        raise ValueError("choose an available sparse plan")
    slots = sparse["plans"][index]["slots"]
    if not isinstance(answers, str) or len(answers) != len(slots) or set(answers) - set("01?"):
        raise ValueError(f"supply exactly {len(slots)} answers in slot order using 0, 1 or ?")
    missing = [s for s, a in zip(slots, answers, strict=True) if a == "?"]
    loss = missing[-1] - missing[0] + 1 if missing else 0
    matches = []
    for label in labels:
        expected = signature(label, plan["step_minutes"], slots)
        changed = [
            s for s, a, b in zip(slots, answers, expected, strict=True) if a != "?" and a != b
        ]
        if len(changed) <= plan["wrong_bits"]:
            matches.append({"label": label, "disagreements": changed})
    return {
        "plan": index,
        "answers": answers,
        "slots": slots,
        "missing_span": loss,
        "within_fade": loss <= plan["erased_run_s"],
        "matches": matches,
    }
