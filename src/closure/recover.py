"""Which paired measurement can still change a comparison?

Every comparison has a signed prediction and a signed competing feature.
The count of unresolved observations needed for a verdict is expressed as
five overlapping thresholds. The cost policy is exact for the stated
independent planning weights. Verdicts and minimum certificates use no
probabilities. See docs/season-method.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from itertools import product

# Class indices 0 to 3 represent (-,-), (-,+), (+,-), (+,+).
# A set bit means a point contributes toward that threshold.
SETS = (15, 12, 3, 6, 9)
LABELS = ("score", "earlier", "later", "control", "inverse")
MEMBER = tuple(tuple(int(bool(mask & (1 << j))) for mask in SETS) for j in range(4))


@dataclass(frozen=True)
class Pair:
    key: str
    call: int
    control: int
    seen: int | None
    cost: int

    def __post_init__(self):
        if not isinstance(self.key, str) or not self.key:
            raise ValueError("each comparison needs a name")
        if any(type(v) is not int or v not in (-1, 1) for v in (self.call, self.control)):
            raise ValueError("predictions and controls must choose a side")
        if self.seen is not None and (type(self.seen) is not int or self.seen not in (-1, 0, 1)):
            raise ValueError("invalid outcome")
        if type(self.cost) is not int or not 1 <= self.cost <= 10**8:
            raise ValueError("use integer costs from 1 to 100000000")

    @property
    def group(self):
        return 2 * int(self.call > 0) + int(self.control > 0)


def requirements(rows, minimum=55, lead=3):
    """Unit is a half point. Membership is fixed before any outcomes are read."""
    if not rows or len({row.key for row in rows}) != len(rows):
        raise ValueError("use a nonempty schedule with distinct IDs")
    if any(type(k) is not int or not 0 <= k <= 100 for k in (minimum, lead)):
        raise ValueError("minimum and lead must be integer percentages from 0 to 100")
    n = len(rows)
    margin = (n * lead + 99) // 100
    need = [(2 * n * minimum + 99) // 100, margin, margin, 1, 1]
    groups = [[] for _ in range(4)]
    for p in rows:
        if p.seen is None:
            groups[p.group].append(p)
        earned = 0 if p.seen is None else 1 + p.call * p.seen
        for k, m in enumerate(MEMBER[p.group]):
            if m:
                need[k] += int(k != 0) - earned
    return tuple(tuple(sorted(g, key=lambda p: (p.cost, p.key))) for g in groups), tuple(
        max(0, x) for x in need
    )


def _capacity(left, mask):
    return 2 * sum(v for j, v in enumerate(left) if mask & (1 << j))


def reduce_goals(left, need):
    """Remove individually implied goals. Never remove the last of a tied pair."""
    goals = list(need)
    if any(v > _capacity(left, mask) for v, mask in zip(need, SETS, strict=True)):
        return None
    for i, a in enumerate(SETS):
        if not goals[i]:
            continue
        for j, b in enumerate(SETS):
            if i != j and goals[j] - _capacity(left, b & ~a) >= goals[i]:
                goals[i] = 0
                break
    return tuple(goals)


def _take(goals, j, reply):
    return tuple(max(0, n - m * reply) for n, m in zip(goals, MEMBER[j], strict=True))


def _show(f):
    return [f.numerator, f.denominator]


def _state(goals):
    return "fail" if goals is None else ("open" if any(goals) else "pass")


def _pivots(left, goals):
    if not goals:
        return ()
    return tuple(
        j
        for j, t in enumerate(left)
        if t and any(x and y for x, y in zip(goals, MEMBER[j], strict=True))
    )


def certificates(groups, need):
    """Least recovery cost that could settle either verdict under favorable replies."""
    n = tuple(map(len, groups))
    best = {"pass": None, "fail": None}
    costs = []
    for bucket in groups:
        costs.append([0])
        for p in bucket:
            costs[-1].append(costs[-1][-1] + p.cost)
    for counts in product(*(range(v + 1) for v in n)):
        hits = tuple(
            2 * sum(x * m for x, m in zip(counts, column, strict=True))
            for column in zip(*MEMBER, strict=True)
        )
        ok = all(x >= goal for x, goal in zip(hits, need, strict=True))
        tag = "pass" if ok else "fail"
        sizes = counts if ok else tuple(t - u for t, u in zip(n, counts, strict=True))
        candidate = (sum(s[k] for k, s in zip(sizes, costs, strict=True)), sum(sizes), sizes)
        if best[tag] is None or candidate < best[tag]:
            best[tag] = candidate
    return {
        tag: None
        if v is None
        else {
            "cost": v[0],
            "pairs": [p.key for g, t in zip(groups, v[2], strict=True) for p in g[:t]],
        }
        for tag, v in best.items()
    }


def design(rows, *, minimum=55, lead=3, weights=(1, 0, 1), max_states=180000):
    """Optimal expected total cost with common miss, tie and hit weights.

    Within each interchangeable group query the cheapest remaining item
    first. Scaling values at depth k by sum(weights)**k keeps comparisons
    exact without accumulating float error.
    """
    if (
        len(weights) != 3
        or any(type(v) is not int or v < 0 or v > 1000 for v in weights)
        or not sum(weights)
    ):
        raise ValueError("use three integer planning weights from 0 to 1000 with positive sum")
    groups, need = requirements(rows, minimum, lead)
    original = tuple(map(len, groups))
    k = sum(original)
    if k > 40:
        raise ValueError("use up to 40 pending comparisons for exact recovery design")
    goals = reduce_goals(original, need)
    dist = [(i, w) for i, w in enumerate(weights) if w]
    powers = [sum(weights) ** i for i in range(k + 1)]

    def head(left, j):
        return groups[j][-left[j]]

    @cache
    def simplify(left, goal):
        return reduce_goals(left, goal)

    def choices(left, goal):
        m = sum(left)
        for j in _pivots(left, goal):
            p = head(left, j)
            remaining = list(left)
            remaining[j] -= 1
            rem = tuple(remaining)
            a = g = p.cost * powers[m]
            for reply, w in dist:
                q = simplify(rem, _take(goal, j, reply))
                b, h, _, _ = value(rem, q)
                a += w * b
                g += w * h
            yield j, a, g

    @cache
    def value(left, goal):
        if goal is None or not any(goal):
            return 0, 0, None, None
        if value.cache_info().misses > max_states:
            raise ValueError("schedule exceeds exact policy capacity. Use fewer pending pairs")
        options = list(choices(left, goal))

        def first(i):
            p = head(left, i[0])
            return p.cost, p.key

        j, a, _ = min(options, key=lambda row: (row[1], first(row)))
        h, _, g = min(options, key=first)
        return a, g, j, h

    try:
        a, g, j, h = value(original, goals)
        branches = {}
        if j is not None:
            for points, _ in dist:
                left = list(original)
                left[j] -= 1
                rem = tuple(left)
                child = reduce_goals(rem, _take(goals, j, points))
                b, _, index, _ = value(rem, child)
                branches[("miss", "tie", "hit")[points]] = {
                    "verdict": _state(child),
                    "expected": _show(Fraction(b, powers[k - 1])),
                    "next": None if index is None else head(rem, index).key,
                }
        costs = (
            []
            if j is None
            else [
                {
                    "group": i,
                    "next": head(original, i).key,
                    "expected": _show(Fraction(c, powers[k])),
                }
                for i, c, _ in choices(original, goals)
            ]
        )
    finally:
        value.cache_clear()
        simplify.cache_clear()
    active = _pivots(original, goals)
    return {
        "verdict": _state(goals),
        "total": len(rows),
        "pending": k,
        "minimum": minimum,
        "lead": lead,
        "weights": list(weights),
        "needed_half_points": dict(zip(LABELS, need, strict=True)),
        "reduced": None
        if goals is None
        else {label: v for label, v in zip(LABELS, goals, strict=True) if v},
        "groups": [[p.key for p in bucket] for bucket in groups],
        "unneeded": [p.key for i, b in enumerate(groups) if i not in active for p in b],
        "cost_if_all": sum(p.cost for b in groups for p in b),
        "certificates": certificates(groups, need),
        "first": None if j is None else head(original, j).key,
        "greedy_first": None if h is None else head(original, h).key,
        "first_choices": costs,
        "expected": _show(Fraction(a, powers[k])),
        "greedy_expected": _show(Fraction(g, powers[k])),
        "branches": branches,
    }
