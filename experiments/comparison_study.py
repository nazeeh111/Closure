"""Construct actual counterexamples to the public comparison examples.

A mark called 'questioned' is an adversarial test choice, never an allegation
against the observatory or an alteration of the archived source.
"""

from __future__ import annotations

import csv
import io
from fractions import Fraction as F

from closure import comparison

from . import compare_lab, data


def study():
    summary = {}
    out = io.StringIO(newline="")
    csvout = csv.writer(out, lineterminator="\n")
    csvout.writerow(["group", "id", "status", "possible_order", "challenge_order"])
    for item, solution, _raw in compare_lab.build():
        key = item["key"]
        table = item["table"]
        challenge = solution["breakdown"]
        summary[key] = {
            k: solution[k]
            for k in (
                "rows",
                "eligible",
                "seen",
                "scored",
                "scheduled",
                "observed",
                "limits",
                "favorable",
                "decision",
            )
        }
        if not challenge:
            continue
        chosen = set(challenge["rows"])
        if (
            challenge["minimum"] != challenge["sufficient"]
            or len(chosen) != challenge["sufficient"]
        ):
            raise ValueError("example threshold did not close")
        rows = [r[:] for r in table["rows"]]
        for i in chosen:
            if rows[i][4] is None:
                raise ValueError("cannot challenge a preexisting gap")
            rows[i][4] = None
        result = comparison.solve({**table, "rows": rows})
        side = int(solution["decision"] == "b")
        if (1 - 2 * side) * F(result["limits"][side]) >= 0:
            raise ValueError("the proposed challenge did not strictly reverse this case")
        summary[key].update(
            minimum_changes=len(chosen),
            challenge_limits=result["limits"],
            challenged_keys=[table["rows"][i][:2] for i in sorted(chosen)],
        )
        if key == "oregon":
            for i, (g, d, a, b, y, *_times) in enumerate(table["rows"]):
                if a is None or b is None:
                    continue
                label = "questioned" if i in chosen else "gap" if y is None else "fixed"
                csvout.writerow(
                    [g, d, label, solution["examples"][side][i], result["examples"][side][i]]
                )
    return {"schema": "closure-comparison-study/1", "results": summary}, out.getvalue().encode()


def verify():
    obj, body = study()
    if (data.EVIDENCE / "comparison-witness.csv").read_bytes() != body:
        raise ValueError("adversarial order changed")
    return obj


if __name__ == "__main__":
    obj, body = study()
    path = data.EVIDENCE / "comparison-witness.csv"
    if path.exists():
        if path.read_bytes() != body:
            raise ValueError("witness file already exists with different bytes")
    else:
        with path.open("xb") as f:
            f.write(body)
    data.write(data.EVIDENCE / "comparison-study.json", obj)
