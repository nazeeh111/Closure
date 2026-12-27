"""Exploratory phase-independent measurement in the calibrated archive overlap."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from closure.fading import fluctuation, separation

from .data import EVIDENCE, write
from .paired import streams


def day(data, rec):
    a, b = data[:, 4], data[:, 9]
    rate = 10.0
    step = 2
    slope = -0.139 / 1000.139
    t0 = rec["if_initial_lag_s"]
    idx = np.arange(600)
    rows = []
    control = 0
    eligible = 0
    clippings = 0
    twin = []
    for i in range(120, 1433):
        x, y, c = a[i], b[i], b[i + 7]
        if not np.isfinite([x, y, c]).all():
            continue
        if (
            np.max(abs(x.real)) >= 0.999
            or np.max(abs(x.imag)) >= 0.999
            or max(abs(y.real)) >= 0.999
            or max(abs(y.imag)) >= 0.999
            or max(abs(c.real)) >= 0.999
            or max(abs(c.imag)) >= 0.999
        ):
            clippings += 1
            continue
        at = idx + rate * (t0 + slope * (i * 60 + idx / rate))
        ok = (at >= 0) & (at <= 599)
        if ok.sum() < 320:
            continue
        # Interpolate intensity, not voltage: a phase rotation at a single sample
        # must not change this estimator or its quality gate.
        x = x[ok]

        def aligned(v, loc=at[ok]):
            return np.sqrt(np.interp(loc, idx, abs(v) ** 2))

        primary = fluctuation(abs(x), aligned(y), rate, step)
        shifted = fluctuation(abs(x), aligned(c), rate, step)
        eligible += 1
        control += int(shifted["status"] == "ok")
        if primary["status"] != "ok":
            continue
        v = primary["rate_hz"]
        sep_a = separation(x, rate)
        sep_b = separation(np.interp(at[ok], idx, y), rate)
        if sep_a is not None and sep_b is not None and abs(sep_a - sep_b) < 0.03:
            s = (sep_a + sep_b) / 2
            proxy = abs(np.sin(np.pi * s * step / rate)) * rate / (np.pi * step)
            twin.append([i, round(s, 6), round(v, 6), round(proxy, 6)])
        status = {rec["status_a"][i], rec["status_b"][i]}
        rows.append([i, round(v, 6), round(primary["correlation"], 5), "split" in status])
    v = [r[1] for r in rows]
    return {
        "matched": eligible,
        "clipped": clippings,
        "accepted": len(v),
        "shifted": control,
        "median_hz": float(np.median(v)) if v else None,
        "split_accepted": sum(r[3] for r in rows),
        "two_line": twin,
        "observations": rows,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    result = {}
    for d in ["2024-04-08", "2024-05-10", "2024-05-11"]:
        x = streams(d, "hardware" if d == "2024-04-08" else "storm")
        result[d] = day(x, json.loads((EVIDENCE / (d + ".json")).read_text()))
    write(a.out, result)
