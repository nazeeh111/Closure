"""Explicit perturbation of the eight-second assignment, developed after review."""

from __future__ import annotations

from closure.geometry import Site
from closure.ring_plan import TX

from .circles import select
from .data import EVIDENCE, write
from .launch_check import NODES, UNIQUE, distance, vector


def study():
    doc = select()
    pole = Site(73.73, -122.13)
    fractions = (0.48657461, 0.48329570, 0.60, 0.40, 0.41971336, 0.40, 0.40, 0.56025843)
    age = 3973.5
    record = {
        "pole_deg": [pole.lat, pole.lon],
        "age_s": age,
        "speed_m_s": 1000,
        "timing_s": [9, 8],
        "position_km": [10, 11],
        "paths": [],
    }
    for path, k, original, f in zip(doc["paths"], NODES, UNIQUE, fractions, strict=True):
        tx = "WWV" if k == 14 else original
        if path["node"] != str(k) or tx not in path["transmitters"] or not 0.4 <= f <= 0.6:
            raise ValueError("unexpected assignment")
        d = pole.distance(TX[tx].at(Site.grid(path["grid"]), f))
        if abs(d - distance(vector(record["pole_deg"]), k, tx, f)) > 1e-6:
            raise ValueError("two distance calculations disagree")
        shifts = [max(-u, min(u, age - d)) for u in record["position_km"]]
        errors = [d + s - age for s in shifts]
        record["paths"].append(
            {
                "node": k,
                "from": tx,
                "fraction": f,
                "distance_km": d,
                "shift_km": shifts,
                "arrival_offset_s": errors,
            }
        )
    worst = [max(abs(row["arrival_offset_s"][j]) for row in record["paths"]) for j in (0, 1)]
    if not (8.98 < worst[0] < 8.981 and 7.98 < worst[1] < 7.981):
        raise ValueError("alternative assignment changed")
    return {**record, "max_absolute_offset_s": worst}


if __name__ == "__main__":
    write(EVIDENCE / "launch-sensitivity.json", study())
