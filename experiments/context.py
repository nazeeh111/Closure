"""Exploratory contemporaneous activity checks with no reuse in the prediction registers."""

from __future__ import annotations

import argparse
import bz2
import csv
import json
from datetime import datetime
from pathlib import Path

import numpy as np

from .data import EVIDENCE, source, write
from .forecast import DATES


def med(x):
    x = x[np.isfinite(x)]
    return float(np.median(x)) if len(x) else None


def day_table(prefix, skip):
    with source(prefix, allowed={"storm"}).open() as f:
        raw = list(csv.reader(f))
    data = np.asarray([[float(v) if v else np.nan for v in row] for row in raw[skip:]])
    out = np.full((1440, data.shape[1] - 1), np.nan)
    t = np.rint(data[:, 0] * 60).astype(int)
    if not np.all(np.diff(t) > 0) or min(t) < 0 or max(t) >= 1440:
        raise ValueError("invalid minute grid")
    out[t] = data[:, 1:]
    return raw[:skip], out


def mag():
    bins = [[] for _ in range(1440)]
    with bz2.open(source("w2naf-", allowed={"storm"}), "rt") as f:
        for row in f:
            rec = json.loads(row)
            if not rec["ts"].startswith("10 May 2024 "):
                continue
            t = rec["ts"][12:]
            h, m, _ = map(int, t.split(":"))
            value = rec["Tm"]
            if 10000 < value < 100000:
                bins[h * 60 + m].append(value)
    return np.array([np.median(z) if len(z) >= 20 else np.nan for z in bins])


def sym():
    out = np.full(1440, np.nan)
    with source("15MHz_Gannon", allowed={"storm"}).open() as f:
        next(f)
        for t, v in list(csv.reader(f))[1:]:
            if t[:10] == "2024-05-10" and abs(float(v)) < 10000:
                dt = datetime.fromisoformat(t)
                out[dt.hour * 60 + dt.minute] = float(v)
    return out


def rank(x):
    _, idx, n = np.unique(x, return_inverse=True, return_counts=True)
    return (np.cumsum(n) - 0.5 * n)[idx]


def associate(x, y):
    valid = np.isfinite(x) & np.isfinite(y)
    a, b = x[valid], y[valid]
    r = (
        float(np.corrcoef(rank(a), rank(b))[0, 1])
        if len(a) > 3 and np.ptp(a) and np.ptp(b)
        else None
    )
    return {"pairs": len(a), "rho": r}


def summarize(dopp, start, end):
    a = dopp[start:end]
    return {
        "n": int(np.isfinite(a).sum()),
        "median_abs_hz": med(abs(a)),
        "median_abs_step_hz": med(abs(np.diff(a))),
        "over_half_hz": int(np.sum(abs(a) > 0.5)),
    }


def collect():
    hdr, q = day_table("W2NAF_May", 5)
    dates = [datetime.strptime(s, "%m/%d/%Y").date().isoformat() for s in hdr[3][1:8]]
    series = {s: q[:, i] for i, s in enumerate(dates)}
    index = sym()
    field = mag()

    def sixteen(v):
        return [med(v[i : i + 60]) for i in range(0, 1440, 60)]

    out = {"mag_hourly": sixteen(field), "sym_hourly": sixteen(index), "agreement": {}}
    for day in ("2024-05-10", "2024-05-11"):
        _, v = day_table("ACF_FWL_data__15.0MHz_" + day, 3)
        series[day] = v[:, 0]
        raw = json.loads((EVIDENCE / (day + ".json")).read_text())
        x = np.array(raw["fifteen_hz"], dtype=float)
        out["agreement"][day] = {
            **associate(x, v[:, 0]),
            "median_abs_difference_hz": med(abs(x - v[:, 0])),
            "median_spread_mhz": med(v[:, 1]),
            "valid_line_minutes": int(np.isfinite(x).sum()),
        }
        if day == "2024-05-10":
            out["spread_hourly"] = sixteen(v[:, 1])
            out["spread_vs_minus_sym"] = associate(v[:, 1], -index)
            out["spread_vs_field_step"] = associate(v[1:, 1], abs(np.diff(field)))
            out["bands"] = {}
            for label, i, j in [("pre", 0, 16 * 60), ("later", 17 * 60, 1440)]:
                out["bands"][label] = {
                    "mag_abs_change": med(abs(np.diff(field[i:j]))),
                    "sym_h": med(index[i:j]),
                    "spread_mhz": med(v[i:j, 1]),
                }
    out["comparison"] = {
        k: {
            "utc_day": summarize(v, 0, 1440),
            "17_to_24": summarize(v, 1020, 1440),
            "00_to_07": summarize(v, 0, 420),
        }
        for k, v in series.items()
    }
    out["gnss"] = {}
    for d in DATES:
        with source("gnss_" + d, allowed={"transfer"}).open() as f:
            a = np.array([float(row["cvalue"]) for row in csv.DictReader(f) if row["cvalue"]])
        out["gnss"][d] = {
            "median": med(a),
            "n": len(a),
            "max": float(np.nanmax(a)) if len(a) else None,
        }
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    write(a.output, collect())
