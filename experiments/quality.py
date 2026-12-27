"""Post-reveal sensitivity to a repeated second and sub-bin frequency refinement."""

from __future__ import annotations

import argparse
import bz2
import csv
import json
from pathlib import Path

import numpy as np

from closure.geometry import Site
from closure.phase import array_window

from .data import EVIDENCE, source, write
from .forecast import WWV, minute_series
from .power import summary
from .pulses import forecast_one

DAY = "2021-04-07"


def repeated_second():
    """Re-evaluate every forecast window that uses the conflicting minute."""
    identifier = DAY + "T000000Z_N0000007"
    stamp = DAY + "T00:22:"
    path = source(identifier, allowed={"train"})
    with bz2.open(path, "rt") as f:
        rows = [
            (r[0], float(r[1]) - 1e7)
            for r in csv.reader(row for row in f if row.startswith(stamp))
            if abs(float(r[1]) - 1e7) < 5 and float(r[2]) > 0
        ]
    first = dict(reversed(rows))
    last = dict(rows)
    unique = {k: v for k, v in first.items() if v == last[k]}
    if len(first) - len(unique) != 1:
        raise ValueError("unexpected duplicate pattern")
    a = minute_series(DAY, 7, {"train"}, 120)
    b = minute_series(DAY, 15, {"reveal"}, 120)
    stored = json.loads((EVIDENCE / "pulses.json").read_text())["entries"][DAY + "/15"]
    out = {"duplicate_utc": sorted(first.keys() - unique.keys()), "choices": {}}
    for name, data in (("first", first), ("last", last), ("discard_both", unique)):
        value = float(np.median(list(data.values())))
        if name == "first" and value != a[22]:
            raise ValueError("archive minute mismatch")
        x = a.copy()
        x[22] = value
        fit = array_window([x, b], [Site.grid("EN91fh"), Site.grid("FN20mp")], WWV)
        obs = {
            "minute_22_hz": value,
            "five_minute_issue_25_hz": round(float(np.median(x[20:25])), 6),
            "array_00_02": fit,
            "issue_90": {},
        }
        for m, d in (
            ("simultaneous", 0),
            ("solar", stored["solar_min"]),
            ("radial", stored["radial_min"]),
        ):
            item = forecast_one(x[:90], d)
            if name == "first" and item != stored["forecasts"]["90"][m]:
                raise ValueError("registered harmonic mismatch")
            obs["issue_90"][m] = item
        out["choices"][name] = obs
    return out


def refined():
    forecasts = json.loads((EVIDENCE / "power-forecast.json").read_text())["predictions"]
    scores = json.loads((EVIDENCE / "power-scores.json").read_text())
    out = {}
    for s, items in scores.items():
        out[s] = {}
        for f, r in items.items():
            out[s][f] = {}
            for i, k in enumerate(("same", "later")):
                y = [
                    pair[i] if pair and pair[i] and pair[i][0] >= 0.15 else None
                    for pair in r["labels"]
                ]
                out[s][f][k] = summary(forecasts[s][f], y)
    return out


def checks():
    return {"spacing_at_least_015_hz": refined(), "repeated_second": repeated_second()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    write(p.parse_args().out, checks())
