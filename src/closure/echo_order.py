"""Sharp multiplier sets with bounded channel drift and arbitrary bad echoes.

A file has rows (frequency, early gap, late gap). The residual y-g*x
equals an unknown instrument function of frequency, plus a bounded error.
The function has a bounded change per frequency unit and an arbitrary
offset. Retained observations must form an antichain. Units are caller
selected but must be consistent. See docs/echo-order.md.
"""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations


def exact(x):
    if type(x) not in (int, F):
        raise TypeError("use integers or exact fractions")
    return x


def _rows(data):
    rows = [tuple(exact(x) for x in v) for v in data]
    if not rows or len(rows) > 256 or any(len(v) != 3 for v in rows):
        raise ValueError("use 1 to 256 frequency, early, late triples")
    return rows


def _check(error, rate):
    if min(exact(error), exact(rate)) < 0:
        raise ValueError("error and allowed drift must be nonnegative")


class Matching:
    """Two copies of one strict order. Repair a maximum matching after edge deletions."""

    def __init__(self, n):
        self.n = n
        self.edges = [set() for _ in range(n)]
        self.left = [-1] * n
        self.right = [-1] * n
        self.size = 0
        self.known = True

    def add(self, i, j):
        self.edges[i].add(j)
        self.known = False

    def remove(self, i, j):
        self.edges[i].remove(j)
        if self.left[i] == j:
            self.left[i] = self.right[j] = -1
            self.size -= 1
            self.known = False

    def _augment(self, i, seen):
        for j in sorted(self.edges[i]):
            if j in seen:
                continue
            seen.add(j)
            v = self.right[j]
            if v < 0 or self._augment(v, seen):
                self.left[i], self.right[j] = j, i
                return True
        return False

    def maximum(self):
        if not self.known:
            # Start from the previous feasible matching. An additional
            # pass with no change certifies that no augmenting path exists.
            while True:
                old = self.size
                seen = set()
                for i in range(self.n):
                    if self.left[i] < 0 and self._augment(i, seen):
                        self.size += 1
                        seen.clear()
                if self.size == old:
                    break
            self.known = True
        return self.n - self.size

    def witness(self):
        """A feasible antichain and a matching-size chain partition."""
        target = self.maximum()
        start = [i for i, v in enumerate(self.left) if v < 0]
        reached = set(start)
        forbidden = set()
        while start:
            i = start.pop()
            for j in self.edges[i] - forbidden:
                forbidden.add(j)
                k = self.right[j]
                if k < 0:
                    raise ArithmeticError("unfinished matching")
                if k not in reached:
                    reached.add(k)
                    start.append(k)
        keep = sorted(reached - forbidden)
        chains = []
        for j, v in enumerate(self.right):
            if v >= 0:
                continue
            line = []
            while j >= 0:
                line.append(j)
                j = self.left[j]
            chains.append(line)
        if len(chains) != len(keep) or len(keep) != target:
            raise ArithmeticError("different chain and antichain sizes")
        return keep, chains


def _fixed(rows, g, error, rate):
    residual = [y - g * x for f, x, y in rows]
    graph = Matching(len(rows))
    for i, j in combinations(range(len(rows)), 2):
        margin = 2 * error + rate * abs(rows[i][0] - rows[j][0])
        delta = residual[j] - residual[i]
        if delta > margin:
            graph.add(i, j)
        elif delta < -margin:
            graph.add(j, i)
    return graph, residual


def explain(data, g, *, error, rate=0):
    """Exactly how many rows can fit one multiplier? Supply both witnesses."""
    rows = _rows(data)
    _check(error, rate)
    graph, r = _fixed(rows, exact(g), error, rate)
    keep, chains = graph.witness()
    bias = [min(r[j] + error + rate * abs(f - rows[j][0]) for j in keep) for f, x, y in rows]
    if any(abs(bias[j] - r[j]) > error for j in keep):
        raise ArithmeticError("invalid offset witness")
    return {"kept": keep, "bias": bias, "chains": chains, "maximum": len(keep)}


def _append(out, start, end):
    if out and start <= out[-1][1]:
        out[-1][1] = max(out[-1][1], end)
    else:
        out.append([start, end])


def intervals(data, required, *, error, rate=0, low=0, high=4):
    """All multipliers retaining at least required rows. Include isolated boundary points.

    At a root of a strict comparison its edge is absent. Delete ending
    edges before querying exact depth, then add the ones beginning there.
    If an open piece is feasible its endpoints are feasible too.
    """
    rows = _rows(data)
    _check(error, rate)
    if type(required) is not int or not 1 <= required <= len(rows) or exact(low) > exact(high):
        raise ValueError("invalid support requirement or multiplier interval")
    n = len(rows)
    graph, _ = _fixed(rows, low, error, rate)
    events = defaultdict(lambda: [[], []])
    events[low]
    events[high]
    for i, j in combinations(range(n), 2):
        a, x, y = rows[i]
        b, u, v = rows[j]
        if x == u:
            continue
        margin = 2 * error + rate * abs(a - b)
        # The directed edge i -> j is active when
        # (v-y)-g*(u-x) > margin.
        for s, t, delta, slope in ((i, j, v - y, u - x), (j, i, y - v, x - u)):
            root = F(delta - margin, slope)
            if low <= root <= high:
                if slope > 0 and root > low:
                    events[root][0].append((s, t))
                elif slope < 0 and root < high:
                    events[root][1].append((s, t))
    valid = []
    last = low
    ok = False
    for value, (ending, starting) in sorted(events.items()):
        if ok:
            _append(valid, last, value)
        for i, j in ending:
            graph.remove(i, j)
        at = graph.maximum() >= required
        if at:
            _append(valid, value, value)
        for i, j in starting:
            graph.add(i, j)
        ok = at and graph.maximum() >= required
        last = value
    return valid


def consensus(sets, required):
    """Closed union of multipliers supported by enough different files."""
    if type(required) is not int or not 1 <= required <= len(sets):
        raise ValueError("invalid number of files")
    events = defaultdict(lambda: [0, 0])
    for spans in sets:
        merged = []
        for a, b in sorted(spans):
            if exact(a) > exact(b):
                raise ValueError("inverted interval")
            _append(merged, a, b)
        for a, b in merged:
            events[a][0] += 1
            events[b][1] += 1
    count = 0
    out = []
    last = None
    for x, (start, end) in sorted(events.items()):
        if count >= required:
            _append(out, last, x)
        count += start
        if count >= required:
            _append(out, x, x)
        count -= end
        last = x
    return out


def _ranges(rows, g, frequency, early, error, rate, new_error):
    graph, residual = _fixed(rows, g, error, rate)
    support = []
    for (f, _x, _y), v in zip(rows, residual, strict=True):
        radius = error + rate * abs(f - frequency) + new_error
        center = v + g * early
        support.append((center - radius, center + radius))
    return graph, support


def replies(data, required, g, frequency, early, *, error, rate=0, new_error=None):
    """Complete feasible answer set for one trusted new point under a fixed hypothesis."""
    rows = _rows(data)
    _check(error, rate)
    new_error = error if new_error is None else exact(new_error)
    if new_error < 0 or type(required) is not int or not 1 <= required <= len(rows):
        raise ValueError("invalid new observation or support requirement")
    base, segments = _ranges(rows, exact(g), exact(frequency), exact(early), error, rate, new_error)
    if base.maximum() < required:
        return []
    # Intersect candidate-specific acceptance intervals of each possible
    # retained subset. Only the interval endpoints can change membership.
    events = defaultdict(lambda: [[], []])
    for i, (a, b) in enumerate(segments):
        events[a][0].append(i)
        events[b][1].append(i)
    alive = set()
    out = []

    def check():
        if len(alive) < required:
            return False
        if len(alive) == len(rows):
            return True
        graph = Matching(len(rows))
        for k in alive:
            for j in base.edges[k] & alive:
                graph.add(k, j)
        return graph.maximum() - (len(rows) - len(alive)) >= required

    last = None
    ok = False
    for key, (added, lost) in sorted(events.items()):
        if ok:
            _append(out, last, key)
        alive.update(added)
        at = check()
        if at:
            _append(out, key, key)
        alive.difference_update(lost)
        ok = at and check()
        last = key
    return out
