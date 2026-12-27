"""Forecast issue phase. No withheld station waveform is an input to this module."""

from __future__ import annotations

import csv
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

from closure.arrival import Pick, crest, fronts
from closure.geometry import BEACONS, Site
from closure.inputs import grape, utc

from .data import CAT, ROOT, digest, source, write

TONGA = Site(-20.55, -175.39)
WWV = BEACONS["WWV"]
DAYS = {"2021-04-07": {15: "FN20mp"}, "2022-01-15": {14: "FN21ei", 22: "EN91he", 30: "EM73sj"}}
TRAIN = {"2021-04-07": {7: "EN91fh"}, "2022-01-15": {7: "EN91fh", 8: "EN91fl"}}
CLUB = {"aa6bd": Site(35.06, -85.13), "w7lux": Site(35.1, -111.71), "ac0g_nd": Site(46.88, -96.83)}
TEXAS = Site(32.94, -97.21)
DERIVED = ("tid_zoom_clean_prophet_preview", "spline_tid")
DATES = ("2023-03-16", "2023-03-23", "2023-03-24", "2023-04-16", "2023-04-23", "2023-04-24")
WINDOW = {"2021-04-07": [660, 780], "2022-01-15": [755, 820]}
SUBSET = tuple(
    f"src/closure/{p}.py" for p in ("arrival", "geometry", "inputs", "inverse", "radio")
) + (
    "experiments/data.py",
    "experiments/sources.json",
    "experiments/forecast.py",
    "experiments/score.py",
    "experiments/hardware.py",
    "experiments/paired.py",
    "src/closure/transfer.py",
    "experiments/PROTOCOL.md",
)


def minute_series(day, node, allowed, stop=1440):
    path = source(f"{day}T000000Z_N{node:07d}", allowed=allowed)
    t = utc(day + "T00:00:00Z")
    return np.array(
        [
            r.hz if r.hz is not None else np.nan
            for _, r in grape(path, 10_000_000, start=t, stop=t + 60 * stop, prefix=True)
        ]
    )


def stacked(day, stop):
    x = np.stack([minute_series(day, k, {"train"}, stop) for k in TRAIN[day]])
    # Require simultaneous support at every contributing site, including in a two-site stack.
    return np.mean(x, axis=0)


def derived(station, kind, allowed):
    """Keep actual seconds, the three archives do not all start on the minute."""
    f = source(station + "_" + kind, allowed=allowed)
    with f.open() as h:
        rows = list(csv.DictReader(h))
    t = np.array([datetime.fromisoformat(r["timestamp_utc"]).timestamp() for r in rows])
    t -= utc("2026-01-19T00:00:00Z")
    if not (np.diff(t) > 0).all():
        raise ValueError("backwards timestamps")
    x = np.array([float(r["doppler_hz"]) for r in rows])
    ix = np.flatnonzero((t >= 35 * 60) & (t < 76 * 60))
    if len(ix) < 25 or np.max(np.diff(t[ix])) > 90:
        return None
    a = crest(x, int(ix[0]), int(ix[-1] + 1), radius=1)
    if a is None or t[ix[0]] > 37 * 60 or t[ix[-1]] < 74 * 60:
        return None
    return {"pick_s": float(t[a["minute"]]), "peak_hz": a["hz"]}


def hour_grid(day):
    return (date.fromisoformat(day) - date(2022, 1, 1)).days * 288


def europe(station, allowed):
    path = source(f"oe_hfi_{station}_", allowed=allowed)
    start = datetime(2022, 1, 1)
    values = []
    with path.open() as f:
        for j, row in enumerate(csv.DictReader(f)):
            if datetime.fromisoformat(row["date"]) != start + timedelta(minutes=5 * j):
                raise ValueError("irregular SpCont grid")
            x = float(row["spcont_filtered"])
            values.append(x if 0 <= x <= 100 else np.nan)
    if len(values) != 546 * 288:
        raise ValueError("unexpected study duration")
    return np.array(values)


def transect():
    """North-only daily warning times. No fit to or time-of-day information from Ebro."""
    y = np.stack([europe(station, {"transfer"}) for station in ("JR055", "DB049", "SO148")])
    valid = np.isfinite(y).sum(axis=0)
    strong = (y >= 70).sum(axis=0)
    # A rise to simultaneous high SpCont. 4 bins (20 min) to the forecast centre.
    alerts = (strong >= 2) & (np.r_[0, strong[:-1]] < 2)
    issue = {}
    for j in range(546):
        day = (date(2022, 1, 1) + timedelta(days=j)).isoformat()
        picks = []
        for t in np.flatnonzero(alerts[j * 288 : (j + 1) * 288]):
            if (not picks or t * 5 - picks[-1] >= 90) and t * 5 < 1400:
                picks.append(int(t) * 5)
        issue[day] = {
            "issued_min": picks,
            "two_valid": int((valid[j * 288 : (j + 1) * 288] >= 2).sum()),
        }
    return issue


def numerical_forecasts():
    predictions = {}
    for day, targets in DAYS.items():
        is_tonga = day == "2022-01-15"
        lo, hi = WINDOW[day]
        cutoff = 790 if is_tonga else hi
        train = stacked(day, cutoff)
        peak = crest(train, 765 if is_tonga else lo, cutoff)
        if peak is None:
            raise ValueError("no training crest")
        stations = {}
        for node, grid in targets.items():
            footprint = WWV.at(Site.grid(grid))
            links = [WWV.at(Site.grid(g)) for g in TRAIN[day].values()]
            t = peak["minute"] + 0.5
            solar = t - 4 * (footprint.lon - np.mean([p.lon for p in links]))
            d0 = np.mean([TONGA.distance(p) for p in links])
            radial = 255 + (t - 255) * TONGA.distance(footprint) / d0
            stations[str(node)] = {
                "simultaneous_min": t,
                "solar_min": float(solar),
                "forecast_min": float(radial if is_tonga else solar),
                "grid": grid,
            }
        predictions[day] = {
            "issue_min": cutoff,
            "label_interval_min": [lo, hi],
            "anchor": peak,
            "targets": stations,
        }
    for kind in DERIVED:
        picks = []
        for name, site in CLUB.items():
            label = derived(name, kind, {"train"})
            if label is None:
                raise ValueError("insufficient training event support")
            picks.append(Pick(name, site, label["pick_s"], 300))
        rivals = fronts(
            WWV,
            picks,
            {
                "n6rfm": TEXAS,
                "north": Site(49.0, -105.0),
                "east": Site(47.0, -69.0),
                "west": Site(42.0, -119.0),
            },
        )
        predictions[kind] = {"anchor_s": {p.name: p.time_s for p in picks}, "models": rivals}
    return predictions


def rolling():
    """Disjoint five-minute test blocks. A complete five-minute guard after the issue."""
    out = {}
    for day in DAYS:
        a = stacked(day, 1440)
        f = {}
        for issue in range(5, 1431, 5):
            window = a[issue - 5 : issue]
            if np.isfinite(window).sum() >= 4:
                f[str(issue)] = round(float(np.nanmedian(window)), 6)
        out[day] = f
    return out


def issue():
    return {
        "version": 1,
        "units": "UTC seconds or minutes since midnight as indicated",
        "observables": numerical_forecasts(),
        "network_5min_hz": rolling(),
        "ebro": transect(),
        "receiver_transfer": {
            "prediction_hz": 0.139,
            "tolerance_hz": 0.015,
            "min_joint_minutes": 100,
            "minimum_confirmed": 60,
        },
        "inputs": {
            k: digest(source(k, allowed={"train", "transfer"}))
            for k, s in CAT.items()
            if s["phase"] == "train" or (s["phase"] == "transfer" and k.startswith("oe_hfi"))
        },
        "methods": {p: digest(ROOT / p) for p in SUBSET},
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write(args.output, issue())
