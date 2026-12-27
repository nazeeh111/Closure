"""Deterministic packet-level simulator. Truth is never input to the estimator."""

from __future__ import annotations

import numpy as np

from .geometry import C
from .network import Plan
from .radio import Reading
from .waves import predict


def example():
    stations = {
        "juniper": "EN34",
        "flint": "EM15",
        "mill": "EN50",
        "pine": "EM73",
        "quarry": "FN21",
    }
    paths = {}
    for station, grid in stations.items():
        for beacon, hz in (("WWV", 10_000_000), ("CHU", 7_850_000)):
            paths[station + "-" + beacon] = {
                "station": station,
                "grid": grid,
                "clock": "main",
                "error": "fractional",
                "beacon": beacon,
                "carrier_hz": hz,
                "port": "I",
                "floor_hz": 0.006 if station != "quarry" else 0.018,
                "gain": 1.0,
                "delay_s": 0,
            }
    return Plan(
        {
            "format": "closure/1",
            "id": "simulated",
            "start_utc": "2026-01-01T00:00:00Z",
            "seconds": 60,
            "epochs": 144,
            "origin": "EN20",
            "paths": paths,
            "search": {
                "period_min": [30, 36, 42, 48, 54, 60],
                "speed_m_s": [150, 225, 300, 450, 600, 900],
                "azimuth_deg": list(range(0, 360, 15)),
                "height_km": [260],
                "hops": [1, 2],
            },
        }
    )


TRUTH = {
    "period_min": 48,
    "speed_m_s": 450,
    "azimuth_deg": 165,
    "height_km": 260,
    "hops": 1,
    "representative": [7.0, -3.0],
}


def simulate(plan, seed=71, *, world=TRUTH, drop=0.15, random_walk=6.0, outage=True, split=0.035):
    rng = np.random.default_rng(seed)
    receivers = sorted({p["station"] + "/" + p["clock"] for p in plan.paths.values()})
    senders = sorted({p["carrier_hz"] for p in plan.paths.values() if p["beacon"] != "REF"})

    def walk(keys):
        return {k: np.cumsum(rng.normal(size=plan.epochs)) * random_walk for k in keys}

    rx, tx, lo = walk(receivers), walk(senders), walk(receivers)
    t = (np.arange(plan.epochs) + 0.5) * plan.seconds
    air = predict(list(plan.paths.values()), plan.origin, world, t)
    for j in range(plan.epochs):
        for i, (key, p) in enumerate(plan.paths.items()):
            if rng.random() < drop or (outage and 36 <= j < 54 and p["station"] == "pine"):
                continue
            c = p["station"] + "/" + p["clock"]
            f = p["carrier_hz"]
            error = rx[c][j] - (0 if p["beacon"] == "REF" else tx[f][j])
            if p["error"] == "affine":
                error += lo[c][j] * 1e7 / f
            hz = -(air[j, i] + error) * f / C + rng.normal() * p["floor_hz"]
            obs = (
                Reading(float(hz), p["floor_hz"], "ok")
                if rng.random() > split
                else Reading(None, None, "split")
            )
            yield plan.packet(key, plan.start + j * plan.seconds, obs, 0.1)
