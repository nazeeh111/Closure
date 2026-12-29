"""Exercise the general comparison engine on private local 012 data, aggregate only."""

from __future__ import annotations

import csv
import io
import json
from fractions import Fraction as F

from closure import comparison, comparison_io

from . import data
from . import ion_audit as audit


def table(inputs, profile, s, band):
    low = band == "low"
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["id", "group", "forecast", "baseline", "observed"])
    for t in audit.LOW if low else audit.HIGH:
        for d in audit.TEST:
            p = inputs[d, t]
            a = p[s]
            y = profile(d, s, t)
            # Scale to integer billionths; only order matters. The rival is
            # negative occurrence for height and for the exploratory foF2 test.
            writer.writerow(
                [
                    d,
                    audit.key(t),
                    a["hF2" if low else "foF2"] if a else None,
                    -p["echo_fraction"] if p["echo_fraction"] is not None else None,
                    y[0 if low else 2] if y else None,
                ]
            )
    return comparison_io.parse(buffer.getvalue().encode(), title=f"{s} {band}")[0]


def study():
    m, f, r, files = audit.inputs()
    x, _, _ = audit.audit_source(files, m, f)
    y = audit.archive(files, audit.TEST, r["target_qc"])
    expected = json.loads((data.EVIDENCE / "ion-contrast.json").read_bytes())["results"]
    summary = {}
    for s in audit.STATIONS:
        result = {}
        for band in ("low", "high"):
            doc = table(x, y, s, band)
            answer = comparison.solve(doc)
            comparison_type = expected[s]["comparisons"][band]
            q = (
                comparison_type["hF2"]["registered_rival"]
                if band == "low"
                else comparison_type["foF2"]["reversed_rival"]
            )
            den = 2 * q["total_pairs"]
            audit.equal(
                answer["limits"], [str(F(q[k], den)) for k in ("min2", "max2")], "general limits"
            )
            audit.equal(
                answer["observed"], str(F(q["difference2"], 2 * q["pairs"])), "measured comparison"
            )
            best = answer["actions"][0]
            audit.equal(best["gain"], str(F(q["best"]["guarantee2"], den)), "best guaranteed gain")
            winners = [action for action in answer["actions"] if action["gain"] == best["gain"]]
            ids = [tuple(doc["rows"][action["row"]][:2]) for action in winners]
            audit.equal(len(ids), q["best"]["equal_best"], "recovery tie count")
            audit.equal((q["best"]["issue"], q["best"]["day"]) in ids, True, "recovery choice")
            result[band] = {
                "forecast_pairs": answer["scheduled"],
                "observed_pairs": answer["scored"],
                "decision": answer["decision"],
                "limits": answer["limits"],
                "one_error": answer["stress"]["limits"],
                "next_gain": best["gain"],
                "best_candidates": len(winners),
            }
        summary[s] = result
    return {"schema": "closure-ion-tool/1", "results": summary}


if __name__ == "__main__":
    data.write(data.EVIDENCE / "compare-ion.json", study())
