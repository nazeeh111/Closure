"""Secondary preregistered past-only arrival experiment, separate from the anchor picks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from closure.arrival import crest
from closure.geometry import Site

from .data import HERE, digest, write
from .forecast import DAYS, TONGA, TRAIN, WWV, minute_series, stacked
from .score import verify

PERIODS = (16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60)
ISSUES = range(90, 1406, 30)


def harmonic(history):
    """Weighted least squares conditional on each trial period. UTC zero = issue."""
    y = np.array(history[-90:], float)
    valid = np.isfinite(y)
    if valid.sum() < 72 or valid[-5:].sum() < 4:
        return None
    t = np.arange(-len(y), 0, dtype=float)[valid] + 0.5
    w = np.exp(t / 90)
    y = y[valid]
    candidates = []
    for period in PERIODS:
        phase = t * 2 * np.pi / period
        x = np.stack([np.ones(len(t)), t / 90, np.cos(phase), np.sin(phase)], axis=1)
        coef = np.linalg.lstsq(w[:, None] * x, w * y, rcond=None)[0]
        err = (x @ coef - y) * w
        candidates.append((float(err @ err), period, *coef[-2:]))
    _, p, c, s = min(candidates)
    return p, float(c), float(s)


def label(x):
    """A positive residual feature in the 30-minute verification segment."""
    t = np.arange(30) - 14.5
    valid = np.isfinite(x)
    if valid.sum() < 26:
        return None
    a, b = np.polyfit(t[valid], np.array(x)[valid], 1)
    r = crest(x - (a * t + b), 0, 30, 1)
    if r is None:
        return None
    return {"offset_min": r["minute"] + 5.5, "height_hz": round(r["hz"], 6)}


def forecast_one(history, lag):
    coeff = harmonic(history)
    if coeff is None:
        return None
    p, c, s = coeff
    phase = (np.arange(30) + 5.5 - lag) * 2 * np.pi / p
    return {"period_min": p, **label(c * np.cos(phase) + s * np.sin(phase))}


def issue():
    out = {}
    for day, targets in DAYS.items():
        x = stacked(day, 1440)
        ref = [WWV.at(Site.grid(g)) for g in TRAIN[day].values()]
        for node, g in targets.items():
            p = WWV.at(Site.grid(g))
            lag = (TONGA.distance(p) - np.mean([TONGA.distance(q) for q in ref])) / (0.315 * 60)
            solar = -4 * (p.lon - np.mean([q.lon for q in ref]))
            forecasts = {}
            for when in ISSUES:
                history = x[when - 90 : when]
                forecasts[when] = {
                    model: forecast_one(history, s)
                    for model, s in (("simultaneous", 0), ("radial", lag), ("solar", solar))
                }
            out[f"{day}/{node}"] = {"radial_min": lag, "solar_min": solar, "forecasts": forecasts}
    return {
        "entries": out,
        "method": digest(Path(__file__)),
        "rules": digest(HERE / "PULSES.md"),
        "primary": digest(HERE.parent / "evidence/forecast.json"),
    }


def evaluate(doc):
    out = {}
    for key, group in doc["entries"].items():
        day, node = key.split("/")
        y = minute_series(day, int(node), {"reveal"})
        rows = {}
        for minute, models in group["forecasts"].items():
            t = int(minute)
            observed = label(y[t + 5 : t + 35])
            rows[minute] = {"label": observed}
            if observed is None:
                continue
            for k, fc in models.items():
                yes = fc is not None and fc["height_hz"] >= 0.05
                event = observed["height_hz"] >= 0.05
                err = abs(fc["offset_min"] - observed["offset_min"]) if yes and event else None
                rows[minute][k] = {
                    "alert": yes,
                    "event": event,
                    "ae_min": err,
                    "hit": err is not None and err <= 5,
                }
        summary = {}
        for k in ("simultaneous", "radial", "solar"):
            issued = [a[k] for a in rows.values() if k in a]
            both = [a["ae_min"] for a in issued if a["ae_min"] is not None]
            summary[k] = {
                "blocks": len(issued),
                "events": sum(a["event"] for a in issued),
                "alerts": sum(a["alert"] for a in issued),
                "both": len(both),
                "hits": sum(a["hit"] for a in issued),
                "mae_min": float(np.mean(both)) if both else None,
                "midpoint_hits_same_alerts": sum(
                    a[k]["ae_min"] is not None and abs(a["label"]["offset_min"] - 20) <= 5
                    for a in rows.values()
                    if k in a
                ),
            }
        out[key] = {"summary": summary, "rows": rows}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["issue", "score"])
    parser.add_argument("out", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--sha256")
    a = parser.parse_args()
    if a.action == "issue":
        write(a.out, issue())
    else:
        if not a.receipt or digest(a.receipt) != a.sha256:
            raise ValueError("missing or altered secondary receipt")
        rec = json.loads(a.receipt.read_text())
        if rec["method"] != digest(Path(__file__)) or rec["rules"] != digest(HERE / "PULSES.md"):
            raise ValueError("changed secondary method")
        verify(HERE.parent / "evidence/forecast.json", rec["primary"])
        write(a.out, evaluate(rec))
