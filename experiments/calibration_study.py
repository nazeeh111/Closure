"""Calibration design and deterministic checks on the reference noise of 8 April."""

from __future__ import annotations

import numpy as np

from closure import calibration as bench
from closure import sounder

from . import echo_files as files
from .data import EVIDENCE, write
from .dispersion import filter_signal
from .echo_observe import numeric


def signals():
    x = sounder.resample(*sounder.audio(files.file(files.TX_REF, "reference")))
    a = round(13.3545 * 8000)
    b = a + 10 * 1536
    ref = x[a - 640 : b + 640]
    for name in bench.responses():
        if name == "flat":
            y = ref
        else:
            pole, order = name.split("/")
            y = filter_signal(ref, float(pole), int(order))
        pair = np.stack([ref, y], axis=1)
        raw = np.rint(pair * (30000 / np.max(abs(pair)))).astype("<i2")
        yield name, raw[640:-640].copy()


def study():
    models = bench.responses()
    designs = {"nominal_3": bench.design(models, 3, loss=False)}
    for n in range(3, 7):
        designs["loss_" + str(n)] = bench.design(models, n)
    best = designs["loss_6"]
    selected = best["hz"]
    checks = {}
    for key, raw in signals():
        obs = bench.transfer(*(raw.T / 32768.0), 8000, selected)
        estimates = {k: r["transfer"] for k, r in obs.items()}
        errors = {
            str(k): abs(float(np.angle(v / models[key][bench.GRID.index(k)])))
            for k, v in estimates.items()
        }
        cases = {}
        for missing in [None, *selected]:
            result = bench.classify({k: v for k, v in estimates.items() if k != missing}, models)
            cases[str(missing)] = {
                "nearest": result["nearest"],
                "residual": result["residual_rad"][key],
                "next_best": min(v for k, v in result["residual_rad"].items() if k != key),
            }
        checks[key] = {
            "cases": cases,
            "phase_errors": errors,
            "minimum_coherence": min(s["coherence"] for s in obs.values()),
        }
    return numeric(
        {
            "source": files.TX_REF,
            "description": "simulation with the archived technical signal as input",
            "designs": designs,
            "quantized_estimates": checks,
        }
    )


if __name__ == "__main__":
    result = study()
    print(result["designs"], flush=True)
    for k, r in result["quantized_estimates"].items():
        print(
            k, sum(v["nearest"] == k for v in r["cases"].values()), max(r["phase_errors"].values())
        )
    write(EVIDENCE / "calibration.json", result)
