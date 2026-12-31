"""Conservative, bounded integer subdivision for reports on local recordings.

Construct exact polynomials with the published routines. For each plane
scale by a power of two and round coefficients down into signed int64.
Halving multiplies by a nonnegative, row-stochastic matrix, so a lower
bound on every coefficient remains a lower bound after subdivision.
A successful certificate also checks with unscaled Python integers.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from . import ray_proof


@lru_cache(maxsize=4)
def _matrices(n):
    from math import comb

    # Row i implements the first coefficient after i de Casteljau
    # iterations. Denominator 2**(n-1) is common to all rows.
    if n not in (15, 19, 29, 37):
        raise ValueError("unexpected polynomial degree")
    left = np.array(
        [[comb(i, j) << (n - 1 - i) for j in range(n)] for i in range(n)], dtype=np.int64
    )
    return left, np.ascontiguousarray(left[::-1, ::-1])


def _compress(table):
    out = np.empty(table.shape, dtype=np.int64)
    for i, plane in enumerate(table):
        size = max(abs(plane.min()), abs(plane.max())).bit_length()
        # Retain up to 60 bits.
        out[i] = np.asarray(plane >> max(0, size - 60), dtype=np.int64)
    return out


def _split(a, axis):
    # Represent each integer as high*2**s + low. Transform separately,
    # then combine the exact high part with the low part rounded down.
    # The longest axis has degree 36. Use repeated averages if
    # the low sum would exceed 63 bits.
    if axis == -1:
        a = np.ascontiguousarray(a.swapaxes(-2, -1))
    n = a.shape[-2]
    if n > 29:
        # Unit shifts on 60-bit integers cannot overflow.
        left, right = np.empty_like(a), np.empty_like(a)
        for i in range(n):
            left[..., i, :] = a[..., 0, :]
            right[..., n - 1 - i, :] = a[..., -1, :]
            if i < n - 1:
                a = (a[..., 1:, :] + a[..., :-1, :]) >> 1
    else:
        # Each matrix row sums to 2**(n-1). With s=n-1, the high
        # contribution is exact and each low sum is below 2**56.
        s = n - 1
        hi = a >> s
        lo = a & ((1 << s) - 1)
        left, right = (m @ hi + ((m @ lo) >> s) for m in _matrices(n))
    if axis == -1:
        return left.swapaxes(-2, -1), right.swapaxes(-2, -1)
    return left, right


def prove(matrices, *, budget, max_depth=30):
    if not matrices or any(len(a) < 2 for a in matrices):
        return None
    if any(
        any(type(k) is not int or abs(k) > 5 for k in row)
        or any(type(v) is not int for coefficients in row.values() for v in coefficients)
        or any(sum(v[i] < 0 for v in row.values()) > 1 for i in (0, 1))
        for row in matrices
    ):
        raise ValueError("unsupported quadratic")
    degree = 18 if any(abs(k) == 5 for a in matrices for k in a) else 14
    raw = [ray_proof._surfaces(a, degree) for a in matrices]

    def visit(a, depth):
        nonlocal budget
        if budget <= 0:
            return None
        budget -= 1
        valid = np.flatnonzero(a.min(axis=(1, 2, 3)) > 0)
        if len(valid):
            return int(valid[0])
        if depth >= max_depth:
            return None
        corners = a[:, :, ::degree, :: (2 * degree)]
        if not (corners.min(axis=1) > 0).any(axis=0).all():
            return None
        pair = []
        for b in _split(a, -2 if depth % 2 else -1):
            v = visit(b, depth + 1)
            if v is None:
                return None
            pair.append(v)
        return pair

    proof = []
    for sign in (1, -1):
        if sign < 0:
            # Negate exact coefficients before rounding down.
            for t in raw:
                t[2:, :, 1::2] *= -1
        part = visit(np.stack([_compress(t) for t in raw]), 0)
        if part is None:
            return None
        proof.append(part)
    return proof
