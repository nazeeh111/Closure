"""Latest possible launch of one front behind a coincident observation.

The positions in this calculation are allowed to move independently in closed
geodesic discs. A compatible example need not work for every displacement.
"""

from __future__ import annotations

import math
from copy import deepcopy
from itertools import product

import numpy as np

from .geometry import R, Site
from .inputs import stamp, utc
from .ring_plan import TX, parse
from .rings import GUARD_KM, _split, _unit, basis, radial_range


def first_common(left, right, starts):
    """Least shared coordinate in an intersection of unions, one problem per row.

    Within one path the allowed transmitters are alternatives. Keep them as
    separate intervals. Bridging even a single gap can create an earlier age.
    """
    x = np.zeros(len(left))
    for _ in range(left.shape[1] + 2):
        # At x, every interval ending before x is unusable. Of those left
        # take the first available start per path, then wait for all paths.
        keep = np.where(right >= x[:, None], left, np.inf)
        row = np.minimum.reduceat(keep, starts, axis=1)
        new = np.maximum(x, row.max(axis=1))
        if np.array_equal(new, x):
            return x
        x = new
    raise ArithmeticError("failed to intersect transmitter intervals")


def _position(pole, antenna, receiver, width, target):
    """Locate the nearest available radius by bisection between arc extrema."""
    a, b = 0.5 - width, 0.5 + width
    angle = antenna.distance(receiver) / R
    m = _unit(antenna.unit + receiver.unit)
    t = _unit(receiver.unit - antenna.unit)
    phase = math.atan2(pole.unit @ t, pole.unit @ m)
    allowed = [a, b]
    for k in (-1, 0, 1):
        f = 0.5 + (phase + k * math.pi) / angle
        if a < f < b:
            allowed.append(f)

    def radius(f):
        return pole.distance(antenna.at(receiver, f))

    start, end = min(allowed, key=radius), max(allowed, key=radius)
    for _ in range(50):
        mid = (start + end) / 2
        if radius(mid) < target:
            start = mid
        else:
            end = mid
    return start, radius(start)


def _show(doc, pole, age, speed, width, offset, seconds):
    paths = []
    target = age * speed
    for path in doc["paths"]:
        node = Site.grid(path["grid"])
        for name in path["transmitters"]:
            fraction, distance = _position(pole, TX[name], node, width, target)
            # The distance to the pole changes at unit rate along a radial
            # geodesic, truncated at the pole and its antipode.
            reach = min(math.pi * R, distance + offset)
            actual = min(reach, max(0.0, target, distance - offset))
            delta = actual / speed - age
            if abs(delta) <= seconds + 1e-7:
                paths.append(
                    {
                        "node": path["node"],
                        "from": name,
                        "fraction": fraction,
                        "nominal_km": distance,
                        "radial_shift_km": actual - distance,
                        "arrival_offset_s": delta,
                    }
                )
                break
        else:
            raise ArithmeticError("launch example misses a path")
    return {
        "pole_deg": [pole.lat, pole.lon],
        "age_s": age,
        "speed_m_s": speed * 1000,
        "paths": paths,
    }


def latest(doc, *, precision_km=0.25, max_cells=500_000):
    """Bracket age at the time label. A negative value allows launch after it."""
    _, receivers, options, width, speed_m_s, seconds, offset = parse(doc)
    if not 0.05 <= precision_km <= 100 or type(max_cells) is not int or max_cells < 8:
        raise ValueError("invalid precision or cell budget")
    speed = speed_m_s / 1000
    paths = [
        (TX[name], end) for end, choices in zip(receivers, options, strict=True) for name in choices
    ]
    starts = np.cumsum([0] + [len(choices) for choices in options[:-1]])
    frame = basis(paths, width)
    faces = np.array(
        [[[i, 0, 0], [0, j, 0], [0, 0, k]] for i, j, k in product((-1.0, 1.0), repeat=3)]
    )
    # x = speed * (age + seconds) is the largest admissible path radius.
    # At fixed physical points, the fastest allowed speed reduces both
    # the required age and the time span of the arrivals.
    span = 2 * speed * seconds
    best = bound = np.inf
    cells = leaves = 0
    pole = None
    for depth in range(28):
        if cells + len(faces) > max_cells:
            break
        pending = []
        for j in range(0, len(faces), 2048):
            batch = faces[j : j + 2048]
            centres = _unit(batch.sum(axis=1))
            far = np.min((batch * centres[:, None, :]).sum(axis=2), axis=1)
            radius = R * np.arccos(np.clip(far - 1e-14, -1, 1))
            a, b = radial_range(centres, frame)
            lo, hi = a - offset, b + offset + span
            uppers = first_common(lo + GUARD_KM, hi - GUARD_KM, starts)
            idx = int(uppers.argmin())
            if uppers[idx] < best:
                best = float(uppers[idx])
                pole = Site.from_unit(centres[idx])
            margin = radius[:, None] + GUARD_KM
            lowers = first_common(lo - margin, hi + margin, starts)
            keep = lowers < best - precision_km
            if not keep.all():
                bound = min(bound, float(lowers[~keep].min()))
            if keep.any():
                pending.append(batch[keep])
            cells += len(batch)
            leaves += int((~keep).sum())
        if not pending:
            if 3 * cells != 4 * leaves - 8:
                raise ArithmeticError("incomplete pole cover")
            result = {
                "schema": "closure-launch/1",
                "assumptions": deepcopy(doc),
                "triangles": cells,
                "leaves": leaves,
                "depth": depth,
                "decision": "excluded" if pole is None else "bounded",
            }
            if pole is None:
                return result
            if not math.isfinite(bound) or not 0 <= best - bound <= precision_km + GUARD_KM:
                raise ArithmeticError("invalid age bounds")
            lower = bound / speed - seconds
            upper = best / speed - seconds
            epoch = utc(doc["coincident_utc"])
            return {
                **result,
                "youngest_age_s": [lower, upper],
                "latest_launch_interval_utc": [
                    stamp(epoch - math.ceil(upper)),
                    stamp(epoch - math.floor(lower)),
                ],
                "example": _show(doc, pole, upper, speed, width, offset, seconds),
            }
        if 4 * sum(map(len, pending)) + cells > max_cells:
            break
        faces = _split(np.concatenate(pending))
    # Tangent or exact point constraints may never admit an interior example.
    return {
        "schema": "closure-launch/1",
        "assumptions": deepcopy(doc),
        "decision": "unresolved",
        "triangles": cells,
    }
