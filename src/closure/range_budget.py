"""Exact distances in report counts for quartile paths.

One edit moves one reported path to any other bin in its reporting
interval on the same side of the split. Time, support and totals stay
fixed. The set of attainable quartiles is computed before chaining.
"""

from __future__ import annotations

from itertools import accumulate, pairwise

import numpy as np


def costs(hist):
    """Minimum number of edits to put the lower quartile at each bin."""
    if not hist or any(type(x) is not int or x < 0 for x in hist) or not sum(hist):
        raise ValueError("use a nonempty integer histogram")
    rank = (sum(hist) + 3) // 4
    v = list(accumulate(hist, initial=0))
    return [max(0, rank - v[k + 1], v[k] - rank + 1) for k in range(len(hist))]


def move(hist, position):
    """An attaining set of transfers in deterministic bin order."""
    price = costs(hist)
    if type(position) is not int or not 0 <= position < len(hist):
        raise ValueError("quartile outside the grid")
    need = price[position]
    left = sum(hist[:position])
    out = []
    source = range(position) if 4 * left >= sum(hist) else range(position + 1, len(hist))
    for k in source:
        m = min(need, hist[k])
        if m:
            out.append([k, position, m])
        need -= m
        if not need:
            break
    if need:
        raise ArithmeticError("infeasible count transfer")
    return out


def shape(histograms, turns=1):
    """Exact cost of at most k changes of nonzero direction in quartile position.

    Cost paid at vertices. States record last direction and remaining turns.
    Every possible sequence, including constant or tied stretches, is covered.
    The first nonzero step can have either direction at no charge.
    """
    if not histograms or type(turns) is not int or not 0 <= turns < 32:
        raise ValueError("use a nonempty sequence and at most 31 turns")
    charges = [costs(x) for x in histograms]
    n = len(charges[0])
    if any(len(q) != n for q in charges):
        raise ValueError("inconsistent grid")
    prev = {(0, k, sign): (v, [k]) for k, v in enumerate(charges[0]) for sign in (-1, 1)}
    for price in charges[1:]:
        new = {}
        # For each incoming direction, take prefix or suffix minima.
        for count in range(turns + 1):
            for sign in (-1, 1):
                sofar = None
                for j in range(n) if sign > 0 else reversed(range(n)):
                    here = prev.get((count, j, sign))
                    if here is not None and (sofar is None or here < sofar):
                        sofar = here
                    if sofar is not None:
                        val, path = sofar
                        new[count, j, sign] = (val + price[j], path + [j])
                    # Switch direction only on a strict move past j.
                    other = prev.get((count - 1, j, -sign))
                    if other is not None and (sofar is None or other < sofar):
                        sofar = other
        prev = new
    cost, where = min(prev.values())
    steps = [(b > a) - (b < a) for a, b in pairwise(where) if a != b]
    if sum(a != b for a, b in pairwise(steps)) > turns:
        raise ArithmeticError("too many turns")
    return {"edits": cost, "quartiles": where}


def lower_envelope(histograms):
    """Price of a constant occupancy edge across all times and all bins."""
    charge = [costs(h) for h in histograms]
    if not charge:
        raise ValueError("no histograms")
    total = [sum(s) for s in zip(*charge, strict=True)]
    return {"edits": min(total), "indices": [i for i, x in enumerate(total) if x == min(total)]}


def _sign(v):
    return int(v > 0) - int(v < 0)


def _chain(under, edges, width, inf):
    """For each attainable scaled score find the minimum cost, with backtracking."""
    prices = np.asarray([under[t] for t in edges[0][:2]], dtype=np.int64)
    table = np.full((width, prices.shape[1]), inf, dtype=np.int64)
    radius = width // 2
    table[radius] = prices[0]
    previous = [table]
    for _, right, a in edges:
        # Minimize over all earlier bins giving each of three signs.
        inc = np.minimum.accumulate(table, axis=1)
        dec = np.minimum.accumulate(table[:, ::-1], axis=1)[:, ::-1]
        inc = np.roll(inc, 1, axis=1)
        inc[:, 0] = inf
        dec = np.roll(dec, -1, axis=1)
        dec[:, -1] = inf
        updated = table.copy()
        for part, step in ((inc, a), (dec, -a)):
            if not step:
                raise ValueError("drop zero edges before solving")
            if step > 0:
                updated[step:] = np.minimum(updated[step:], part[:-step])
            else:
                updated[:step] = np.minimum(updated[:step], part[-step:])
        table = np.minimum(updated + under[right], inf)
        previous.append(table)
    return table.min(axis=1), previous


def _backtrack(under, edges, memo, offset, score):
    last = memo[-1]
    k = score + offset
    cols = np.arange(last.shape[1])
    current = int(last[k].argmin())
    solution = {edges[-1][1]: current}
    for j in reversed(range(len(edges))):
        left, right, a = edges[j]
        pos = k - a * np.sign(current - cols)
        valid = (pos >= 0) & (pos < len(last))
        options = cols[valid]
        costs = memo[j][pos[valid], options]
        chosen = int(options[costs.argmin()])
        if memo[j][pos[chosen], chosen] + under[right][current] != memo[j + 1][k, current]:
            raise ArithmeticError("broken recurrence")
        solution[left] = chosen
        k = int(pos[chosen])
        current = chosen
    if k != offset:
        raise ArithmeticError("nonzero initial value")
    return solution


def threshold(histograms, terms, minimum):
    """Minimum cost to make sum a*sign(q[right]-q[left]) strictly below minimum.

    Each term is (left key, right key, integer coefficient). The nonzero
    edges must form disjoint directed chains. Keys may be any hashable ID.
    The same quarter's one histogram is used on both adjacent edges.
    """
    by_left = {}
    by_right = {}
    for l, r, a in terms:
        if type(a) is not int or abs(a) > 2:
            raise ValueError("coefficients must be small integers")
        if not a:
            continue
        if l in by_left or r in by_right:
            raise ValueError("expected independent chains")
        by_left[l] = (l, r, a)
        by_right[r] = l
    touched = set(by_left) | set(by_right)
    if type(minimum) is not int or len(touched) > 4096:
        raise ValueError("invalid threshold or too many intervals")
    under = {k: costs(histograms[k]) for k in touched}
    if len({len(v) for v in under.values()}) > 1:
        raise ValueError("inconsistent grid")
    bound = sum(max(v) for v in under.values())
    if bound > 10**15:
        raise ValueError("unsupported counts")
    inf = bound + 1
    chains = []
    for t in (k for k in by_left if k not in by_right):
        chain = []
        while t in by_left:
            e = by_left[t]
            chain.append(e)
            t = e[1]
        chains.append(chain)
    if sum(map(len, chains)) != len(by_left):
        raise ValueError("cyclic comparison")
    # Independent chains combine by minimum convolution. Memoize
    # only each chain's value function. Recompute one attaining path.
    fronts = {0: (0, ())}
    for chain in chains:
        k = sum(abs(q[-1]) for q in chain)
        if (1 + 2 * k) * len(under[chain[0][0]]) * (len(chain) + 1) > 15_000_000:
            raise ValueError("chain too large")
        options, _ = _chain(under, chain, 2 * k + 1, inf)
        prices = {i - k: int(v) for i, v in enumerate(options) if v < inf}
        out = {}
        for current, (price, witness) in fronts.items():
            for diff, v in prices.items():
                opt = (price + v, (*witness, diff))
                j = current + diff
                if j not in out or opt < out[j]:
                    out[j] = opt
        fronts = out
    answer = min(
        ((price, score, modes) for score, (price, modes) in fronts.items() if score < minimum),
        default=None,
    )
    if answer is None:
        return None
    price, result, modes = answer
    assignments = {}
    for chain, score in zip(chains, modes, strict=True):
        k = sum(abs(q[-1]) for q in chain)
        _, memo = _chain(under, chain, 2 * k + 1, inf)
        assignments.update(_backtrack(under, chain, memo, k, score))
    if price != sum(under[j][v] for j, v in assignments.items()) or result != sum(
        a * _sign(assignments[r] - assignments[l]) for l, r, a in by_left.values()
    ):
        raise ArithmeticError("invalid threshold witness")
    return {"edits": price, "score": result, "quartiles": assignments}
