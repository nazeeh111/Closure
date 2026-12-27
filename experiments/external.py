"""Independent radar-window and storm tests. Separate register from the first station holdouts."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

from closure.geometry import BEACONS, Site
from closure.phase import array_window

from . import data
from .data import HERE, RAW, ROOT, digest, write
from .forecast import minute_series

EXTRA = json.loads((HERE / "external.json").read_text())
RADARS = ("fhe", "fhw", "bks", "wal", "kap", "cve", "cvw", "gbr", "pgr", "sas")
CASES = (
    "2023-11-05",
    "2023-11-06",
    "2023-12-01",
    "2023-12-02",
    "2024-03-24",
    "2024-03-25",
    "2024-05-10",
    "2024-05-11",
)
START = date(2023, 7, 1)
END = date(2024, 8, 1)
N = (END - START).days
FILES = [
    "src/closure/phase.py",
    "experiments/external.json",
    "experiments/external.py",
    "experiments/EXTERNAL.md",
]


def path(prefix):
    (k,) = [k for k in EXTRA if k.startswith(prefix)]
    p = RAW / k
    data.check(p, EXTRA[k])
    return p


def download(phase, gh):
    # Scope the shared, checksum-verifying downloader to this manifest.
    original = data.CAT
    try:
        data.CAT = EXTRA
        data.download(phase, gh)
    finally:
        data.CAT = original


def cluster(day, nodes):
    group = np.stack([minute_series(day, k, {"train", "reveal"}) for k in nodes])
    return np.mean(group, axis=0)


def reconstruct():
    out = {}
    for day, groups in (
        ("2021-04-07", {"EN91fh": [7], "FN20mp": [15]}),
        ("2022-01-15", {"EN91fh": [7, 8, 22], "FN21ei": [14], "EM73sj": [30]}),
    ):
        data = np.stack([cluster(day, ids) for ids in groups.values()])
        sites = [Site.grid(g) for g in groups]
        out[day] = {"sites": list(groups), "windows": {}}
        for hour in range(0, 24, 2):
            a = array_window(data[:, hour * 60 : hour * 60 + 120], sites, BEACONS["WWV"])
            out[day]["windows"][str(hour)] = a
    return out


def hf(station):
    f = path("techtide_" + station)
    a = np.full((N, 288), np.nan)
    with f.open() as h:
        for row in csv.DictReader(h):
            t = datetime.fromisoformat(row["date"])
            j = (t.date() - START).days
            if 0 <= j < N:
                v = float(row["spcont_filtered"])
                if 0 <= v <= 100:
                    a[j, t.hour * 12 + t.minute // 5] = v
    return a


def hourly(x, start, stop):
    a = x[start:stop]
    return bool(np.nanmedian(a) >= 70) if np.isfinite(a).sum() >= 3 else None


def issue():
    # Each issue sees only the preceding hour at Dourbes. The first and last hours
    # of a day are omitted to keep the verification window wholly within that day.
    x = hf("DB049")
    alerts = {
        str(START + timedelta(days=j)): [hourly(row, h * 12 - 12, h * 12) for h in range(1, 23)]
        for j, row in enumerate(x)
    }
    return {
        "days": reconstruct(),
        "storm": alerts,
        "db049": digest(path("techtide_DB049")),
        "methods": {p: digest(ROOT / p) for p in FILES},
        "source_register": digest(ROOT / "evidence/forecast.json"),
    }


def radar(days):
    comparisons = []

    def ok(row):
        return (
            row["good_period"] == "True"
            and float(row["reject_code"]) == 0
            and bool(row["meanSubIntSpect_by_rtiCnt"])
        )

    def val(r):
        return float(r["meanSubIntSpect_by_rtiCnt"])

    for day, block in days.items():
        prefix = "20201101" if day.startswith("2021") else "20211101"
        for code in RADARS:
            (key,) = [k for k in EXTRA if prefix in k and k.endswith(f"_{code}.csv")]
            with path(key).open() as h:
                rows = list(csv.DictReader(s for s in h if not s.startswith("#")))
            for h in (14, 16, 18, 20):
                stamp = f"{day} {h}:00:00"
                comp = {"radar": code, "day": day, "hour": h}
                comparisons.append(comp)
                target = [r for r in rows if r["datetime_ut"] == stamp]
                if len(target) != 1 or not ok(target[0]):
                    comp["state"] = "absent" if not target else "QC rejected"
                    continue
                r = target[0]
                hf_result = block["windows"][str(h)]
                if "period_min" not in hf_result:
                    comp["state"] = "HF unsupported"
                    continue
                ref = [
                    val(i)
                    for i in rows
                    if i["datetime_ut"][11:13] == str(h) and i["datetime_ut"] != stamp and ok(i)
                ]
                comp.update(
                    {
                        "state": "joint",
                        "hf_rms_hz": hf_result["rms_band_hz"],
                        "hf_period_min": hf_result["period_min"],
                        "controls": len(ref),
                        "season_percentile": float(np.mean(np.array(ref) < val(r)))
                        if len(ref) >= 10
                        else None,
                        "category": r["category_manu"],
                    }
                )
                if r.get("sig_001_period_min"):
                    comp["radar_period_min"] = float(r["sig_001_period_min"])
                    comp["period_error_min"] = abs(comp["radar_period_min"] - comp["hf_period_min"])
                    if hf_result["models"] and r.get("sig_001_azm_deg"):
                        model = hf_result["models"][0]
                        comp["radar_azimuth"] = float(r["sig_001_azm_deg"]) % 360
                        comp["bearing_error"] = abs(
                            (comp["radar_azimuth"] - model["azimuth_deg"] + 180) % 360 - 180
                        )
    out = []
    for day in days:
        for h in (14, 16, 18, 20):
            v = [
                c["season_percentile"]
                for c in comparisons
                if c["day"] == day
                and c["hour"] == h
                and c["radar"] in RADARS[:5]
                and c.get("season_percentile") is not None
            ]
            out.append(
                {
                    "day": day,
                    "hour": h,
                    "n": len(v),
                    "median_percentile": float(np.median(v)) if len(v) >= 2 else None,
                    "hf_rms_hz": days[day]["windows"][str(h)].get("rms_band_hz"),
                }
            )
    return {"comparisons": comparisons, "regional": out}


def verify_east(alerts):
    y = hf("SO148")
    observed = [[hourly(row, h * 12 + 1, h * 12 + 13) for h in range(1, 23)] for row in y]

    def count(shift, which=None):
        c = {"issued": 0, "tp": 0, "tn": 0, "fp": 0, "fn": 0, "censored": 0}
        for day, blocks in alerts.items():
            if which and day not in which:
                continue
            j = (date.fromisoformat(day) - START).days
            for a, b in zip(blocks, observed[(j + shift) % N], strict=True):
                if a is None:
                    continue
                c["issued"] += 1
                c["censored" if b is None else ("t" if a == b else "f") + ("p" if a else "n")] += 1
        if c["tp"] + c["fn"] and c["tn"] + c["fp"]:
            c["balanced_accuracy"] = 0.5 * (
                c["tp"] / (c["tp"] + c["fn"]) + c["tn"] / (c["tn"] + c["fp"])
            )
        return c

    return {
        "period": count(0),
        "case_total": count(0, CASES),
        "cases": {d: count(0, [d]) for d in CASES},
        "controls": [count(k) for k in range(-28, 29) if k],
    }


def gnss():
    out = {}
    for day in CASES:
        with path("gnss_" + day).open() as f:
            rows = list(csv.DictReader(f))
        v = [float(r["cvalue"]) for r in rows if r["cvalue"] and np.isfinite(float(r["cvalue"]))]
        out[day] = {
            "n": len(v),
            "median": float(np.median(v)) if v else None,
            "max": max(v) if v else None,
        }
    return out


def score(receipt, sha):
    if digest(receipt) != sha:
        raise ValueError("incorrect external receipt")
    r = json.loads(receipt.read_text())
    if r["methods"] != {p: digest(ROOT / p) for p in FILES}:
        raise ValueError("external analysis changed")
    return {"radar": radar(r["days"]), "sopron": verify_east(r["storm"]), "gnss": gnss()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", choices=["north", "issue", "reveal", "score"])
    p.add_argument("--gh", action="store_true")
    p.add_argument("--receipt", type=Path)
    p.add_argument("--sha256")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.task == "north":
        download("north", a.gh)
    elif a.task == "reveal":
        for phase in ("radar", "east", "activity"):
            download(phase, a.gh)
    elif a.task == "issue":
        write(a.out, issue())
    else:
        write(a.out, score(a.receipt, a.sha256))
