"""Sharp, gauge-free intervals for a missing radio report.

A constraint bounds a potential difference. An arbitrary common shift of
the potentials changes nothing observable. A receiver is a positive node
and a burst has the negative of the transmitted frequency as its potential.
Clocks can be linked explicitly across the times at which they were used.
All public calculations use integers or fractions. No numerical LP tolerance.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F


def exact(v):
    if isinstance(v, bool) or not isinstance(v, (int, F)):
        raise TypeError("use integer or rational bounds")
    return v


@dataclass(frozen=True)
class Band:
    """|potential[end] - potential[start] - value| <= error + extra * scale."""

    key: str
    start: str
    end: str
    value: int | F
    error: int | F
    scale: int | F = 1
    removable: bool = True

    def __post_init__(self):
        if (
            not all(isinstance(x, str) and x for x in (self.key, self.start, self.end))
            or self.start == self.end
        ):
            raise ValueError("use a label and distinct endpoints for every bound")
        exact(self.value)
        if exact(self.error) < 0 or exact(self.scale) < 0 or type(self.removable) is not bool:
            raise ValueError("nonnegative tolerances and a boolean removal flag required")

    def arcs(self, extra):
        t = self.error + extra * self.scale
        return (
            (self.start, self.end, self.value + t, self.key, 1, self.scale),
            (self.end, self.start, -self.value + t, self.key, -1, self.scale),
        )


@dataclass(frozen=True)
class Query:
    """A trusted additional reading with its own independent error bound."""

    start: str
    end: str
    error: int | F = 0

    def __post_init__(self):
        if (
            not all(isinstance(x, str) and x for x in (self.start, self.end))
            or self.start == self.end
            or exact(self.error) < 0
        ):
            raise ValueError("distinct endpoints and a nonnegative error required")


def _validate(bounds):
    b = tuple(bounds)
    if len({e.key for e in b}) != len(b):
        raise ValueError("duplicate observation ID")
    return b


def _arcs(bounds, extra):
    if exact(extra) < 0:
        raise ValueError("nonnegative extra tolerance required")
    return [a for e in bounds for a in e.arcs(extra)]


def _check(arcs):
    """Bellman-Ford from a common zero source, with a directed cycle on failure."""
    potentials = {v: 0 for edge in arcs for v in edge[:2]}
    parents = {}
    n = len(potentials)
    for _ in range(n):
        changed = None
        for edge in arcs:
            a, b, w = edge[:3]
            if potentials[b] > potentials[a] + w:
                potentials[b] = potentials[a] + w
                parents[b] = edge
                changed = b
        if changed is None:
            return potentials, None
    if not n:
        return {}, None
    node = changed
    for _ in range(n):
        node = parents[node][0]
    start = node
    conflict = []
    while True:
        edge = parents[node]
        conflict.append(edge)
        node = edge[0]
        if node == start:
            break
    weight = sum(a[2] for a in conflict)
    if weight >= 0:
        raise ArithmeticError("invalid cycle certificate")
    conflict.reverse()
    return None, {
        "walk": [[q[3], q[4]] for q in conflict],
        "weight": weight,
        "scale": sum(q[5] for q in conflict),
    }


def diagnose(bounds, extra=0):
    """Return one simultaneous assignment or a signed contradiction."""
    values, cycle = _check(_arcs(_validate(bounds), extra))
    return {"extra": extra, "values": values, "conflict": cycle}


def minimum(bounds):
    """Smallest common inflation. A zero-scale contradiction forbids any value."""
    b = _validate(bounds)
    extra = 0
    critical = None
    while True:
        values, cycle = _check(_arcs(b, extra))
        if cycle is None:
            return {"extra": extra, "values": values, "limiting": critical}
        violation = cycle["weight"] - cycle["scale"] * extra
        critical = dict(cycle, weight=violation)
        if not cycle["scale"]:
            return {"extra": None, "values": None, "limiting": critical}
        # Each strictly larger lower bound comes from a simple directed cycle.
        extra = F(-violation, cycle["scale"])


def _dist(arcs, start):
    """Potential upper differences from one endpoint, only on a feasible graph."""
    dist = {start: 0}
    parents = {}
    for _ in range(len(arcs) // 2 + 1):
        changed = False
        for edge in arcs:
            a, b, w = edge[:3]
            if a in dist and (b not in dist or dist[b] > dist[a] + w):
                dist[b] = dist[a] + w
                parents[b] = edge
                changed = True
        if not changed:
            return dist, parents
    raise ArithmeticError("contradiction in a feasible component")


def _walk(parents, node):
    walk = []
    while node in parents:
        edge = parents[node]
        walk.append([edge[3], edge[4]])
        node = edge[0]
        if len(walk) > len(parents):
            raise ArithmeticError("parent cycle")
    return walk[::-1]


def _interval(arcs, q, witness):
    """None for either endpoint means unbounded. The caller has checked feasibility."""
    upper, up_tree = _dist(arcs, q.start)
    if q.end not in upper:
        return {"range": [None, None]}
    reverse, low_tree = _dist(arcs, q.end)
    limits = [-reverse[q.start] - q.error, upper[q.end] + q.error]
    if limits[0] > limits[1]:
        raise ArithmeticError("empty interval on a feasible graph")
    out = {"range": limits}
    if witness:
        out.update(
            {
                "low_walk": _walk(low_tree, q.start),
                "high_walk": _walk(up_tree, q.end),
                "low_values": reverse,
                "high_values": upper,
            }
        )
    return out


def merge(intervals):
    """Union of closed real intervals, keeping any genuine holes."""
    if any(lo is None or hi is None for lo, hi in intervals):
        return [[None, None]]
    out = []
    for l, h in sorted(intervals):
        if out and out[-1][1] >= l:
            out[-1][1] = max(out[-1][1], h)
        else:
            out.append([l, h])
    return out


def _cases(bounds, extra, allow, *, q=None):
    if type(allow) is not int or allow not in (0, 1):
        raise ValueError("allow zero or one faulty reading")
    arcs = _arcs(bounds, extra)
    _, conflict = _check(arcs)
    eligible = {e.key for e in bounds if e.removable}
    scenarios = []
    if conflict:
        eligible &= {k for k, sign in conflict["walk"]}
    else:
        scenarios.append((None, arcs))
        if q is not None and allow:
            # Removing a constraint off both certifying paths cannot
            # expand either endpoint. This shortcut is only for one query.
            result = _interval(arcs, q, True)
            eligible &= {
                k for label in ("low_walk", "high_walk") for k, sign in result.get(label, [])
            }
    if allow:
        for key in sorted(eligible):
            trimmed = [a for a in arcs if a[3] != key]
            if conflict is None or _check(trimmed)[1] is None:
                scenarios.append((key, trimmed))
    return scenarios, conflict


def predict(bounds, query, *, allow=0, extra=0, witness=True):
    """Every attainable report after up to one arbitrary observation failure.

    When the untrimmed model is feasible, only deletions on critical paths
    are needed for the union. Retained branches need not name every deletion.
    """
    b = _validate(bounds)
    cases, conflict = _cases(b, extra, allow, q=query)
    branches = [{"removed": k, **_interval(arcs, query, witness)} for k, arcs in cases]
    return {
        "allowed": merge([row["range"] for row in branches]),
        "branches": branches,
        "conflict": conflict,
    }


def _lines(dist, u, v, candidate, slack):
    # Upper bounds on v-u after adding a measured candidate x. The only
    # slopes possible are -1, 0 and 1 since a shortest simple path can use
    # the new edge at most once.
    out = []
    if v in dist[u]:
        out.append((0, dist[u][v] + slack))
    for d, a, b in ((1, candidate.start, candidate.end), (-1, candidate.end, candidate.start)):
        if a in dist[u] and v in dist[b]:
            out.append((d, dist[u][a] + candidate.error + dist[b][v] + slack))
    return out


def _widest(lines, lo, hi):
    """Maximum of a lower envelope of lines on a closed interval or the real line."""
    if not lines:
        return None, None
    c = {}
    for slope, offset in lines:
        c[slope] = min(c.get(slope, offset), offset)
    if hi is None and min(c) > 0 or lo is None and max(c) < 0:
        return None, None
    points = {x for x in (0, lo, hi) if x is not None}
    for m, a in c.items():
        for n, b in c.items():
            if n > m:
                points.add(F(a - b, n - m))
    return max(
        (min(a + m * x for m, a in c.items()), x)
        for x in points
        if (lo is None or x >= lo) and (hi is None or x <= hi)
    )


def _profiles(cases, target, candidate):
    branches = []
    for k, arcs in cases:
        d = {
            z: _dist(arcs, z)[0] for z in {target.start, target.end, candidate.start, candidate.end}
        }
        s, e = candidate.start, candidate.end
        if e in d[s]:
            a, b = -d[e][s] - candidate.error, d[s][e] + candidate.error
        else:
            a = b = None
        high = _lines(d, target.start, target.end, candidate, target.error)
        low = _lines(d, target.end, target.start, candidate, target.error)
        branches.append((k, a, b, high, low))
    return branches


def worst_after(cases, target, candidate):
    """Largest remaining diameter over every possible response and fault location."""
    best = None
    profiles = _profiles(cases, target, candidate)
    for u, a, b, high, _ in profiles:
        for l, c, d, _, low in profiles:
            lo = max((v for v in (a, c) if v is not None), default=None)
            hi = min((v for v in (b, d) if v is not None), default=None)
            if lo is not None and hi is not None and hi < lo:
                continue
            gap, x = _widest([(m + n, y + z) for m, y in high for n, z in low], lo, hi)
            if gap is None:
                return {"width": None, "answer": None, "removed_high": u, "removed_low": l}
            if best is None or gap > best["width"]:
                best = {"width": gap, "answer": x, "removed_high": u, "removed_low": l}
    if best is None or best["width"] < 0:
        raise ArithmeticError("invalid response range")
    return best


def design(bounds, target, candidates, *, allow=0, extra=0):
    """Choose a trusted measurement minimizing the worst remaining target diameter."""
    b = _validate(bounds)
    cases, conflict = _cases(b, extra, allow)
    if not cases:
        raise ValueError("no consistent model. Inspect contradictions before planning")
    if not candidates:
        raise ValueError("at least one possible extra reading is required")
    intervals = merge([_interval(arcs, target, False)["range"] for _, arcs in cases])
    old = None if intervals[0][0] is None else intervals[-1][1] - intervals[0][0]
    costs = {k: worst_after(cases, target, q) for k, q in candidates.items()}
    least = min((s["width"] for s in costs.values() if s["width"] is not None), default=None)
    if least is not None and old is not None and least > old:
        raise ArithmeticError("conditioning enlarged an interval")
    gain = least is not None and (old is None or least < old)
    return {
        "width": old,
        "candidates": costs,
        "recommended": sorted(k for k, s in costs.items() if s["width"] == least) if gain else [],
        "conflict": conflict,
    }
