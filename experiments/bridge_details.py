"""How far can the diagnostic result be extrapolated? After-reveal bounds."""

from __future__ import annotations

import json
from fractions import Fraction as F

from closure import repair, thresholds
from closure.mixture import encode

from . import bridge, data


def study():
    bridge.check_public()
    plans = json.loads(bridge.PLAN.read_bytes())["rows"]
    outcome = json.loads(bridge.OUTCOME.read_bytes())
    measured = {}
    diagnostic = set()
    for k in ("primary", "diagnostics"):
        for r in outcome[k]:
            j, y = r["row"], r["reply"]
            if measured.setdefault(j, y) != y:
                raise ValueError("shared question changed")
            if k == "diagnostics":
                diagnostic.add(j)
    rows, models, _ = bridge.initial()
    extra = []
    narrow = []
    for j, p in enumerate(plans, 1):
        if p["diagnostic"] != (j in diagnostic):
            raise ValueError("diagnostic mismatch")
        edge = repair.transfer(
            f"q{j}",
            *p["nodes"],
            F(p["donor_twice"], 2),
            measured[j],
            F(bridge.t.UNIT[p["band"]], bridge.t.DONOR),
        )
        extra.append(edge)
        if j in diagnostic:
            narrow.append(edge)
    fits = []
    for branch in models["answers"]:
        reduced = [e for e in rows if e.key not in branch["removed"]]
        fits.append(
            {
                "removed": branch["removed"],
                "before": repair.minimize(reduced),
                "after": repair.minimize(reduced + narrow),
                "expanded": repair.minimize(reduced + extra),
            }
        )
    if [s["after"]["extra"] <= F(1, 2) for s in fits] != outcome["survive"]:
        raise ArithmeticError("inconsistent tolerance profile")
    return encode(
        {
            "schema": "closure-bridge-limits/1",
            "fits": fits,
            "primary": thresholds.frontier(rows, 2),
            "with_diagnostic": thresholds.frontier(rows + narrow, 2),
            "expanded": thresholds.frontier(rows + extra, 3),
        }
    )


if __name__ == "__main__":
    q = study()
    data.write(data.EVIDENCE / "bridge-limits.json", q)
    for k in ("primary", "with_diagnostic", "expanded"):
        print(k, [(float(F(*r["extra"])), r["omitted"]) for r in q[k]["profile"]])
