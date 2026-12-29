"""Fit a moving small circle to coincident radio peaks, over all poles of a sphere.

Distances are ground km on the reference sphere. Unknown positions on the
individual great-circle paths vary independently in a common fraction range.
"""

from __future__ import annotations

import math
from itertools import product

import numpy as np

from .geometry import R, Site

# Numerical guard around a geometric bound calculated in double precision.
GUARD_KM = 0.001


def _unit(a):
    return a / np.linalg.norm(a, axis=-1, keepdims=True)


def basis(paths, half_span):
    """Columns of an orthogonal basis for each minor arc and its retained extent."""
    if not 2 <= len(paths) <= 64 or not 0 <= half_span <= 0.5:
        raise ValueError("need 2 to 64 paths with a half span between 0 and 0.5")
    if any(not isinstance(t, Site) or not isinstance(r, Site) for t, r in paths):
        raise ValueError("each path needs two geographic endpoints")
    start, stop = map(np.array, zip(*[(t.unit, r.unit) for t, r in paths], strict=True))
    length = 2 * np.arctan2(
        np.linalg.norm(stop - start, axis=1), np.linalg.norm(stop + start, axis=1)
    )
    if ((length < 1e-5) | (length > np.pi - 1e-5)).any():
        raise ValueError("indeterminate great-circle direction")
    mid = _unit(start + stop)
    vector = stop - start
    tangent = _unit(vector - (mid * vector).sum(axis=1, keepdims=True) * mid)
    return mid.T, tangent.T, length, half_span


def radial_range(poles, frame):
    """Extremal angular distances. Each row represents a possible source pole."""
    m, t, theta, h = frame
    a, b = poles @ m, abs(poles @ t)
    c, s = np.cos(h * theta), np.sin(h * theta)
    amp = np.hypot(a, b)
    # The extrema are at an endpoint or the one stationary point inside.
    upper = np.where(b * c <= a * s, amp, a * c + b * s)
    lower = np.where(b * c <= -a * s, -amp, a * c - b * s)
    return R * np.arccos(np.clip(upper, -1, 1)), R * np.arccos(np.clip(lower, -1, 1))


def _split(faces):
    x, y, z = np.moveaxis(faces, 1, 0)
    a, b, c = _unit(x + y), _unit(y + z), _unit(z + x)
    return np.concatenate(
        [np.stack(v, axis=1) for v in ((x, a, c), (y, b, a), (z, c, b), (a, b, c))]
    )


def _witness(pole, frame):
    """Choose an explicit fraction for every path and check the achieved spread."""
    m, t, theta, h = frame
    lo, hi = radial_range(pole[None, :], frame)
    ideal = (lo.max() + hi.min()) / 2
    fractions, distances = [], []
    for i, length in enumerate(theta):
        x, y = pole @ m[:, i], pole @ t[:, i]
        limit = h * length
        phase = math.atan2(y, x)
        amp = math.hypot(x, y)
        candidates = [-limit, limit]
        if amp > 1e-15:
            r = math.acos(max(-1, min(1, math.cos(ideal / R) / amp)))
            for k in range(-2, 3):
                # roots for the desired radius and stationary points
                candidates.extend(
                    (phase + k * math.pi, phase + r + 2 * k * math.pi, phase - r + 2 * k * math.pi)
                )

        def dist(offset, i=i):
            q = m[:, i] * math.cos(offset) + t[:, i] * math.sin(offset)
            return R * math.atan2(float(np.linalg.norm(np.cross(q, pole))), float(q @ pole))

        chosen = min(
            (v for v in candidates if -limit <= v <= limit), key=lambda v: abs(dist(v) - ideal)
        )
        fractions.append(float(np.clip(0.5 + chosen / length, 0.5 - h, 0.5 + h)))
        distances.append(dist(chosen))
    where = Site.from_unit(pole)
    return {
        "pole_deg": [where.lat, where.lon],
        "fractions": fractions,
        "radii_km": distances,
        "common_radius_km": (min(distances) + max(distances)) / 2,
        "achieved_km": (max(distances) - min(distances)) / 2,
    }


def fit(paths, half_span, *, tolerance_km=0.02, max_cells=2_000_000):
    """Bracket the minimum worst radial residual for an instantaneous feature.

    Each candidate pole defines one family of concentric circles. Antipodal poles
    reverse the distance order without affecting the minimum absolute residual.
    Cover the closed northern hemisphere by recursively split spherical triangles.
    """
    if not 0.003 <= tolerance_km <= 100 or type(max_cells) is not int or max_cells < 4:
        raise ValueError("invalid tolerance or search limit")
    frame = basis(paths, half_span)
    m, _, theta, h = frame
    # An upper bound on the chord between any two points, one on each arc.
    separation = np.arccos(np.clip(m.T @ m - 1e-14, -1, 1))
    half_chord = np.sin(np.minimum(np.pi, separation + h * (theta[:, None] + theta[None, :])) / 2)

    faces = np.array([[[i, 0, 0], [0, j, 0], [0, 0, 1.0]] for i, j in product((-1, 1), repeat=2)])
    best = np.inf
    tested = leaves = 0
    bound = np.inf
    for depth in range(32):
        if tested + len(faces) > max_cells:
            raise RuntimeError("cell budget exhausted before bracketing the minimum")
        remaining = []
        for i in range(0, len(faces), 4096):
            batch = faces[i : i + 4096]
            centres = _unit(batch.sum(axis=1))
            # Every face point is a normalized positive combination of corners.
            # The farthest corner bounds its distance to this cap centre.
            cosine = np.min((batch * centres[:, None, :]).sum(axis=2), axis=1)
            radius = R * np.arccos(np.clip(cosine - 1e-14, -1, 1))
            a, b = radial_range(centres, frame)
            value = np.maximum(0, (a.max(axis=1) - b.min(axis=1)) / 2)
            ix = int(np.argmin(value))
            if value[ix] < best:
                best = float(value[ix])
                pole = centres[ix].copy()
            # Distances to a fixed point are 1-Lipschitz. Extrema preserve
            # this constant and taking half the difference restores it.
            # The active pair often gives a tighter bound. The directions
            # to two points differ by at most their chord divided by the
            # geometric mean of their lengths projected onto the tangent plane.
            ii, jj = a.argmax(axis=1), b.argmin(axis=1)
            angles = np.minimum(a, np.pi * R - b) - radius[:, None] - GUARD_KM
            length = np.sin(np.maximum(0, angles) / R)
            which = np.arange(len(ii))
            denom = np.sqrt(length[which, ii] * length[which, jj])
            limit = np.ones(len(ii))
            np.divide(half_chord[ii, jj], denom, out=limit, where=denom > 1e-10)
            lower = np.maximum(0, value - radius * np.minimum(1, limit) - GUARD_KM)
            keep = lower < best + GUARD_KM - tolerance_km
            if not keep.all():
                bound = min(bound, float(lower[~keep].min()))
            if keep.any():
                remaining.append(batch[keep])
            tested += len(batch)
            leaves += int((~keep).sum())
        if not remaining:
            if 3 * tested != 4 * leaves - 4:
                raise ValueError("incomplete spherical subdivision")
            witness = _witness(pole, frame)
            high = witness["achieved_km"] + GUARD_KM
            if (
                abs(witness["achieved_km"] - best) > GUARD_KM
                or high < bound
                or high - bound > tolerance_km + GUARD_KM
            ):
                raise ValueError("witness disagrees with search bracket")
            return {
                "lower_km": bound,
                "upper_km": high,
                "half_span": half_span,
                "triangles": tested,
                "leaves": leaves,
                "depth": depth,
                "witness": witness,
            }
        other = np.concatenate(remaining)
        if tested + len(other) * 4 > max_cells:
            raise RuntimeError("cell budget exhausted before bracketing the minimum")
        faces = _split(other)
    raise RuntimeError("spherical search did not converge")
