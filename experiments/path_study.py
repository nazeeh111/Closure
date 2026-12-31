"""After reveal, which single discarded tone allows two delayed copies?"""

from __future__ import annotations

import json
from fractions import Fraction as F

from closure import path_model, phasor_error, ray_model

from . import data, ray_study

CANDIDATES = data.HERE / "path-candidates.json"
RESULT = data.EVIDENCE / "path-study.json"


def measurements(site="target", level=1):
    step = ray_study.record(site)["steps"][level - 1]
    tones = phasor_error.pairs(step)
    results = json.loads(ray_study.SCORES.read_bytes())["outcomes"]
    for r in results:
        if r["site"] == site and r["level"] == level and r["usable"]:
            v = path_model.pair(r["khz"], r["first"], r["second"])
            if not v:
                raise ValueError("inconsistent coverage")
            tones.append(v)
    tones.sort()
    if tuple(z[0] for z in tones) != path_model.FREQUENCIES:
        raise ValueError("expected nine complete measurements")
    return tones


def study(*, progress=False):
    q = json.loads(CANDIDATES.read_bytes())
    observations = measurements()
    results = []
    for row in q["cases"]:
        case = path_model.certify(observations, row)
        if progress:
            print(
                "PASS",
                case["basis"],
                case["omit_khz"],
                case["excluded"],
                case["possible"],
                flush=True,
            )
        results.append(case)
    answers = {}
    for basis, tests in [("relative", [750, 900, 1000]), ("guard", [10000])]:
        subset = [r for r in results if r["basis"] == basis]
        answers[basis] = {str(t): path_model.diagnose(subset, t) for t in tests}
    triple = {"relative": 409, "guard": 4600}
    for basis, n in triple.items():
        if not path_model.three_fits(
            q["three"][basis], observations, F(n, 10000), guards=basis == "guard"
        ):
            raise ValueError("three-copy construction failed")
    for level in (1, 2, 4):
        if not ray_model.fits(q["pilot"][str(level)], measurements("pilot", level), F(1, 100)):
            raise ValueError("pilot construction failed")
    return {
        "schema": "closure-paths/1",
        "cases": results,
        "decisions": answers,
        "three_upper": triple,
        "pilot_upper": 100,
        "data": {
            str(p.relative_to(data.ROOT)): data.digest(p)
            for p in (
                CANDIDATES,
                ray_study.SCORES,
                data.EVIDENCE / "comb-outcome.json",
                data.EVIDENCE / "comb-prediction.json",
            )
        },
    }


if __name__ == "__main__":
    data.write(RESULT, study(progress=True))
