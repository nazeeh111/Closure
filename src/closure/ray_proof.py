"""Exclude two-copy explanations over the full delay and clock continuum.

All coefficient arrays contain Python integers. No samples of a delay
grid enter the proof. See docs/two-copies.md for the matrix identities.
"""

from __future__ import annotations

import math
from functools import lru_cache
from itertools import combinations

import numpy as np


def _add(dst, source, scale=1):
    for j, a in enumerate(source):
        dst[j] += a * scale


def _product(left, right):
    result = [0] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        if a:
            for j, b in enumerate(right):
                if b:
                    result[i + j] += a * b
    return result


@lru_cache(maxsize=32)
def _sine(index):
    """Coefficients of sin(index * h) / sin(h) as a polynomial in cos(h)."""
    if index == 0:
        return (0,)
    if index == 1:
        return (1,)
    if index < 0:
        return tuple(-a for a in _sine(-index))
    result = [0] + [2 * a for a in _sine(index - 1)]
    _add(result, _sine(index - 2), -1)
    return tuple(result)


@lru_cache(maxsize=441)
def _pair(i, j):
    return tuple(_product(_sine(i), _sine(j)))


def _square_sum(rows, degree):
    """Diagonal determinants and det(C), indexed by harmonic of the clock rotation."""
    p, q = [0] * (degree + 1), [0] * (degree + 1)
    cross = {}
    for j, k in combinations(rows, 2):
        a, b, u, v = rows[j]
        c, d, w, z = rows[k]
        square = _pair(j - k, j - k)
        _add(p, square, a * c)
        _add(q, square, b * d)
        if u or v:
            re, im = cross.setdefault(j + k, ([0] * (degree + 1), [0] * (degree + 1)))
            _add(re, square, u * w - v * z)
            _add(im, square, u * z + v * w)
    return p, q, cross


def _harmonics(rows, degree, cross):
    """Nonnegative clock harmonics of trace(adj(Q) C* adj(P) C) and |det C|²."""
    trace, norm = (
        [([0] * (2 * degree + 1), [0] * (2 * degree + 1)) for _ in range(degree + 1)]
        for _ in range(2)
    )
    for j, (_, _, u, v) in rows.items():
        for k, (_, _, w, z) in rows.items():
            if k > j or not (u or v) or not (w or z):
                continue
            p, q = [0] * (degree + 1), [0] * (degree + 1)
            for i, (a, b, _, _) in rows.items():
                if i in (k, j):
                    continue
                pair = _pair(j - i, k - i)
                _add(p, pair, a)
                _add(q, pair, b)
            poly = _product(p, q)
            _add(trace[j - k][0], poly, u * w + v * z)
            _add(trace[j - k][1], poly, v * w - u * z)
    for j, (u, v) in cross.items():
        for k, (w, z) in cross.items():
            if k > j:
                continue
            _add(norm[j - k][0], _product(u, w))
            _add(norm[j - k][0], _product(v, z))
            _add(norm[j - k][1], _product(v, w))
            _add(norm[j - k][1], _product(u, z), -1)
    return trace, norm


@lru_cache(maxsize=2)
def _transform(m):
    """Scaled monomial and half-circle transforms to integer Bernstein coefficients."""

    def scale(n):
        return math.lcm(*(math.comb(n, j) for j in range(n + 1)))

    a = scale(m)
    x = np.array(
        [[math.comb(i, j) * a // math.comb(m, j) for j in range(m + 1)] for i in range(m + 1)],
        dtype=object,
    )
    b = scale(2 * m)
    y = []
    for n in range(m + 1):
        # (u+i v)^(m+n) (u-i v)^(m-n) with u=1-v. Take the real
        # part after applying the harmonic, doubling conjugate pairs.
        poly = _product(
            [math.comb(m + n, j) for j in range(m + n + 1)],
            [math.comb(m - n, j) * (-1) ** j for j in range(m - n + 1)],
        )
        y.append(
            [
                (1 if n == 0 else 2)
                * val
                * (1 if j % 4 in (0, 3) else -1)
                * b
                // math.comb(2 * m, j)
                for j, val in enumerate(poly)
            ]
        )
    return x, np.array(y, dtype=object)


def _surfaces(rows, degree):
    """Four sufficient sign checks. The first two only depend on separation."""
    p, q, cross = _square_sum(rows, degree)
    trace, norm = _harmonics(rows, degree, cross)
    pq = _product(p, q)
    x, y = _transform(degree)
    out = np.empty((4, degree + 1, 2 * degree + 1), dtype=object)
    for i, det in enumerate((p, q)):
        out[i] = (x[:, : degree // 2 + 1] @ np.array(det[::2], dtype=object))[:, None]
    for i, multiplier in enumerate((2, 1), 2):
        re, im = np.zeros((2, degree + 1, degree + 1), dtype=object)
        for n in range(degree + 1):
            for j, coeff in enumerate((re, im)):
                if any(trace[n][j][1::2]) or any(norm[n][j][1::2]):
                    raise ArithmeticError("non-even polynomial")
                coeff[:, n] = [-a for a in trace[n][j][::2]]
                if multiplier == 1:
                    coeff[:, n] += np.array(norm[n][j][::2], dtype=object)
        re[:, 0] += np.array([a * multiplier for a in pq[::2]], dtype=object)
        if any(im[:, 0]):
            raise ArithmeticError("imaginary constant term")
        out[i, :, ::2] = x @ re @ y[:, ::2]
        out[i, :, 1::2] = x @ im @ y[:, 1::2]
    if any(type(z) is not int for z in out.flat):
        raise ArithmeticError("non-integer coefficient")
    return out


def _halves(a, axis):
    """de Casteljau at 1/2, scaled by a positive common power of two."""
    if axis == -1:
        a = a.swapaxes(-1, -2)
    n = a.shape[-2]
    left, right = np.empty_like(a), np.empty_like(a)
    for i in range(n):
        left[..., i, :] = a[..., 0, :] << (n - 1 - i)
        right[..., n - 1 - i, :] = a[..., -1, :] << (n - 1 - i)
        if i < n - 1:
            a = a[..., 1:, :] + a[..., :-1, :]
    if axis == -1:
        return left.swapaxes(-1, -2), right.swapaxes(-1, -2)
    return left, right


def cover(matrices, *, max_depth=32, budget=1024):
    """Return a covering binary tree per clock semicircle, or None if inconclusive.

    Integer leaves index a quadratic that is positive throughout that
    rectangle. A pair of children bisects clock first, then separation,
    alternating. A failed search never certifies compatibility.
    """
    if not matrices or any(len(row) < 2 for row in matrices):
        return None
    for row in matrices:
        if (
            any(type(k) is not int or abs(k) > 5 for k in row)
            or any(type(c) is not int for values in row.values() for c in values)
            or any(sum(v[j] < 0 for v in row.values()) > 1 for j in (0, 1))
        ):
            raise ValueError("unsupported quadratic")
    degree = 18 if any(abs(k) == 5 for row in matrices for k in row) else 14
    z = np.stack([_surfaces(row, degree) for row in matrices])
    remaining = budget

    def visit(a, depth):
        nonlocal remaining
        if remaining <= 0:
            return None
        remaining -= 1
        for index, row in enumerate(a):
            if row.min() > 0:
                return index
        if depth >= max_depth:
            return None
        # Corners are values of the polynomials. If every proposal
        # fails at one corner, no amount of subdivision can fix it.
        corners = a[:, :, ::degree, :: (2 * degree)]
        if not (corners.min(axis=1) > 0).any(axis=0).all():
            return None
        pair = []
        for child in _halves(a, -1 if depth % 2 == 0 else -2):
            result = visit(child, depth + 1)
            if result is None:
                return None
            pair.append(result)
        return pair

    proof = []
    for _ in (1, -1):
        result = visit(z, 0)
        if result is None:
            return None
        proof.append(result)
        # The two univariate determinants have no clock dependence.
        z[:, 2:, :, 1::2] *= -1
    return proof
