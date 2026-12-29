"""Exact forecast contrasts on a fixed undirected graph of matched pairs.

Give each missing outcome a single location among the measured values. A
directed preference edge costs twice its absolute weight if the two locations
are reversed. Zero-cost locations propagate in topological order. If they run
out, a path identifies a small set of payments of which at least one is
necessary. Best-first search explores these payments in increasing total cost.
See docs/matched-orders.md for the proof and limitations.
"""

from __future__ import annotations

from heapq import heappop, heappush
from itertools import accumulate

from .order_analysis import sign


def _minimum(losses, incoming, limit):
    """Return minimum loss, attaining locations, and number of tested states.

    Each allowance pays for a vertex to choose any location whose unary loss
    is at most that amount. Each waived edge pays its entire inversion cost.
    The charge to fix one recovered vertex was folded into losses upstream.
    """
    count = len(losses)
    initial = tuple(min(row) for row in losses)
    queue = [(sum(initial), 0, initial, frozenset())]
    seen = {(initial, frozenset())}
    visits = 0
    while queue:
        total, _, allowance, waived = heappop(queue)
        visits += 1
        placed = []
        chain = []
        for v, row in enumerate(losses):
            floor = 0
            parent = None
            for u, bit, cost in incoming[v]:
                if bit not in waived and placed[u] > floor:
                    floor = placed[u]
                    parent = (u, bit, cost)
            cut = floor
            while cut < len(row) and row[cut] > allowance[v]:
                cut += 1
            chain.append((floor, cut, parent))
            if cut == len(row):
                break
            placed.append(cut)
        if len(placed) == count:
            return total, placed, visits
        # The selected chain alone already forces its last gap out of range.
        # Any feasible extension either takes an earlier gap somewhere on it
        # or inverts a chain edge. Empty intervals produce no vertex branch.
        v = len(placed)
        while True:
            start, stop, parent = chain[v]
            if start < stop:
                pay = min(losses[v][start:stop])
                other = allowance[:v] + (pay,) + allowance[v + 1 :]
                key = other, waived
                if key not in seen:
                    seen.add(key)
                    heappush(queue, (total + pay - allowance[v], len(seen), other, waived))
            if parent is None:
                break
            v, bit, cost = parent
            key = allowance, waived | {bit}
            if key not in seen:
                seen.add(key)
                heappush(queue, (total + cost, len(seen), *key))
        if len(seen) > limit:
            raise ValueError(
                f"matched ordering search exceeded {limit} states in one subproblem. "
                "Increase max_states if memory permits. No approximate result was used."
            )
    raise ArithmeticError("no order found despite unrestricted real observations")


def _condition(losses, incoming, fixed, gap, limit):
    # Insert the reply as an extra fixed point. Edges incident on it now
    # cost only one free variable. The same gap can always accommodate both.
    adjusted = losses.copy()
    adjusted[fixed] = [losses[fixed][gap]]
    edges = incoming.copy()
    edges[fixed] = []
    for i, _, cost in incoming[fixed]:
        adjusted[i] = [v + cost * (k > gap) for k, v in enumerate(losses[i])]
    for i in range(fixed + 1, len(losses)):
        for j, _, cost in incoming[i]:
            if j == fixed:
                adjusted[i] = [v + cost * (k < gap) for k, v in enumerate(losses[i])]
                edges[i] = [e for e in incoming[i] if e[0] != fixed]
                break
    return _minimum(adjusted, edges, limit)


def _side(a, b, neighbors, part, anchors, y, direction, limit, design):
    # In each open gap this order makes all preferences point forward.
    order = sorted(part, key=lambda i: (a[i], -b[i], i), reverse=direction < 0)
    where = {i: k for k, i in enumerate(order)}
    levels = {v: k for k, v in enumerate(anchors)}
    losses = []
    incoming = []
    ideal = edges = 0
    for i in order:
        steps = [0] * len(anchors)
        previous = []
        for j, w in neighbors[i].items():
            w *= direction
            if y[j] is not None:
                steps[levels[y[j]]] += w
            elif w > 0:
                previous.append((where[j], edges, 2 * w))
                edges += 1
                ideal += w
        incoming.append(sorted(previous))
        curve = list(accumulate((2 * d for d in steps), initial=-sum(steps)))
        best = max(curve)
        ideal += best
        losses.append([best - d for d in curve])
    paid, gaps, visits = _minimum(losses, incoming, limit)
    optimum = ideal - paid
    conditional = {}
    if design:
        for k, i in enumerate(order):
            row = []
            for h in range(len(anchors) + 1):
                if gaps[k] == h:
                    row.append(optimum)
                else:
                    cost, _, used = _condition(losses, incoming, k, h, limit)
                    visits += used
                    row.append(ideal - cost)
            conditional[i] = row
    return optimum, list(zip(order, gaps, strict=True)), conditional, paid, visits


def _components(missing, neighbors):
    unseen = set(missing)
    for i in missing:
        if i not in unseen:
            continue
        unseen.remove(i)
        part = [i]
        for j in part:
            for k in neighbors[j]:
                if k in unseen:
                    unseen.remove(k)
                    part.append(k)
        yield part


def analyze(a, b, y, pairs, *, design=True, max_states=100_000):
    """Score two forecasts using only the supplied unordered index pairs.

    Columns are integer order encodings. None denotes an unknown response.
    Score totals, bounds and guaranteed reductions are in half-pairs. Endpoints
    include an attaining rank for each row and preserve all measured ties.
    """
    n = len(y)
    if n != len(a) or n != len(b) or not n:
        raise ValueError("need matching data for two predictors and a reference")
    if any(type(v) is not int for col in (a, b) for v in col) or any(
        v is not None and type(v) is not int for v in y
    ):
        raise ValueError("use integer ranks and None only for missing responses")
    if type(max_states) is not int or max_states < 1:
        raise ValueError("max_states must be a positive integer")
    missing = [i for i, v in enumerate(y) if v is None]
    ranks = {v: k for k, v in enumerate(sorted(set(y) - {None}), 1)}
    neighbors = [{} for _ in range(n)]
    used = set()
    incident = [[0, 0] for _ in y]
    edges = []
    measured = sa = sb = 0
    for i, j in pairs:
        if any(type(v) is not int or not 0 <= v < n for v in (i, j)) or i == j:
            raise ValueError("expected two different valid row indices")
        p = min(i, j), max(i, j)
        if p in used:
            raise ValueError("repeated or reversed pair")
        used.add(p)
        av = sign(a[i], a[j])
        bv = sign(b[i], b[j])
        w = av - bv
        if y[i] is not None and y[j] is not None:
            d = sign(y[i], y[j])
            sa += 1 + av * d
            sb += 1 + bv * d
            measured += 1
            for v in (i, j):
                incident[v][0] += abs(w) + w * d
                incident[v][1] += abs(w) - w * d
        elif w:
            for v in (i, j):
                if y[v] is not None:
                    incident[v][0] += 2 * abs(w)
                    incident[v][1] += 2 * abs(w)
            neighbors[i][j] = w
            neighbors[j][i] = -w
        if w:
            edges.append((i, j, w))
    orders = [[(ranks[v], 0) if v is not None else None for v in y] for _ in range(2)]
    limits = [sa - sb, sa - sb]
    corrections = [0, 0]
    actions = []
    visits = largest = 0
    for part in _components(missing, neighbors):
        largest = max(largest, len(part))
        anchors = sorted({y[j] for i in part for j in neighbors[i] if y[j] is not None})
        locations = [0, *[ranks[v] for v in anchors]]
        residual = {i: [0] * len(locations) for i in part}
        width = 0
        for side, d in enumerate((-1, 1)):
            opt, choice, conditional, paid, count = _side(
                a, b, neighbors, part, anchors, y, d, max_states, design
            )
            visits += count
            limits[side] += d * opt
            width += opt
            corrections[side] += paid
            for index, (i, h) in enumerate(choice, 1):
                orders[side][i] = locations[h], index
            for i, row in conditional.items():
                for h, value in enumerate(row):
                    residual[i][h] += value
        if design:
            for i, row in residual.items():
                worst = max(row)
                if not 0 <= worst <= width:
                    raise ArithmeticError("invalid conditional width")
                actions.append([i, width - worst, locations[row.index(worst)]])
    # Break accidental ties between components without disturbing any edge.
    witnesses = []
    for ordering, expected in zip(orders, limits, strict=True):
        keys = [(g, j, i if j else -1) for i, (g, j) in enumerate(ordering)]
        unique = {key: k for k, key in enumerate(sorted(set(keys)), 1)}
        values = [unique[key] for key in keys]
        if sum(w * sign(values[i], values[j]) for i, j, w in edges) != expected:
            raise ArithmeticError("attaining order did not reproduce the bound")
        witnesses.append(values)
    return {
        "eligible": n,
        "observations": n - len(missing),
        "incident": incident,
        "pairs": measured,
        "all_pairs": len(used),
        "score_a": sa,
        "score_b": sb,
        "limits": limits,
        "orders": witnesses,
        "recoveries": sorted(actions, key=lambda r: (-r[1], r[0])),
        "corrections": corrections,
        "largest_component": largest,
        "states": visits,
    }


def challenges(a, b, y, pairs):
    """One-reference stress test on a fixed pair list, retaining all other gaps."""
    pairs = list(pairs)
    result = analyze(a, b, y, pairs)
    changes = []
    for i, v in enumerate(y):
        if v is None:
            continue
        bounds = result["limits"]
        if any(result["incident"][i]):
            free = list(y)
            free[i] = None
            bounds = analyze(a, b, free, pairs, design=False)["limits"]
        changes.append([i, *bounds])
    return {**result, "replacements": changes, "matched": pairs}
