"""After-reveal study of mixtures of stationary amateur path distributions."""

from __future__ import annotations

import json
from fractions import Fraction as F
from itertools import pairwise

from closure import mix_design, mixture, profile_count, spot_path

from . import data, spot_study

CUTS = {
    3: (0, 50, 70, 100),
    4: (0, 35, 55, 75, 100),
    5: (0, 35, 45, 55, 70, 100),
}
UNION = tuple(sorted({v for cut in CUTS.values() for v in cut}))
PACK = data.ROOT / "src" / "closure" / "mixview" / "profiles.json"
BASE = F(1, 50)


def tables(*, offline=True):
    """Seven coarse, contiguous range totals per panel and quarter."""
    spot_study.check_public(True)
    before = json.loads(spot_study.SECOND.read_bytes())
    records = {}
    for day in spot_study.HELD:
        path = spot_study.acquire(day, offline)
        if data.digest(path) != before["digests"][day]:
            raise ValueError("source changed")
        raw = path.read_bytes()
        by_panel = {}
        for key in ("A", "B"):
            matrix = spot_path.panel(raw, key)
            by_panel[key] = [[sum(row[a:b]) for a, b in pairwise(UNION)] for row in matrix]
        records[day] = by_panel
    return {
        "schema": "closure-range-groups/1",
        "bands": {str(k): [400 + 20 * j for j in z] for k, z in CUTS.items()},
        "edges": [400 + 20 * j for j in UNION],
        "quarters": records,
    }


def grouped(values, k):
    pairs = [(UNION.index(i), UNION.index(j)) for i, j in pairwise(CUTS[k])]
    return [[sum(row[l:r]) for l, r in pairs] for row in values]


def study():
    raw = json.loads(PACK.read_bytes())
    out = {"schema": "closure-profile-study/1", "counts": data.digest(PACK), "dates": {}}
    for day, views in raw["quarters"].items():
        out["dates"][day] = {}
        for side, signals in views.items():
            rank = {}
            for k in CUTS:
                report = profile_count.solve(grouped(signals, k))
                if not report["attaining"]:
                    raise ValueError("no upper model")
                rank[str(k)] = report
            counts = grouped(signals, 3)
            pts = list(map(mixture.observed, counts))
            check = mixture.minimum(pts)
            if check["low"] != check["high"] or check["high"] != rank["3"]["lower"]:
                raise ValueError("triangle and dual bound disagree")
            chosen = mixture.triples(pts)
            example = mixture.maximum_inliers(pts, BASE)
            result = {
                "rank": rank,
                "triangle": check,
                "three_rows": chosen,
                "at_two_percent": example,
            }
            if day == spot_study.HELD[0]:
                i, j, z = chosen["indices"]
                if [i, j, z] != [14, 20, 26]:
                    raise ValueError("unexpected inspection times")
                history = [pts[i], pts[j]]
                n = sum(counts[z])
                plan = mix_design.options(history, n, BASE)
                tests = [
                    mix_design.completion(history, n, BASE, {band: v})
                    for band, v in enumerate(counts[z])
                ]
                result["query"] = {"earlier": [i, j], "later": z, "plan": plan, "replies": tests}
            out["dates"][day][side] = result
    return mixture.encode(out)


if __name__ == "__main__":
    data.write(PACK, tables())
    data.write(data.EVIDENCE / "profile-study.json", study())
