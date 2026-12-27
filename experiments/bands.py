"""Hold the entire 15 MHz channel out of the prediction process."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import h5py
import numpy as np

from closure.bands import predict15
from closure.inputs import drf_frames, utc
from closure.radio import measure

from . import data
from .data import HERE, RAW, ROOT, digest, write

BANDS = json.loads((HERE / "bands.json").read_text())
STATIONS = {"N8GA": "2024-07-26", "G4HZX": "2025-03-29"}
RULES = [
    "experiments/BANDS.md",
    "experiments/bands.json",
    "experiments/bands.py",
    "src/closure/bands.py",
    "src/closure/inputs.py",
    "src/closure/radio.py",
    "experiments/data.py",
]


def input_files(station):
    files = []
    for k, spec in BANDS.items():
        if spec["phase"] == station:
            data.check(RAW / k, spec)
            files.append(RAW / k)
    return files


def minute_grid(station, frequencies):
    files = input_files(station)
    (header,) = [p for p in files if p.name.startswith("metadata@")]
    with h5py.File(header) as h:
        (info,) = list(h.values())
        if info["callsign"][()].decode() != station:
            raise ValueError("station mismatch")
        bands = list(info["center_frequencies"][()].astype(float))
        uid = info["uuid_str"][()].decode()
    start = utc(STATIONS[station] + "T00:00:00Z")
    result = [{} for _ in range(1440)]
    for p in sorted(files):
        if not p.name.startswith("rf@"):
            continue
        for mhz in frequencies:
            # Deliberately request just the subchannel required by this phase.
            for tick, rate, x in drf_frames(p, bands.index(mhz), 60, uid):
                j = (tick - start) // 60
                if rate != 10 or not 0 <= j < 1440 or mhz in result[j]:
                    raise ValueError("unexpected timestamp or duplicate channel")
                r = measure(x, rate)
                result[j][mhz] = r.hz
    return result


def issue():
    out = {"methods": {p: digest(ROOT / p) for p in RULES}, "predictions": {}}
    for s in STATIONS:
        x = minute_grid(s, (5, 10, 20, 25))
        out["predictions"][s] = [predict15(m) for m in x]
        print(
            "issued",
            s,
            {k: sum(k in t for t in out["predictions"][s]) for k in ["affine", "low", "high"]},
            flush=True,
        )
    return out


def summary(f, y, model):
    issued = sum(model in a for a in f)
    errors = [
        (a[model] - b, a["affine"] - b)
        for a, b in zip(f, y, strict=True)
        if b is not None and model in a
    ]
    result = {"issued": issued, "paired": len(errors)}
    if errors:
        e, base = np.abs(errors).T
        result.update(
            {
                "mae_hz": float(e.mean()),
                "affine_mae_hz": float(base.mean()),
                "median_error_hz": float(np.median(e)),
                "win_fraction": float(np.mean(e < base)),
            }
        )
        if len(errors) >= 60:
            result["lower_mae"] = bool(e.mean() < base.mean())
    return result


def reveal(path, sha):
    if digest(path) != sha:
        raise ValueError("wrong forecast digest")
    doc = json.loads(path.read_text())
    if doc["methods"] != {p: digest(ROOT / p) for p in RULES}:
        raise ValueError("band method changed")
    out = {}
    for s in STATIONS:
        y = [row.get(15) for row in minute_grid(s, (15,))]
        scores = {name: summary(doc["predictions"][s], y, name) for name in ("low", "high")}
        out[s] = {
            "scores": scores,
            "available": sum(z is not None for z in y),
            "target_hz": [None if z is None else round(z, 8) for z in y],
        }
    return out


def fetch(gh):
    initial = data.CAT
    try:
        data.CAT = BANDS
        for s in STATIONS:
            data.download(s, gh)
    finally:
        data.CAT = initial


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", choices=["fetch", "issue", "score"])
    p.add_argument("--gh", action="store_true")
    p.add_argument("--out", type=Path)
    p.add_argument("--receipt", type=Path)
    p.add_argument("--sha256")
    a = p.parse_args()
    if a.task == "fetch":
        fetch(a.gh)
    elif a.task == "issue":
        write(a.out, issue())
    else:
        write(a.out, reveal(a.receipt, a.sha256))
