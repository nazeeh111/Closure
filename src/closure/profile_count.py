"""Exact lower certificates for the number of stationary distributions.

For each coordinate pair solve min ||a||_1 subject to P^T a = e_i-e_j
using a signed basis of measured profiles and rational pivots. A null
contrast of a corrected matrix, normalized to unit span, then requires
at least min_ij 1/||a_ij||_1 total variation at one time. Optionally
construct nonnegative templates attaining that lower bound.
"""

from __future__ import annotations

from fractions import Fraction as F
from itertools import combinations, product

import numpy as np


def probability(counts):
    if any(type(n) is not int or n < 0 for n in counts) or not sum(counts):
        raise ValueError("use nonnegative integer bands with at least one report")
    return tuple(F(n, sum(counts)) for n in counts)


def dot(x, y):
    return sum((a * b for a, b in zip(x, y, strict=True)), F(0))


def product_rows(rows, x):
    return tuple(dot(row, x) for row in rows)


def identity(n, i):
    return tuple(F(i == k) for k in range(n))


def inverse(matrix):
    """Gauss-Jordan elimination with exact rational arithmetic."""
    k = len(matrix)
    if any(len(row) != k for row in matrix):
        raise ValueError("expected a square basis")
    rows = [[*map(F, x), *identity(k, i)] for i, x in enumerate(matrix)]
    for j in range(k):
        pivot = next((i for i in range(j, k) if rows[i][j]), None)
        if pivot is None:
            return None
        rows[pivot], rows[j] = rows[j], rows[pivot]
        factor = rows[j][j]
        rows[j] = [x / factor for x in rows[j]]
        for i in range(k):
            if i == j or not rows[i][j]:
                continue
            m = rows[i][j]
            rows[i] = [x - m * y for x, y in zip(rows[i], rows[j], strict=True)]
    return [tuple(row[k:]) for row in rows]


def _basis(rows):
    known = {}
    idx = []
    for i, line in enumerate(rows):
        v = list(line)
        for j, x in sorted(known.items()):
            if v[j]:
                v = [a - v[j] * b for a, b in zip(v, x, strict=True)]
        t = next((u for u, y in enumerate(v) if y), None)
        if t is None:
            continue
        known[t] = [z / v[t] for z in v]
        idx.append(i)
        if len(idx) == len(line):
            break
    return idx


def _transpose(rows):
    return tuple(zip(*rows, strict=True))


def _signed(matrix, index):
    a = matrix[index // 2]
    return a if index % 2 == 0 else tuple(-v for v in a)


def certificate(rows, pair, initial):
    """Dual and primal optimizers. Choose the smallest eligible variable index on ties."""
    i, j = pair
    k = len(rows[0])
    rhs = tuple(F(int(d == i) - int(d == j)) for d in range(k))
    base = inverse([rows[t] for t in initial])
    if not base:
        raise ValueError("profile columns do not have full rank")
    coefficients = product_rows(_transpose(base), rhs)
    active = [2 * t + int(a < 0) for t, a in zip(initial, coefficients, strict=True)]
    visited = set()
    while True:
        key = tuple(sorted(active))
        if key in visited:
            raise ArithmeticError("cyclic basis")
        visited.add(key)
        mat = [_signed(rows, t) for t in active]
        g = inverse(mat)
        if not g:
            raise ArithmeticError("singular pivot")
        normal = tuple(sum(r) for r in g)
        amounts = product_rows(_transpose(g), rhs)
        if min(amounts) < 0:
            raise ArithmeticError("infeasible basic solution")
        entering = None
        for n, v in enumerate(rows):
            price = dot(v, normal)
            if abs(price) > 1:
                entering = 2 * n + int(price < 0)
                break
        if entering is None:
            break
        delta = product_rows(_transpose(g), _signed(rows, entering))
        _, _, leaving = min((amounts[q] / u, active[q], q) for q, u in enumerate(delta) if u > 0)
        active[leaving] = entering
    total = sum(amounts)
    if total != normal[i] - normal[j] or not total:
        raise ArithmeticError("duality gap")
    weights = sorted(
        (t // 2, (-z if t % 2 else z)) for t, z in zip(active, amounts, strict=True) if z
    )
    return {"pair": list(pair), "value": 1 / total, "signed_rows": weights, "functional": normal}


def _vertices(z):
    """Vertices of the probability simplex section orthogonal to z."""
    out = [identity(len(z), i) for i, x in enumerate(z) if not x]
    for i, j in product(range(len(z)), repeat=2):
        if z[i] > 0 and z[j] < 0:
            row = [F(0)] * len(z)
            row[i] = -z[j] / (z[i] - z[j])
            row[j] = 1 - row[i]
            out.append(tuple(row))
    return out


def _mixture(rows, templates):
    """Solve a candidate simplex exactly, then check all coordinates and weights."""
    k = len(templates)
    columns = _basis(_transpose(templates))
    if len(columns) != k:
        return None
    h = inverse([[v[j] for j in columns] for v in templates])
    if not h:
        return None
    out = []
    for row in rows:
        weights = product_rows(_transpose(h), [row[j] for j in columns])
        if (
            min(weights) < 0
            or sum(weights) != 1
            or product_rows(_transpose(templates), weights) != row
        ):
            return None
        out.append(weights)
    return {"templates": templates, "mix": out}


def _cover(rows, normal):
    """Search vertices, then rational edge points. A miss is deliberately inconclusive."""
    n = len(normal) - 1
    if n > 4:
        return None
    vertices = _vertices(normal)
    if len(vertices) == n:
        return _mixture(rows, vertices)
    # Floating arithmetic only proposes candidate templates. Every
    # candidate must reproduce every corrected row exactly.
    candidates = list(vertices)
    for a, b in combinations(vertices, 2):
        if sum(bool(x or y) for x, y in zip(a, b, strict=True)) > 3:
            continue
        for r in [F(1, 2), F(1, 4), F(3, 4), F(1, 8), F(7, 8)]:
            candidates.append(tuple(x * r + y * (1 - r) for x, y in zip(a, b, strict=True)))
    cols = sorted(range(len(normal)), key=lambda i: abs(normal[i]))[:n]
    data = np.array(rows, dtype=float)[:, cols]
    v = np.array(candidates, dtype=float)[:, cols]
    # Prefer exact vertices and a sparse mixture. Try substitutions with few
    # edge points before refining more than half of the vertices.
    for extras in range(min(n, 3) + 1):
        combos = product(
            combinations(range(len(vertices)), n - extras),
            combinations(range(len(vertices), len(candidates)), extras),
        )
        indices = [left + right for left, right in combos]
        if not indices:
            continue
        for offset in range(0, len(indices), 2048):
            ids = np.asarray(indices[offset : offset + 2048])
            valid = abs(np.linalg.det(v[ids])) > 1e-12
            ids = ids[valid]
            if not len(ids):
                continue
            weights = data @ np.linalg.inv(v[ids])
            for subset in ids[np.min(weights, axis=(1, 2)) >= -1e-9]:
                answer = _mixture(rows, [candidates[j] for j in subset])
                if answer:
                    return answer
    return None


def solve(counts):
    """Certified lower bound for mixtures of k-1 profiles in k bands.

    A fit is claimed only when the supplied nonnegative mixture attains
    the bound. The linear rank bound remains valid without an attaining
    nonnegative factorization.
    """
    if not counts or not 2 <= len(counts[0]) <= 12 or any(len(x) != len(counts[0]) for x in counts):
        raise ValueError("expected a rectangular table of 2 to 12 bands")
    matrix = [probability(v) for v in counts]
    start = _basis(matrix)
    k = len(matrix[0])
    if len(start) < k:
        return {"bands": k, "rank": len(start), "lower": F(0), "pairs": [], "attaining": None}
    dual = [certificate(matrix, pair, start) for pair in combinations(range(k), 2)]
    win = min(dual, key=lambda item: item["value"])
    low = win["value"]
    i, j = win["pair"]
    z = tuple(x * low for x in win["functional"])
    if max(z) - min(z) != 1:
        raise ArithmeticError("invalid extremal span")
    corrected = []
    for row in matrix:
        eps = dot(row, z)
        if abs(eps) > low:
            raise ArithmeticError("invalid extremal correction")
        new = list(row)
        new[i] -= eps
        new[j] += eps
        corrected.append(tuple(new))
    feasible = min(map(min, corrected)) >= 0
    fit = _cover(corrected, z) if feasible else None
    return {
        "bands": k,
        "rank": k,
        "lower": low,
        "pairs": dual,
        "extreme_pair": [i, j],
        "normal": z,
        "nonnegative_projection": feasible,
        "attaining": fit,
    }
