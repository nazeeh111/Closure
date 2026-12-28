"""Bounds for paired order scores with a shared missing target.

All contributions are *twice* a signed gain, i.e. integer values in [-2,2]
per admitted comparison. Each source prediction and each rival is in {-1,0,1}.
We group every edge to a known observation around its unknown endpoint.
"""

from __future__ import annotations

import numpy as np


def star(coverage, values, diff, tolerance, *, maximum=100_000_000):
    """Smallest doubled total for each admitted count in one missing-centred group.

    coverage is a list of nonnegative integers in a fixed unit. The unknown
    coverage is on the same grid from zero to maximum (100% coverage).
    The measured values need only be ordered. diff[i,j] is
    sign(source_missing - source_i) minus rival j's order against neighbour i.
    Retain the empty choice to allow the missing observation to be unavailable.
    """
    cov = np.asarray(coverage)
    power = np.asarray(values)
    a = np.asarray(diff)
    n = cov.size
    if (
        not n
        or cov.shape != (n,)
        or power.shape != (n,)
        or a.ndim != 2
        or a.shape[0] != n
        or not a.shape[1]
        or not np.issubdtype(a.dtype, np.integer)
        or not np.issubdtype(cov.dtype, np.integer)
        or not np.all(np.isfinite(power))
        or np.any(cov < 0)
        or type(maximum) is not int
        or not 0 < maximum <= 10**12
        or np.any(cov > maximum)
        or np.any(a < -2)
        or np.any(a > 2)
        or type(tolerance) is not int
        or not 0 <= tolerance <= maximum
    ):
        raise ValueError("invalid order group")
    cov = cov.astype(np.int64)
    # Include the first grid cell of every constant-membership interval.
    cuts = np.unique(np.maximum(0, np.r_[0, cov - tolerance, cov + tolerance + 1]))
    cuts = cuts[cuts <= maximum]
    masks = np.abs(cov[None, :] - cuts[:, None]) <= tolerance
    masks = np.unique(masks, axis=0)
    _, idx = np.unique(power, return_inverse=True)
    # Odd ranks lie between values, even ranks allow an exact tie.
    ranks = np.arange(-1, 2 * int(idx.max()) + 2)
    signs = np.sign(ranks[:, None] - 2 * idx[None, :])
    totals = (masks[:, None, :] * signs[None, :, :]) @ a.astype(np.int64)
    costs = totals.min(axis=1)
    options = {0: np.zeros(a.shape[1], dtype=np.int64)}
    for count, row in zip(masks.sum(axis=1), costs, strict=True):
        options[int(count)] = np.minimum(options.get(int(count), row), row)
    return options


def lower_ppm(observed, count, groups, both):
    """Largest guaranteed integer millionth of gain for each rival separately.

    A fixed candidate bound t works iff every admissible completion has
    doubled_total - 2*t*size >= 0. Minima of this difference add by group.
    An edge between two unknowns remains independently selectable.
    """
    unit = 1_000_000
    known = np.asarray(observed)
    free = np.asarray(both)
    if (
        type(count) is not int
        or count <= 0
        or known.ndim != 1
        or known.size == 0
        or not np.issubdtype(known.dtype, np.integer)
        or np.any(known > 2 * count)
        or np.any(known < -2 * count)
        or free.ndim != 2
        or free.shape[1] != known.size
        or not np.issubdtype(free.dtype, np.integer)
        or np.any(free < 0)
        or np.any(free > 2)
    ):
        raise ValueError("invalid observed or missing comparisons")
    n = len(known)
    groups = list(groups)
    if any(0 not in opts for opts in groups):
        raise ValueError("allow omission of each unobserved group")
    if any(type(k) is not int or k < 0 for group in groups for k in group):
        raise ValueError("invalid admission count")
    max_k = max((max(z) for z in groups), default=0)
    size = count + len(free) + sum(max(z) for z in groups)
    if size > 10**10 or max_k > 10000:
        raise ValueError("split overly large calendars")
    # Missing entries are never chosen. At every trial bound in [-1,1]
    # their adjusted cost is positive, and zero is available.
    losses = np.full((len(groups), max_k + 1, n), 2 * max_k + 1, dtype=np.int64)
    for i, options in enumerate(groups):
        for k, v in options.items():
            arr = np.asarray(v)
            if (
                not 0 <= k <= max_k
                or arr.shape != (n,)
                or not np.issubdtype(arr.dtype, np.integer)
                or np.any(arr > 2 * k)
                or np.any(arr < -2 * k)
            ):
                raise ValueError("invalid group loss")
            losses[i, k] = arr
    counts = np.arange(max_k + 1)[None, :, None]
    left = np.full(n, -unit, dtype=np.int64)
    right = np.full(n, unit + 1, dtype=np.int64)
    scaled = losses * unit
    free = free.astype(np.int64)
    known = known.astype(np.int64)
    while np.any(right - left > 1):
        t = (left + right) // 2
        lower = known * unit - 2 * t * count
        lower += np.minimum(0, -free * unit - 2 * t).sum(axis=0)
        lower += np.min(scaled - 2 * counts * t, axis=1).sum(axis=0)
        valid = lower >= 0
        left = np.where(valid, t, left)
        right = np.where(valid, right, t)
    return left
