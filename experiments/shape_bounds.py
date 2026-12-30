"""How many whole frequency bands have to be unreliable to permit a scalar fit?"""

from __future__ import annotations

import json

from closure import consistency, shape

from . import data

CONDITIONS = {
    "level": (1000, None),
    "phase": (None, 5000),
    "joint": (1000, 5000),
    "looser": (2000, 15000),
    "wide": (5000, 25000),
    "rounding_guard": (1001, 5001),
}


def records():
    for label, file, field in (
        ("selection", "shape-issue", "first"),
        ("held", "shape-scores", "second"),
    ):
        packet = json.loads((data.EVIDENCE / f"{file}.json").read_bytes())[field]
        pair = shape.network(packet["iq-b"], packet["iq-open"])
        yield label, consistency.table(pair)
        if label == "held":
            for key in ("iq-open", "iq-b"):
                # Within each copy, replace the second receiver by another
                # interval of the same receiver. Identical product count.
                left, right = packet[key]["copies"]
                yield (
                    key + "-split",
                    consistency.contrasts(
                        [
                            shape.vector(left, "early"),
                            shape.vector(right, "late"),
                            shape.vector(left, "late"),
                            shape.vector(right, "early"),
                        ]
                    ),
                )


def study():
    results = {}
    for label, rows in records():
        conditions = CONDITIONS if label == "held" else {"joint": CONDITIONS["joint"]}
        reports = {}
        for name, (level, phase) in conditions.items():
            report = consistency.fit(rows, level_mdb=level, phase_mdeg=phase)
            report["repairs"] = consistency.corrections(rows, report)
            reports[name] = report
        results[label] = {"contrasts": rows, "fits": reports}
    return {
        "schema": "closure-shape-bounds/1",
        "interpretation": "post-reveal sensitivity, hypothetical per-coefficient error limits",
        "records": results,
    }


if __name__ == "__main__":
    result = study()
    for label, item in result["records"].items():
        print(
            label,
            [
                (k, r["kept"], len(r["always_kept"]), len(r["always_dropped"]))
                for k, r in item["fits"].items()
            ],
        )
    data.write(data.EVIDENCE / "shape-bounds.json", result)
