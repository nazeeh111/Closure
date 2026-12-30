"""Post-reveal joint magnitude and phase limits for the ten early receiver steps."""

from __future__ import annotations

import json
from itertools import combinations

from closure import phasor_error as disk

from . import data


def plans():
    for label, name in (("target", "outcome"), ("pilot", "prediction")):
        packet = json.loads((data.EVIDENCE / f"comb-{name}.json").read_bytes())
        for step in packet[label]["measurement"]["steps"][:5]:
            rows = disk.pairs(step)
            for basis in ("guard", "relative"):
                cells = (
                    rows if basis == "guard" else [(k, a, b, a, b, p) for k, a, b, g, h, p in rows]
                )
                for loss in range(1 + int(step["step"] == 0)):
                    for selected in combinations(cells, len(cells) - loss):
                        yield label, step["step"], basis, selected


def study(verbose=False):
    out = []
    for label, index, basis, selected in plans():
        proof = disk.solve(selected, limit=10000)
        if verbose:
            print(
                label,
                index,
                basis,
                proof["frequencies_hz"],
                proof["lower"],
                proof["upper"],
                len(proof["excluded_intervals"] or []),
                flush=True,
            )
        out.append({"source": label, "step": index, "basis": basis, "result": proof})
    return {
        "schema": "closure-phasor-study/1",
        "scope": "post-reveal conditional error bounds",
        "plans": out,
    }


if __name__ == "__main__":
    data.write(data.EVIDENCE / "phasor-study.json", study(True))
