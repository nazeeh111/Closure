"""Timing tests for a single *identified* pulse on rays from a common transmitter.

Horizontal positions are projected east/north kilometres. Travel time is the
dot product with slowness (seconds per km). A path can sample an unknown point
in a segment along its ray. The clock intercept is entirely unconstrained.
"""

from __future__ import annotations

import math

import numpy as np


def _domain(xy, fractions):
    x = np.asarray(xy, float)
    if x.ndim != 2 or x.shape[1] != 2 or not 2 <= len(x) <= 64:
        raise ValueError("need two to 64 planar coordinates")
    if not np.isfinite(x).all() or abs(x).max() > 21000:
        raise ValueError("invalid projected kilometres")
    a, b = map(float, fractions)
    if not 0 <= a <= b <= 1:
        raise ValueError("invalid fraction interval")
    return x, a, b


def _evaluate(x, t, s, a, b):
    along = x @ s
    upper = t - np.minimum(a * along, b * along)
    lower = t - np.maximum(a * along, b * along)
    base = (lower.max() + upper.min()) / 2
    fraction = np.full(len(x), (a + b) / 2)
    np.divide(t - base, along, where=abs(along) > 1e-12, out=fraction)
    fraction = np.clip(fraction, a, b)
    lag = base + along * fraction
    return {
        "error_s": float(abs(t - lag).max()),
        "offset_s": float(base),
        "slowness_s_km": s.tolist(),
        "fractions": fraction.tolist(),
        "predicted_s": lag.tolist(),
    }


def simultaneous(xy, fractions=(0.5, 0.5), *, fastest=1000.0):
    """Least possible worst residual of any bounded-speed wave for identical times.

    Changes in the order of projected segment endpoints occur only at normals
    to their differences. Between them a positive width is a concave sinusoid.
    It attains its minimum at an endpoint. Zero is always a lower bound.
    """
    x, a, b = _domain(xy, fractions)
    if not 10 <= fastest <= 5000:
        raise ValueError("invalid upper speed in m/s")
    pts = np.vstack([x * a, x * b])
    i, j = np.triu_indices(len(pts), 1)
    d = pts[i] - pts[j]
    d = d[np.linalg.norm(d, axis=1) > 1e-12]
    rays = np.vstack((np.array([[1.0, 0.0]]), np.column_stack((-d[:, 1], d[:, 0]))))
    rays *= (1000 / fastest) / np.linalg.norm(rays, axis=1, keepdims=True)
    projection = rays @ x.T
    low = np.minimum(a * projection, b * projection)
    high = np.maximum(a * projection, b * projection)
    width = np.maximum(0, low.max(axis=1) - high.min(axis=1))
    return _evaluate(x, np.zeros(len(x)), rays[width.argmin()], a, b)


def _cut(poly, normal, bound):
    """Sutherland–Hodgman half-plane intersection, including degenerate edges."""
    if not poly:
        return []
    result = []
    prev = poly[-1]
    before = normal @ prev - bound
    for point in poly:
        value = normal @ point - bound
        if (before <= 0) != (value <= 0):
            result.append(prev + (point - prev) * (before / (before - value)))
        if value <= 0:
            result.append(point)
        prev, before = point, value
    return result


def _annulus(poly, rmin, rmax, origin):
    if not poly:
        return None
    vertices = np.array(poly)
    z = vertices[np.sum(vertices**2, axis=1).argmax()]
    if z @ z < (rmin - 1e-10) ** 2:
        return None
    if origin:
        w = np.zeros(2)
    else:
        direction = np.roll(vertices, -1, axis=0) - vertices
        norm = (direction**2).sum(axis=1)
        scale = np.zeros(len(direction))
        np.divide(-(vertices * direction).sum(axis=1), norm, out=scale, where=norm > 0)
        candidates = vertices + np.clip(scale, 0, 1)[:, None] * direction
        w = candidates[np.sum(candidates**2, axis=1).argmin()]
    if w @ w > (rmax + 1e-10) ** 2:
        return None
    if w @ w >= rmin**2:
        return w
    # Norm on this segment is nondecreasing since w is a closest point.
    lo, hi = 0.0, 1.0
    delta = z - w
    for _ in range(45):
        mid = (lo + hi) / 2
        q = w + delta * mid
        if q @ q < rmin**2:
            lo = mid
        else:
            hi = mid
    return w + hi * delta


def _pieces(x, t, a, b, top):
    """Each sector has fixed signs for all projected ray lengths."""
    square = [np.array([i, j]) for i, j in ((top, top), (-top, top), (-top, -top), (top, -top))]
    if a == b:
        samples = [0.0]
    else:
        angles = np.arctan2(x[:, 1], x[:, 0]) + math.pi / 2
        edges = np.unique(np.r_[angles, angles + math.pi] % (2 * math.pi))
        samples = (edges + np.r_[edges[1:], edges[0] + 2 * math.pi]) / 2
    for angle in samples:
        positive = x @ [math.cos(angle), math.sin(angle)] >= 0
        poly = square
        if a != b:
            for v in np.where(positive[:, None], -x, x):
                poly = _cut(poly, v, 1e-11)
        if not poly:
            continue
        high = np.where(positive[:, None], b * x, a * x)
        low = np.where(positive[:, None], a * x, b * x)
        # A common intercept exists iff every interval lower end is at most
        # every upper end. Coefficients use the most permissive ray endpoints.
        cuts = [
            (low[j] - high[i], t[j] - t[i]) for i in range(len(x)) for j in range(len(x)) if i != j
        ]
        yield poly, sorted(cuts, key=lambda z: z[1])


def profile(xy, times_s, fractions=(0.5, 0.5), *, slowest=100.0, fastest=1000.0):
    """Minimize the largest absolute timing discrepancy over a continuous speed band.

    Returns an explicit witness. Numerical tolerance is well below 0.001 s.
    The plane represents a single localized feature. It has no phase wraps.
    """
    x, a, b = _domain(xy, fractions)
    t = np.asarray(times_s, float)
    if t.shape != (len(x),) or not np.isfinite(t).all() or abs(t).max() > 1e10:
        raise ValueError("supply one finite time per site")
    if not 10 <= slowest <= fastest <= 5000:
        raise ValueError("invalid speed limits")
    if np.ptp(t) == 0:
        z = simultaneous(x, (a, b), fastest=fastest)
        z["offset_s"] += float(t[0])
        z["predicted_s"] = [v + float(t[0]) for v in z["predicted_s"]]
        return z
    minimum, maximum = 1000 / fastest, 1000 / slowest
    sectors = list(_pieces(x, t, a, b, maximum))
    d = float(np.ptp(t))

    def feasible(e):
        for start, inequalities in sectors:
            poly = start
            for v, c in inequalities:
                poly = _cut(poly, v, c + 2 * e + 1e-9)
                if not poly:
                    break
            s = _annulus(poly, minimum, maximum, d <= 2 * e)
            if s is not None:
                w = _evaluate(x, t, s, a, b)
                if w["error_s"] <= e + 1e-5:
                    return w
        return None

    result = _evaluate(x, t, np.array([minimum, 0]), a, b)
    left, right = 0.0, result["error_s"]
    for _ in range(43):
        mid = (left + right) / 2
        witness = feasible(mid)
        if witness is None:
            left = mid
        else:
            right, result = mid, witness
        if right - left < 1e-5:
            break
    return result
