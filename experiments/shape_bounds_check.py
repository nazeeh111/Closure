"""Alternate proof of the largest joint support, from phase collisions.

Fix any feasible subset containing two or more distinct frequency indices.
As phase slope varies, a shortest covering arc for this subset has affine,
nonconstant width while its endpoints keep their order. A minimum occurs at
a collision involving one endpoint. Test both directions from every such
collision, and sweep amplitude separately by prefix sums in gain order.
No imports from the event sweep used to make the decisions.
"""

from __future__ import annotations

import cmath
import json
import math
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

import numpy as np

if __package__:
    from .shape_check import KEEP, read, require
else:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from shape_check import KEEP, read, require

TURN = 360000
OUTPUT = Path(__file__).resolve().parents[1] / "evidence" / "shape-bounds-check.json"


def reference(label):
    old = label == "selection"
    d = read("shape-issue" if old else "shape-scores")["first" if old else "second"]

    def one(name, copy, kind, k):
        return complex(*d[name]["copies"][copy]["coefficients"][kind][k])

    result = []
    for k in KEEP:
        if label.endswith("-split"):
            name = label.removesuffix("-split")
            cells = [
                one(name, i, t, k)
                for i, t in [(0, "early"), (1, "late"), (0, "late"), (1, "early")]
            ]
        else:
            cells = [
                one(key, i, "full", k)
                for key, i in [("iq-b", 0), ("iq-open", 1), ("iq-b", 1), ("iq-open", 0)]
            ]
        z = cells[0] * cells[1] / (cells[2] * cells[3])
        result.append(
            {
                "index": k,
                "center_hz": 100 * k - 4450,
                "level_mdb": round(20000 * math.log10(abs(z))),
                "phase_mdeg": round(1000 * math.degrees(cmath.phase(z))) % TURN,
                "weakest_ppm": round(math.sqrt(76) * min(map(abs, cells))),
            }
        )
    return result


def witness(rows, report):
    w = report["witness"]
    kept = w["kept"]
    require(len(kept) == len(set(kept)) == report["kept"], "witness size")
    by_key = {r["index"]: r for r in rows}
    require([v["index"] for v in report["repairs"]] == kept, "repair missing")
    for q in report["repairs"]:
        k = q["index"]
        a = F(*q["level_change_mdb"])
        p = F(*q["phase_change_mdeg"])
        require(by_key[k]["level_mdb"] + 4 * a == F(*w["level_mdb"]), "gain fit")
        require(
            (
                by_key[k]["phase_mdeg"]
                + 4 * p
                - F(*w["intercept_mdeg"])
                - k * F(*w["slope_mdeg_per_band"])
            )
            % TURN
            == 0,
            "phase fit",
        )
        for name, value in [("level_mdb", a), ("phase_mdeg", p)]:
            require(report[name] is None or abs(value) <= report[name], "tolerance exceeded")


def blocks(rows):
    """Exact residual numerators for pairs tied on the circle."""
    k, p = np.array([(x["index"], x["phase_mdeg"]) for x in rows], dtype=np.int64).T
    ties = []
    for a, b in combinations(range(len(k)), 2):
        delta = int(k[b] - k[a])
        require(delta > 0, "unordered bands")
        ties.extend((a, delta, int(p[b] - p[a]) + TURN * j) for j in range(delta))
    for offset in range(0, len(ties), 2048):
        ids, d, rate = np.array(ties[offset : offset + 2048], dtype=np.int64).T
        m = d[:, None]
        rem = ((p - p[ids, None]) * m - (k - k[ids, None]) * rate[:, None]) % (TURN * m)
        yield rem, m


def verify(rows, reports):
    y = np.array([v["level_mdb"] for v in rows], dtype=np.int64)
    ids = np.argsort(y, kind="stable")
    ys = y[ids]
    count = len(ids)
    windows = {}
    ever = {key: set() for key in reports}
    always = {key: {x["index"] for x in rows} for key in reports}
    for name, item in reports.items():
        witness(rows, item)
        require(item["kept"] >= 2, "need a pair for the collision test")
        if item["level_mdb"] is not None:
            windows[name] = np.searchsorted(ys, ys + 8 * item["level_mdb"], side="right")
    tested = 0
    for rem, d in blocks(rows):
        tested += len(rem)
        for name, report in reports.items():
            lower = report["kept"]
            angle = report["phase_mdeg"]
            if angle is None:
                if ever[name]:
                    continue
                allowed = [np.ones((1, count), dtype=bool)]
            else:
                allowed = [rem <= 8 * angle * d, (rem == 0) | (rem >= (TURN - 8 * angle) * d)]
            for possible in allowed:
                subset = possible[possible.sum(axis=1) >= lower][:, ids]
                if not len(subset):
                    continue
                if name in windows:
                    # Try a lower amplitude endpoint at each observed value.
                    high = windows[name]
                    acc = np.zeros((len(subset), count + 1), dtype=np.int32)
                    np.cumsum(subset, axis=1, out=acc[:, 1:])
                    sizes = acc[:, high] - acc[:, :-1]
                else:
                    high = [count]
                    sizes = subset.sum(axis=1)[:, None]
                require(int(sizes.max()) <= lower, "larger feasible common set")
                r, c = np.nonzero(sizes == lower)
                for i, j in zip(r, c, strict=True):
                    positions = ids[j : high[j]][subset[i, j : high[j]]]
                    keep = {rows[pos]["index"] for pos in positions}
                    ever[name].update(keep)
                    always[name].intersection_update(keep)
    out = {}
    universe = {r["index"] for r in rows}
    for name, q in reports.items():
        require(
            len(ever[name]) >= q["kept"] and q["kept"] + q["minimum_dropped"] == count,
            "infeasible count",
        )
        require(
            sorted(always[name]) == q["always_kept"]
            and sorted(universe - ever[name]) == q["always_dropped"]
            and sorted(ever[name] - always[name]) == q["exchangeable"],
            "membership",
        )
        out[name] = [q["kept"], len(always[name]), len(ever[name])]
    return {"collisions": tested, "maximum_intersection_union": out}


def audit():
    cases = read("shape-bounds")["records"]
    require(
        set(cases) == {"held", "selection", "iq-open-split", "iq-b-split"}, "missing comparisons"
    )
    answer = {}
    for key, obj in cases.items():
        require(reference(key) == obj["contrasts"], "input contrast")
        answer[key] = verify(obj["contrasts"], obj["fits"])
    return {"schema": "closure-shape-bounds-check/1", "cases": answer}


if __name__ == "__main__":
    result = audit()
    require(json.loads(OUTPUT.read_bytes()) == result, "audit changed")
    print(
        "PASS all phase collisions, amplitude windows, repairs and membership",
        result["cases"]["held"],
    )
