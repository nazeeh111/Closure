"""A design conditional on one deliberately ambiguous, registered two-hour fit."""

import argparse
import json
from pathlib import Path

from closure.aliases import design, joint_design

from .data import EVIDENCE, write


def study():
    r = json.loads((EVIDENCE / "external-forecast.json").read_text())
    region = r["days"]["2022-01-15"]
    w = region["windows"]["18"]
    obj = {
        "beacon": "WWV",
        "period_s": 60 * w["period_min"],
        "speed_m_s": [80, 1200],
        "fractions": [0.5, 0.25, 0.75],
        "observations": [
            {"grid": s, "delay_s": v * 60, "sigma_s": 120}
            for s, v in zip(region["sites"], w["phase_delay_min_mod_period"], strict=True)
        ],
        "candidates": {
            g: {"grid": g, "sigma_s": 120}
            for g in [
                "EN34",
                "EM15",
                "EM48",
                "EN11",
                "EM65",
                "FN31",
                "EL09",
                "EN50",
                "FM18",
                "EN52",
                "FM05",
            ]
        },
    }
    return {"input": obj, "result": design(obj), "bundles": joint_design(obj)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    write(args.out, study())
