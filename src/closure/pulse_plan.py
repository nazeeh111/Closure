"""Design for a localized timing feature, allowing uncertain path position and grid extent."""

from __future__ import annotations

from functools import cache
from itertools import combinations
from math import cos, hypot, isfinite, pi, radians, sin

import numpy as np

from .geometry import BEACONS, CARRIERS, R, Site
from .inputs import utc
from .timing_bounds import profile, simultaneous


def cell_radius(tx, grid):
    """Upper bound on projected km from grid centre, including map distortion."""
    site = Site.grid(grid)
    width = 1.0 if len(grid) == 4 else 1 / 24
    # A straight segment in lat/lon has spherical length at most this bound.
    radius = radians(hypot(width / 2, width * cos(radians(max(0, abs(site.lat) - width / 2)))))
    theta = tx.direction(site)[0] + radius
    if theta >= pi - 1e-6:
        raise ValueError("a grid approaches the antipode of the projection")
    return R * radius * theta / sin(theta)


def disk_width(xy, radii, fractions):
    """Minimum spread in km for positions inside independent planar disks.

    For a direction n, allow endpoints to move inside their disks. Interval
    endpoints are envelopes of shifted sinusoids. Enumerate their crossings.
    """
    x = np.asarray(xy, float)
    radius = np.asarray(radii, float)
    a, b = map(float, fractions)
    if (
        x.ndim != 2
        or x.shape != (len(x), 2)
        or len(x) < 2
        or radius.shape != (len(x),)
        or not 0 <= a <= b <= 1
        or not np.isfinite(x).all()
        or not np.isfinite(radius).all()
        or np.any(radius < 0)
    ):
        raise ValueError("invalid disk geometry")
    points = np.vstack([a * x, b * x])
    sizes = np.r_[a * radius, b * radius]
    i, j = np.triu_indices(len(points), 1)
    delta = points[i] - points[j]
    length = np.linalg.norm(delta, axis=1)
    offset = sizes[i] - sizes[j]
    keep = (length > 1e-12) & (abs(offset) <= length + 1e-10)
    tangent = delta[keep] / length[keep, None]
    sine = np.clip(offset[keep] / length[keep], -1, 1)[:, None]
    normal = np.column_stack((-tangent[:, 1], tangent[:, 0])) * np.sqrt(1 - sine**2)
    # Antipodal bearings give equal width and cover upper-bound crossings.
    orientations = np.vstack([np.eye(2), sine * tangent + normal, sine * tangent - normal])
    projection = orientations @ x.T
    lo, hi = projection - radius, projection + radius
    closest = np.minimum(a * lo, b * lo).max(axis=1)
    farthest = np.maximum(a * hi, b * hi).min(axis=1)
    return max(0.0, float(np.min(closest - farthest)))


def _real(x):
    return type(x) in (int, float) and isfinite(x)


def _grids(values):
    if type(values) is not list or not all(isinstance(g, str) for g in values):
        raise ValueError("expected a list of Maidenhead grids")
    return [g.upper() for g in values]


def plan(obj, *, sites=1, one_loss=False):
    """Rank equal-cost designs for separating a simultaneous change from any allowed plane."""
    required = {"beacon", "carrier_hz", "grids", "candidates", "speed_m_s", "fraction", "timing_s"}
    if type(obj) is not dict or not required <= set(obj) or set(obj) - required - {"peak_utc"}:
        raise ValueError("invalid pulse design fields")
    key = obj["beacon"]
    if type(key) is not str or key not in BEACONS or obj["carrier_hz"] not in CARRIERS[key]:
        raise ValueError("unknown beacon and carrier")
    timing = obj["timing_s"]
    if not _real(timing) or not 0 <= timing <= 86400:
        raise ValueError("timing allowance must be finite and nonnegative")
    for field in ("speed_m_s", "fraction"):
        if (
            type(obj[field]) is not list
            or len(obj[field]) != 2
            or not all(_real(v) for v in obj[field])
        ):
            raise ValueError("expected a lower and upper value")
    slow, fast = obj["speed_m_s"]
    a, b = obj["fraction"]
    if not 10 <= slow <= fast <= 5000 or not 0 <= a <= b <= 1:
        raise ValueError("invalid speed band or footprint interval")
    base, candidates = map(_grids, (obj["grids"], obj["candidates"]))
    names = base + candidates
    if (
        not 3 <= len(base) <= 18
        or not 0 <= len(candidates) <= 30
        or type(sites) is not int
        or not 0 <= sites <= min(len(candidates), 2)
    ):
        raise ValueError("use 3–18 existing and up to 30 candidate grids, adding zero, one or two")
    if any(i.startswith(j) or j.startswith(i) for i, j in combinations(names, 2)):
        raise ValueError("duplicate or overlapping receiver grids")
    tx = BEACONS[key]
    pos = {g: tx.xy(Site.grid(g)) for g in names}
    radii = {g: cell_radius(tx, g) for g in names}

    @cache
    def loss(grids):
        xy = [pos[g] for g in grids]
        w = simultaneous(xy, (a, b), fastest=fast)
        lower = 500 / fast * disk_width(xy, [radii[g] for g in grids], (a, b))
        return w["error_s"], lower

    def record(add):
        grids = (*base, *add)
        exact, bound = loss(grids)
        worst = bound
        removed = None
        if one_loss:
            worst, removed = min((loss(tuple(h for h in grids if h != g))[1], g) for g in grids)
            if worst >= bound:
                worst, removed = bound, None
        return {
            "add": list(add),
            "at_centres_s": round(exact, 5),
            "grid_lower_s": round(bound, 5),
            "design_lower_s": round(worst, 5),
            "limiting_loss": removed,
            "model_boxes_disjoint": worst > 2 * timing + 1e-4,
        }

    out = {
        "schema": "closure-pulse-plan/1",
        "purpose": "Distinguish an exactly common pulse from one bounded-speed unwrapped plane",
        "one_loss": one_loss,
        "timing_s": timing,
        "current": record(()),
        "ranking": sorted(
            (record(combo) for combo in combinations(sorted(candidates), sites)),
            key=lambda r: (-r["design_lower_s"], -r["grid_lower_s"], -r["at_centres_s"], r["add"]),
        )
        if sites
        else [],
        "projected_grid_radius_km": {g: round(km, 5) for g, km in radii.items()},
    }
    if "peak_utc" in obj:
        peaks = obj["peak_utc"]
        if type(peaks) is not list or len(peaks) != len(base):
            raise ValueError("one UTC peak per existing grid required")
        clock = [utc(s) for s in peaks]
        if max(clock) - min(clock) > 86400:
            raise ValueError("the candidate features must be within one day")
        rel = np.array(clock) - clock[0]
        fit = profile([pos[g] for g in base], rel, (a, b), slowest=slow, fastest=fast)
        out["peak_fit"] = {
            "reference_utc": peaks[0],
            "observed_s": rel.tolist(),
            "common_error_s": float(np.ptp(rel) / 2),
            "plane_at_grid_centres": fit,
            "speed_m_s": float(1000 / np.linalg.norm(fit["slowness_s_km"])),
        }
    return out
