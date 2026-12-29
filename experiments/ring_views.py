"""Cache spherical examples for the two additional path ranges in the offline lab."""

from __future__ import annotations

import json
import math

from closure.ring_plan import plan

from .circles import select
from .data import EVIDENCE, write
from .ring_check import recalculate


def pack(doc):
    paths = [int(p["node"]) for p in doc["assumptions"]["paths"]]
    half = doc["assumptions"]["half_span"]
    out = []
    for r in doc["assignments"]:
        w = r["witness"]
        row = {
            "half_span": half,
            "paths": [[k, r["transmitters"][str(k)]] for k in paths],
            "lower_km": r["nominal_lower_km"],
            "upper_km": r["nominal_upper_km"],
            "witness": w,
        }
        recalculate(row)
        out.append(
            {
                "lower": math.floor(row["lower_km"] * 1000) / 1000,
                "upper": math.ceil(row["upper_km"] * 1000) / 1000,
                "pole": [round(x, 8) for x in w["pole_deg"]],
                "radius": round(w["common_radius_km"], 6),
                "fractions": [round(x, 8) for x in w["fractions"]],
                "transmitters": [p[1] for p in row["paths"]],
            }
        )
    if len(out) != 64:
        raise ValueError("need all six transmitter choices")
    return out


def study():
    doc = select()
    r = json.loads((EVIDENCE / "circles.json").read_bytes())
    out = {"10": pack(r["survey"])}
    for h in (0, 25):
        out[str(h)] = pack(plan({**doc, "half_span": h / 100}))
    for h, expected in (("0", 0), ("10", 16), ("25", 64)):
        count = sum(row["upper"] + 10 <= 60 for row in out[h])
        ruled = sum(row["lower"] - 10 > 60 for row in out[h])
        if count != expected or count + ruled != 64:
            raise ValueError("identity classes changed")
    return out


if __name__ == "__main__":
    write(EVIDENCE / "circle-views.json", study())
