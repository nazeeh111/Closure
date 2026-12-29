"""Verify the phase plans with 9 quantized response pairs and all permitted omissions."""

from __future__ import annotations

import argparse
import wave
from itertools import combinations
from pathlib import Path

import numpy as np

from closure import calibration as c

from . import calibration_study
from .data import EVIDENCE, write
from .echo_observe import numeric


def checks():
    library = c.responses()
    groups = {}
    for key, raw in calibration_study.signals():
        models = {}
        for count in (0, 1, 2):
            plan = c.optimal_plan(count)
            selected = plan["hz"]
            obs = c.transfer(*(raw.T / 32768), c.RATE, selected)
            errors = [
                abs(float(np.angle(r["transfer"] / library[key][c.GRID.index(f)])))
                for f, r in obs.items()
            ]
            misses = []
            results = []
            for n in range(count + 1):
                for omit in combinations(selected, n):
                    y = {f: r["transfer"] for f, r in obs.items() if f not in omit}
                    decision = c.weighted(y, library)
                    if decision["nearest"] != key:
                        misses.append(list(omit))
                    v = decision["weighted_residual_rad"]
                    results.append((v[key], min(z for name, z in v.items() if name != key)))
            size = max(errors)
            models[str(count)] = {
                "trials": len(results),
                "misclassified": misses,
                "worst_phase_error_rad": size,
                "inside_bound": size < plan["lower_units"] / plan["units_per_radian"],
                "max_matching_residual": max(v[0] for v in results),
                "min_competing_residual": min(v[1] for v in results),
                "minimum_coherence": min(v["coherence"] for v in obs.values()),
            }
        groups[key] = models
    return numeric(
        {
            "meaning": "Known digital filters on a common technical reference burst with 16-bit quantization",
            "responses": groups,
        }
    )


def stereo_example(path):
    """Give a paired calibration WAV to a local user after loading the pinned reference."""
    name, raw = next((k, q) for k, q in calibration_study.signals() if k == "0.8/4")
    with path.open("xb") as target, wave.open(target, "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(c.RATE)
        f.writeframes(raw.tobytes())
    return name


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--example", type=Path)
    a = cli.parse_args()
    if a.example:
        print(stereo_example(a.example))
    else:
        d = checks()
        for k, group in d["responses"].items():
            print(
                k,
                [
                    (
                        q["trials"],
                        len(q["misclassified"]),
                        q["inside_bound"],
                        q["worst_phase_error_rad"],
                    )
                    for q in group.values()
                ],
            )
        write(EVIDENCE / "optimal-calibration.json", d)
