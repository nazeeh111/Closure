"""Three rival virtual-height explanations and predictions at different ranges."""

from __future__ import annotations

import math
from statistics import median

from closure.geometry import C, R, Site

from .echo_files import GRIDS, RESERVED, SOURCE, catalog

MODES = ("two_minus_one", "F_minus_E", "three_minus_one")
GROUND = "EL09nn"
E_HEIGHT = 105.0
AUSTIN_TIMES = tuple(range(14 * 60 + 20, 20 * 60 + 11, 10))


def minute(stamp):
    h, m = int(stamp[:2]), int(stamp[2:])
    if len(stamp) != 4 or not stamp.isdigit() or h >= 24 or m >= 60:
        raise ValueError("expected four-digit UTC hour and minute")
    return 60 * h + m


def hhmm(t):
    return f"{t // 60:02d}{t % 60:02d}"


def distance(role):
    return Site.grid(GROUND).distance(Site.grid(GRIDS[role.split("-")[0]]))


def length(km, height, hops):
    # Algebraically the chord law of cosines, avoiding subtraction near zero distance.
    s = math.sin(km / (4 * hops * R))
    return 2 * hops * math.sqrt(height * height + 4 * R * (R + height) * s * s)


def delay(km, h, mode):
    low, high = {
        "two_minus_one": ((h, 1), (h, 2)),
        "F_minus_E": ((E_HEIGHT, 1), (h, 1)),
        "three_minus_one": ((h, 1), (h, 3)),
    }[mode]
    return (length(km, *high) - length(km, *low)) * 1e9 / C


def height(km, value, mode):
    if not 0 <= km < 800 or not 1100 <= value <= 2800:
        raise ValueError("outside the model study")
    lo, hi = 0.0, 800.0
    if not delay(km, lo, mode) < value < delay(km, hi, mode):
        raise ValueError("no root in the search range")
    for _ in range(50):
        h = (lo + hi) / 2
        if delay(km, h, mode) < value:
            lo = h
        else:
            hi = h
    h = (lo + hi) / 2
    if abs(delay(km, h, mode) - value) > 1e-6:
        raise ValueError("height inversion failed")
    return h


def invert(d):
    return {m: height(distance(SOURCE), d, m) for m in MODES}


def previous(source, t):
    # Disallow a same-minute or two-minute match, and stale observations.
    return max(
        (
            k
            for k, row in source.items()
            if row["spacing_us"] is not None and 3 <= t - minute(k) <= 15
        ),
        default=None,
    )


def prediction(source, t, km):
    key = previous(source, t)
    if not key:
        return None
    spacing = source[key]["spacing_us"]
    heights = invert(spacing)
    result = {
        "source": key,
        "minutes": t - minute(key),
        "same_us": spacing,
        "heights_km": {m: round(h, 6) for m, h in heights.items()},
    }
    if km is not None:
        result["delays_us"] = {m: round(delay(km, h, m), 6) for m, h in heights.items()}
    return result


def forecasts(training):
    source = training["labels"]
    inputs = catalog()
    if set(source) != set(inputs[SOURCE]) or set(training["prefix"]) != set(source):
        raise ValueError("development coverage changed")
    supported = [x["spacing_us"] for x in source.values() if x["spacing_us"] is not None]
    common = median(supported)
    heights = invert(common)
    out = {}
    for role in RESERVED:
        km = distance(role)
        out[role] = {
            "distance_km": round(km, 6),
            "fixed_us": round(delay(km, heights[MODES[0]], MODES[0]), 6),
            "files": {k: prediction(source, minute(k), km) for k in inputs[role]},
        }
    return {
        "ground_grid": GROUND,
        "reference_E_km": E_HEIGHT,
        "source_median_us": round(common, 6),
        "source_distance_km": round(distance(SOURCE), 6),
        "fixed_km": round(heights[MODES[0]], 6),
        "radios": out,
        "austin": {hhmm(t): prediction(source, t, None) for t in AUSTIN_TIMES},
    }
