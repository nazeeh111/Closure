"""Verified Grape minute products and GOES-17 science-quality fluxes, strictly separated."""

from __future__ import annotations

import csv
import json
import re
from datetime import UTC, datetime

import h5py
import numpy as np

from closure.flash import Track

from . import data

CAT = json.loads((data.HERE / "flash.json").read_text())
CARRIERS = {"WWV5": 5e6, "WWV2p5": 2.5e6, "WWV10": 10e6, "CHU7": 7.85e6, "CHU14": 14.67e6}
DEV = (1, 2, 3, 4, 7, 8, 10)
REGION = (9, 14, 15, 29, 34, 36)
RESERVED = (*REGION, 13, 35)


def catalog():
    names = {}
    for name, row in CAT.items():
        if not row["path"].endswith("/" + name):
            raise ValueError("unexpected file path")
        if name.endswith(".nc"):
            if name == "sci_xrsf-l2-avg1m_g17_d20211029_v2-1-0.nc":
                key = phase = "layout"
            elif name == "sci_xrsf-l2-avg1m_g17_d20211028_v2-1-0.nc":
                key = phase = "satellite"
            else:
                raise ValueError("unknown XRS record")
        else:
            match = re.fullmatch(
                r"2021-10-28T[0-9]{6}Z_N([0-9]+)_[GSC]1_([A-Za-z0-9]{6})_FRQ_([A-Za-z0-9]+)\.csv",
                name,
            )
            if not match or match[3] not in CARRIERS:
                raise ValueError("unexpected Grape input")
            key = int(match[1])
            phase = "training" if key in DEV else "radio"
            if key in REGION and match[3] != "WWV10":
                raise ValueError("wrong remote carrier")
        if key in names or row["phase"] != phase:
            raise ValueError("duplicate node or partition error")
        names[key] = name
    if set(names) != {*DEV, *RESERVED, "satellite", "layout"}:
        raise ValueError("incomplete radio and satellite split")
    return names


def fetch(phase, gh=False):
    catalog()
    if phase not in ("training", "layout", "radio", "satellite"):
        raise ValueError("invalid phase")
    original = data.CAT
    try:
        data.CAT = CAT
        data.download(phase, gh)
    finally:
        data.CAT = original


def source(key, phase):
    name = catalog()[key]
    if CAT[name]["phase"] != phase:
        raise ValueError("channel is withheld")
    path = data.RAW / name
    data.check(path, CAT[name])
    return path


def grid(node):
    return catalog()[node].split("_")[3]


def collapse(values, minimum=40):
    v = values.reshape(1440, 60)
    k = np.isfinite(v).sum(axis=1) >= minimum
    out = np.full(1440, np.nan)
    if k.any():
        out[k] = np.nanmedian(v[k], axis=1)
    return out


def header_matches(header, node, expected_grid, nominal):
    # Early Grape headers sometimes truncate a locator, shorten a carrier
    # name or vary the number of leading zeroes. Never export coordinates.
    if len(header) < 6 or header[0].strip() != "#":
        return False
    label = header[2].strip().upper()
    where = header[3].strip().upper()
    tag = header[-1].upper().replace(" ", "")
    aliases = {"CHU14.67": "CHU14", "CHU7.85": "CHU7", "WWV2.5": "WWV2P5"}
    return bool(
        re.fullmatch(r"N[0-9]+", label)
        and int(label[1:]) == node
        and len(where) >= 4
        and expected_grid.upper().startswith(where)
        and aliases.get(tag, tag) == nominal.upper()
    )


def radio(node, phase):
    path = source(node, phase)
    nominal = path.stem.split("_")[-1]
    carrier = CARRIERS[nominal]
    f = np.full(86400, np.nan)
    v = np.full(86400, np.nan)
    conflicts = set()
    repeated = 0
    prev = -1
    last = None
    wrong_day = 0
    with path.open(encoding="utf-8-sig", newline="") as h:
        header = next(csv.reader([next(h)]))
        if not header_matches(header, node, grid(node), nominal):
            raise ValueError(f"metadata disagree for node {node}")
        rows = csv.reader(row for row in h if row.strip() and not row.startswith("#"))
        if [s.strip() for s in next(rows)[:3]] != ["UTC", "Freq", "Vpk"]:
            raise ValueError("unexpected Grape columns")
        for r in rows:
            stamp = r[0].strip()
            if not stamp.startswith("2021-10-28T"):
                wrong_day += 1
                continue
            if len(stamp) != 20 or stamp[13] != ":" or stamp[16] != ":" or stamp[-1] != "Z":
                raise ValueError("expected UTC seconds")
            hh, mm, ss = int(stamp[11:13]), int(stamp[14:16]), int(stamp[17:19])
            if not (0 <= hh < 24 and 0 <= mm < 60 and 0 <= ss < 60):
                raise ValueError("invalid civil time")
            t = hh * 3600 + mm * 60 + ss
            reading = float(r[1]), float(r[2])
            if t < prev:
                raise ValueError("reversed clock")
            if t == prev:
                repeated += 1
                if reading != last:
                    conflicts.add(t)
                    f[t] = v[t] = np.nan
                continue
            prev = t
            last = reading
            delta, level = reading[0] - carrier, reading[1]
            if 0 < level < float("inf"):
                v[t] = level
                if abs(delta) < 5:
                    f[t] = delta
    hz = np.round(collapse(f), 7)
    db = np.round(20 * np.log10(collapse(v)), 7)
    return Track(hz, db), {
        "grid": grid(node),
        "nominal": nominal,
        "repeated_rows": repeated,
        "conflict_seconds": sorted(conflicts),
        "wrong_day": wrong_day,
        "frequency_minutes": int(np.isfinite(hz).sum()),
        "level_minutes": int(np.isfinite(db).sum()),
    }


def satellite(phase):
    if phase not in ("layout", "satellite"):
        raise ValueError("wrong XRS phase")
    day = 29 if phase == "layout" else 28
    base = (
        datetime(2021, 10, day, tzinfo=UTC) - datetime(2000, 1, 1, 12, tzinfo=UTC)
    ).total_seconds()
    out = {}
    with h5py.File(source(phase, phase), "r") as h:
        if h["time"].attrs["units"] != b"seconds since 2000-01-01 12:00:00" or not np.array_equal(
            h["time"][:], base + np.arange(1440) * 60
        ):
            raise ValueError("wrong satellite epoch")
        for band in ("xrsa", "xrsb"):
            flux = h[band + "_flux"]
            if flux.attrs["units"] != b"W/m2":
                raise ValueError("unexpected flux units")
            x = flux[:].astype(float)
            count = h[band + "_num"][:]
            good = (
                (h[band + "_flag"][:] == 0)
                & (count >= 45)
                & (count <= 60)
                & (x > 0)
                & np.isfinite(x)
            )
            out[band] = np.where(good, x, np.nan)
    return out
