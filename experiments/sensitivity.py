"""Post-reveal checks on spacing forecasts. No changes to the registered scores."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .data import EVIDENCE, write
from .power import TOL, constant_hits


def rates(x, y, mask):
    n = int(mask.sum())
    out = {"n": n}
    if n:
        out["hits"] = int(np.sum(abs(x[mask] - y[mask]) <= TOL + 1e-12))
        out["best_constant_hits"] = constant_hits(y[mask])
        out["median_ae_hz"] = float(np.median(abs(x[mask] - y[mask])))
    return out


def assess(x, y):
    # Counts below condition on a resolved target. Some further restrictions deliberately
    # use target data, so they are sensitivity analyses, not new predictions.
    matched = np.isfinite(x + y)
    above = (x >= 0.25) & (y >= 0.25)
    away = (abs(x - np.round(2 * x) / 2) > TOL) & (abs(y - np.round(2 * y) / 2) > TOL)
    out = {
        "above_025_both": rates(x, y, matched & above),
        "away_half_hz_both": rates(x, y, matched & away),
        "both_restrictions": rates(x, y, matched & above & away),
        "by_hour": [],
    }
    # No circular wrap. The preceding predictor remains a power-only measurement.
    prev = np.r_[np.nan, x[:-1]]
    valid = matched & np.isfinite(prev)
    out["prior_minute"] = rates(prev, y, valid)
    out["current_on_same_minutes"] = rates(x, y, valid)
    # Allow an oracle to adapt to the actual concentration of labels in this hour.
    margins = []
    hour = np.arange(len(x)) // 60
    for h in range(24):
        m = matched & (hour == h)
        out["by_hour"].append(rates(x, y, m))
        held = rates(x, y, matched & ~m)
        if held["n"]:
            margins.append((held["hits"] - held["best_constant_hits"]) / held["n"])
    out["min_leave_one_hour_out_margin"] = min(margins) if margins else None
    out["hour_oracle_hits"] = sum(r.get("best_constant_hits", 0) for r in out["by_hour"])
    return out


def collect():
    issue = json.loads((EVIDENCE / "power-forecast.json").read_text())["predictions"]
    score = json.loads((EVIDENCE / "power-scores.json").read_text())
    out = {}
    for site, bands in issue.items():
        out[site] = {}
        for f, pred in bands.items():
            x = np.array([(v or {}).get("difference_hz", np.nan) for v in pred])
            labels = score[site][f]["labels"]
            out[site][f] = {}
            for i, name in enumerate(("same", "later")):
                y = np.array([z[i][0] if z and z[i] else np.nan for z in labels])
                out[site][f][name] = assess(x, y)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    write(p.parse_args().out, collect())
