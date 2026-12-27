"""Issue time-domain intensity predictions before calculating frequency-domain labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import h5py
import numpy as np

from closure.fringe import estimate, resolved
from closure.inputs import drf_frames, utc

from .bands import STATIONS, input_files
from .data import ROOT, digest, write

FREQUENCIES = (2.5, 3.33, 7.85, 14.67)
TOL = 0.0375
RULES = (
    "experiments/POWER.md",
    "experiments/power.py",
    "src/closure/fringe.py",
    "src/closure/inputs.py",
    "experiments/bands.json",
    "experiments/bands.py",
    "experiments/data.py",
)


def methods():
    return {p: digest(ROOT / p) for p in RULES}


def reduce_frames(station, reduction):
    files = input_files(station)
    (header,) = [p for p in files if p.name.startswith("metadata@")]
    with h5py.File(header) as h:
        (info,) = list(h.values())
        if info["callsign"][()].decode() != station:
            raise ValueError("station mismatch")
        cols = list(info["center_frequencies"][()].astype(float))
        uid = info["uuid_str"][()].decode()
    start = utc(STATIONS[station] + "T00:00:00Z")
    values = {str(f): [None] * 1440 for f in FREQUENCIES}
    for p in sorted(files):
        if not p.name.startswith("rf@"):
            continue
        for f in FREQUENCIES:
            seq = values[str(f)]
            for t, rate, x in drf_frames(p, cols.index(f), 60, uid):
                j = (t - start) // 60
                if rate != 10 or not 0 <= j < 1440 or seq[j] is not None:
                    raise ValueError("unexpected timestamp or duplicate frame")
                seq[j] = reduction(x)
    return values


def predict_voltage(x):
    power = abs(np.asarray(x, complex)) ** 2
    if np.max(power) >= 0.999**2:
        return {"status": "clipped"}
    r = estimate(power, 10)
    return {k: round(v, 8) if isinstance(v, float) else v for k, v in r.items()}


def predict_first(minute):
    # Do not let even a quality gate see the unused part of this minute.
    return predict_voltage(minute[:200])


def label(x):
    if np.max(abs(x)) >= 0.999:
        return None
    r = resolved(x, 10)
    return [round(r["difference_hz"], 8), round(r["power_ratio"], 8)] if r else None


def both_labels(minute):
    return [label(minute[:200]), label(minute[400:])]


def issue():
    preds = {}
    for s in STATIONS:
        preds[s] = reduce_frames(s, predict_first)
        for f, seq in preds[s].items():
            print(s, f, "issued", sum("difference_hz" in (r or {}) for r in seq), flush=True)
    return {"methods": methods(), "predictions": preds}


def constant_hits(truth):
    """Most points inside any interval of width twice the tolerance."""
    a = np.sort(truth)
    return int(max(np.searchsorted(a, a + 2 * TOL + 1e-12, side="right") - np.arange(len(a))))


def summary(predict, truth, *, strong=False):
    ok = np.array(
        [
            bool(r and "difference_hz" in r and (not strong or r["status"] == "strong"))
            for r in predict
        ]
    )
    valid = np.array([r is not None for r in truth])
    match = np.flatnonzero(ok & valid)
    n = len(match)
    out = {
        "scheduled": len(predict),
        "issued": int(ok.sum()),
        "labels": int(valid.sum()),
        "paired": n,
        "censored_issued": int(ok.sum()) - n,
        "favorable": None,
    }
    if not n:
        return out
    x = np.array([predict[i]["difference_hz"] for i in match])
    y = np.array([truth[i][0] for i in match])
    err = abs(x - y)
    hits = int(np.sum(err <= TOL + 1e-12))
    hours = int(np.sum(np.bincount(match // 60) >= 10))
    controls = [
        int(np.sum(abs(np.roll(x, s) - y) <= TOL + 1e-12))
        for j in range(1, 32)
        if 0 < (s := round(n * j / 32)) < n
    ]
    displaced = float(np.median(controls)) if controls else None
    constant = constant_hits(y)
    out.update(
        hits=hits,
        fraction=hits / n,
        hours_with_10_matches=hours,
        median_ae_hz=float(np.median(err)),
        mean_ae_hz=float(np.mean(err)),
        best_constant_hits=constant,
        median_shifted_hits=displaced,
    )
    if n >= 60 and hours >= 3:
        out["favorable"] = hits - max(displaced, constant) >= 0.1 * n
    differences = [
        abs(predict[i]["two_tone_power_ratio"] - truth[i][1])
        for i in match
        if predict[i]["two_tone_power_ratio"] is not None
    ]
    out["power_ratios"] = len(differences)
    if differences:
        out["ratio_median_ae"] = float(np.median(differences))
    return out


def reveal(path, sha):
    if digest(path) != sha:
        raise ValueError("wrong power forecast digest")
    doc = json.loads(path.read_text())
    if doc["methods"] != methods():
        raise ValueError("power method changed")
    out = {}
    for s in STATIONS:
        out[s] = {}
        for f, rows in reduce_frames(s, both_labels).items():
            scores = {"labels": rows}
            preds = doc["predictions"][s][f]
            for k, key in enumerate(("same", "later")):
                target = [r[k] if r else None for r in rows]
                scores[key] = summary(preds, target)
                scores[key + "_strong"] = summary(preds, target, strong=True)
                print(s, f, key, scores[key], flush=True)
            out[s][f] = scores
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", choices=["issue", "score"])
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--receipt", type=Path)
    p.add_argument("--sha256")
    a = p.parse_args()
    if a.task == "issue":
        write(a.out, issue())
    elif not a.receipt or not a.sha256:
        p.error("score requires the published --receipt and --sha256")
    else:
        write(a.out, reveal(a.receipt, a.sha256))
