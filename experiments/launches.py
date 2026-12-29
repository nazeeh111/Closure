"""Post-reveal limits on source age and timing information for the eight paths."""

from __future__ import annotations

from closure.geometry import Site
from closure.launch import latest
from closure.ring_plan import TX

from .circles import SPEC, select
from .data import EVIDENCE, digest, write


def universal(doc):
    """Choose a simple pole after search. Only endpoint distances are needed."""
    pole = Site(71.86, -117.41)
    left, right = 3750, 3796
    result = []
    for row in doc["paths"]:
        tx = "CHU" if "CHU" in row["transmitters"] else ("WWV" if row["node"] == "29" else "WWVH")
        rx = Site.grid(row["grid"])
        dist = [pole.distance(TX[tx].at(rx, f)) for f in (0.4, 0.6)]
        if min(dist) >= left or max(dist) <= right:
            raise ValueError("endpoint distances no longer straddle the target interval")
        result.append({"node": row["node"], "from": tx, "endpoints_km": dist})
    return {
        "pole_deg": [pole.lat, pole.lon],
        "nominal_common_interval_km": [left, right],
        "common_interval_km_if_connected_within_10_km": [left + 10, right - 10],
        "paths": result,
    }


def study():
    doc = select()
    cases = {
        "middle": {"half_span": 0.0},
        "default": {},
        "wide": {"half_span": 0.25},
        "no_displacement": {"position_km": 0.0},
        "perfect": {"position_km": 0.0, "timing_s": 0.0},
        "eight_seconds": {"timing_s": 8.0},
        "slow": {"fastest_m_s": 200.0},
    }
    out = {}
    for name, updates in cases.items():
        result = latest({**doc, **updates})
        if result["decision"] != ("excluded" if name == "middle" else "bounded"):
            raise ValueError("expected a decisive launch calculation")
        del result["assumptions"]["paths"]
        out[name] = result
    # Preserve full precision of fractions. A few millimetres of path distance
    # already shift the slow-front reconstruction by ten microseconds.
    return {
        "status": "post-reveal, hypothetical geometry",
        "assumptions_sha256": digest(SPEC),
        "source_score_sha256": digest(EVIDENCE / "flash-scores.json"),
        "cases": out,
        "common_interval": universal(doc),
    }


if __name__ == "__main__":
    write(EVIDENCE / "launch.json", study())
