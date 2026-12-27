"""Exploratory cross-receiver transfer after the clocks have been aligned."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .data import EVIDENCE, write
from .paired import streams
from .power import label, predict_voltage, summary

DAYS = ("2024-04-08", "2024-05-10", "2024-05-11")


def compare(x, rec, beat):
    """One middle 20 s interval per minute. Use the other receiver for all labels."""
    slope = -beat / (1000 + beat)
    a, b = x[:, 4], x[:, 9]
    pred = [None] * 1440
    labels = {name: [None] * 1440 for name in ("aligned", "uncorrected", "shifted")}
    for i in range(120, 1440 - 7):
        # At most 0.05 s mismatch, with no interpolation of complex phase.
        lag = round(10 * (rec["if_initial_lag_s"] + slope * (60 * i + 30)))
        if abs(lag) > 200:
            continue
        pred[i] = predict_voltage(a[i, 200:400])
        labels["aligned"][i] = label(b[i, 200 + lag : 400 + lag])
        labels["uncorrected"][i] = label(b[i, 200:400])
        labels["shifted"][i] = label(b[i + 7, 200 + lag : 400 + lag])
    out = {"opportunities": 1440 - 7 - 120}
    for name, truth in labels.items():
        for strong in (False, True):
            r = summary(pred, truth, strong=strong)
            r["scheduled"] = out["opportunities"]
            out[name + ("_strong" if strong else "")] = r
    # Conditioning on the intersection makes a comparison fairer but also more selective.
    for control in ("uncorrected", "shifted"):
        use = [
            j
            for j in range(len(pred))
            if "difference_hz" in (pred[j] or {})
            and labels["aligned"][j] is not None
            and labels[control][j] is not None
        ]
        stats = {"n": len(use)}
        for key in ("aligned", control):
            error = [abs(pred[j]["difference_hz"] - labels[key][j][0]) for j in use]
            stats[key + "_median_hz"] = float(np.median(error)) if error else None
            stats[key + "_within"] = sum(e <= 0.0375 + 1e-12 for e in error)
        out["against_" + control] = stats
    return out


def on_day(x, rec):
    r = json.loads((EVIDENCE / "forecast.json").read_text())
    return compare(x, rec, r["receiver_transfer"]["prediction_hz"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    raw = {}
    for d in DAYS:
        x = streams(d, "hardware" if d == DAYS[0] else "storm")
        raw[d] = on_day(x, json.loads((EVIDENCE / (d + ".json")).read_text()))
    write(a.out, raw)
