"""Check the field command on the real I/Q files and a deterministic artificial suite."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from fractions import Fraction as F

import numpy as np

from closure import path_model
from closure import path_record as pr
from closure import path_search as search
from closure import ray_model as rm

from . import clock_holdout, data


def simulated():
    """Arbitrary static filters, two copies and zero, one or two missing measurements."""
    rng = np.random.default_rng(22337)
    counts = Counter()
    for j in range(96):
        sep = rng.uniform(0.001, 3.14)
        clock = rng.uniform(-np.pi, np.pi)
        coeff = rng.normal(size=4) + 1j * rng.normal(size=4)
        gain = rng.normal(size=9) + 1j * rng.normal(size=9)
        tones = []
        for k, z in zip(path_model.FREQUENCIES, gain, strict=True):
            u = np.exp(1j * sep * k)
            a = z * (coeff[0] + coeff[1] * u)
            b = z * (coeff[2] + coeff[3] * u) * np.exp(1j * clock * k)
            tones.append(
                (
                    k,
                    round(1e8 * abs(a)),
                    round(1e8 * abs(b)),
                    1,
                    1,
                    round(np.angle(b / a) * 180000000 / math.pi),
                )
            )
        for _ in range(j % 3):
            tones.pop(rng.integers(len(tones)))
        result = search.check(tones, F(1, 20))
        if result["status"] != "possible" or not rm.fits(result["fit"], tones, F(1, 20)):
            raise ValueError(f"failed construction on simulated channel set {j}")
        counts[str(len(tones))] += 1
    return dict(counts)


def packets(raw):
    full = pr.measure(raw)
    q = pr.measure(raw, training=True)
    two = pr.report(q, 750, predict=True)
    return {
        "plan": two,
        "score": pr.reveal(two, raw, pr.digest(pr.canonical(two))),
        "guard": pr.report(full, 10000, guards=True),
        "relative": pr.report(full, 900),
    }


def replay(offline=True):
    raw = {
        k: clock_holdout.acquire(k, offline=offline).read_bytes()
        for k in ("iq-b", "iq-open", "iq-a")
    }
    bundle = json.loads((data.EVIDENCE / "path-automatic.json").read_bytes())
    for k in ("guard", "relative", "plan"):
        pr.verify(bundle[k], raw["iq-b"])
    plan = bundle["plan"]
    score = pr.reveal(plan, raw["iq-b"], pr.digest(pr.canonical(plan)))
    if score != bundle["score"]:
        raise ValueError("automatic score changed")
    recorded = {}
    for site, key in zip(pr.EXAMPLES, ("iq-b", "iq-open"), strict=True):
        eg = pr.example(site)
        m = pr.measure(raw[key], frame=eg["samples"][0][0], carrier=eg["carrier_eighths"])
        if any(m[k] != eg[k] for k in ("channels", "samples", "carrier_eighths", "rate")):
            raise ValueError("packaged data changed")
        # Test the shipped estimator afresh. A different valid certificate is fine.
        result = pr.report(pr.measure(raw[key]), 900)
        recorded[site] = search.interpretation(result["comparison"])
    alignment = pr.measure(raw["iq-a"])["placement"]["status"]
    return {
        "schema": "closure-path-reader/1",
        "usable_example_tones": 18,
        "automatic_9_percent": recorded,
        "third_file": alignment,
        "strongest_automatic": {
            "guard": search.interpretation(bundle["guard"]["comparison"]),
            "selected_khz": plan["design"]["selected_khz"],
            "status": score["status"],
            "ratio": score["amplitude_ratio"],
        },
        "simulated_channels": simulated(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    data.write(data.EVIDENCE / "path-reader.json", replay(args.offline))
