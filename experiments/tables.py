"""Publish stable UTF-8 tables with gaps intact, directly from the committed evidence."""

from __future__ import annotations

import argparse
import csv
import io
import json
from datetime import datetime, timedelta
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / "evidence" / (name + ".json")).read_text())


def timestamp(day, minute):
    if minute is None:
        return None
    t = datetime.fromisoformat(day) + timedelta(minutes=minute)
    return t.isoformat(timespec="milliseconds") + "Z"


def timing():
    yield ("block_center_utc", "used_for_intercept", "lag_s", "predicted_lag_s", "fixed_lag_s")
    shift = load("forecast")["receiver_transfer"]["prediction_hz"]
    slope = -shift / (1000 + shift)
    for day in ("2024-04-08", "2024-05-10", "2024-05-11"):
        d = load(day)
        for k, y in enumerate(d["lag_s"]):
            t = (k + 0.5) * 30
            yield (
                timestamp(day, t),
                int(k < 4),
                y,
                round(d["if_initial_lag_s"] + slope * 60 * t, 7),
                d["fixed_initial_lag_s"],
            )


def crests():
    yield (
        "station",
        "issue_utc",
        "predicted_utc",
        "measured_utc",
        "absolute_error_min",
        "measured_lead_min",
        "positive_lead_hit",
    )
    trials = load("forecast")["observables"]
    for key, row in load("scores")["station"].items():
        if " N" not in key:
            continue
        day, station = key.split()
        yield (
            station,
            timestamp(day, trials[day]["issue_min"]),
            timestamp(day, row["forecast_min"]),
            timestamp(day, row["observed"]["minute"] + 0.5),
            round(row["forecast_ae_min"], 6),
            row["issued_before_label_min"],
            int(row["positive_lead_hit"]),
        )


def windows():
    yield (
        "station",
        "issue_utc",
        "model",
        "forecast_offset_min",
        "alert",
        "target_offset_min",
        "event",
        "hit",
        "midpoint_hit",
    )
    preds = load("pulses")["entries"]
    for trial, case in load("pulse-scores").items():
        day, node = trial.split("/")
        model = "solar" if day.startswith("2021") else "radial"
        for when, row in sorted(case["rows"].items(), key=lambda t: int(t[0])):
            plan = preds[trial]["forecasts"][when][model]
            result = row[model]
            target = row["label"]["offset_min"]
            yield (
                f"N{int(node):07d}",
                timestamp(day, int(when)),
                model,
                plan["offset_min"] if plan else None,
                int(result["alert"]),
                target,
                int(result["event"]),
                int(result["hit"]),
                int(result["alert"] and result["event"] and abs(target - 20) <= 5),
            )


def directions():
    yield (
        "footprint_fraction",
        "cycle_1",
        "cycle_2",
        "bearing_deg",
        "phase_speed_m_s",
        "phase_error_s",
    )
    for w in load("design")["result"]["worlds"]:
        yield (w["fraction"], *w["winding"], w["azimuth_deg"], w["speed_m_s"], w["error_s"])


def spacing():
    yield (
        "receiver",
        "minute_start_utc",
        "center_mhz",
        "status",
        "predicted_spacing_hz",
        "same_spacing_hz",
        "same_hit",
        "final_spacing_hz",
        "final_hit",
    )
    pred = load("power-forecast")["predictions"]
    score = load("power-scores")
    for station, day in (("N8GA", "2024-07-26"), ("G4HZX", "2025-03-29")):
        for f in sorted(pred[station], key=float):
            pairs = score[station][f]["labels"]
            for i, (p, row) in enumerate(zip(pred[station][f], pairs, strict=True)):
                guess = (p or {}).get("difference_hz")
                values = []
                for y in row or (None, None):
                    hit = (
                        int(abs(y[0] - guess) <= 0.0375 + 1e-12)
                        if y and guess is not None
                        else None
                    )
                    values.extend((y[0] if y else None, hit))
                yield (
                    station,
                    timestamp(day, i),
                    f,
                    (p or {}).get("status", "missing"),
                    guess,
                    *values,
                )


def quarters():
    yield (
        "pair",
        "start_utc",
        "choice_minute",
        "truth_minute",
        "hit",
        "level_hit",
        "reversed_hit",
        "other_hit",
        "score_00",
        "score_15",
        "score_30",
        "score_45",
        "margin_deg",
        "sunlit_250km",
    )
    sky = load("skycheck")
    for key, record in load("neighbor-scores").items():
        comp = record["comparisons"]
        for k in range(96):

            def lookup(feature, k=k, comp=comp):
                return comp[feature]["rows"][k // 4]["independent"][k % 4]

            a = lookup("doppler")
            yield (
                key,
                timestamp("2022-01-15", 15 * k),
                a["choice"] * 15,
                k % 4 * 15,
                *(
                    int(lookup(c)["choice"] == k % 4)
                    for c in ("doppler", "level", "reversed", "other")
                ),
                *a["scores"],
                sky[key]["angular_margins"][k],
                int(k in sky[key]["illumination"]["250"]["quarters"]),
            )


def peak_forecasts():
    yield (
        "pair",
        "issue_utc",
        "alert",
        "predicted_offset_min",
        "observed_offset_min",
        "event",
        "hit",
        "midpoint_hit",
    )
    issue = load("neighbor-forecast")["cases"]
    for key, record in load("neighbor-scores").items():
        for r in sorted(record["future"]["rows"], key=lambda x: x["issued_min"]):
            t = r["issued_min"]
            a = issue[key]["future"][str(t)]
            yield (
                key,
                timestamp("2022-01-15", t),
                int(r["alert"]),
                a["offset_min"] if a else None,
                r["observed"]["offset_min"] if r["observed"] else None,
                int(r["event"]) if r["event"] is not None else None,
                int(r["hit"]),
                int(r["midpoint_hit"]),
            )


def tables():
    for function in (timing, crests, windows, directions, spacing, quarters, peak_forecasts):
        buf = io.StringIO(newline="")
        csv.writer(buf, lineterminator="\n").writerows(function())
        yield function.__name__.replace("_", "-") + ".csv", buf.getvalue().encode()
    for name in (
        "radar-issued",
        "radar-observed",
        "oregon-issued",
        "oregon-observed",
        "tokyo-choices",
        "tokyo-labels",
        "flash-measurements",
        "echo-issued",
        "echo-early",
        "echo-delays",
        "echo-lines",
        "echo-heights",
        "ion-issued",
    ):
        yield name + ".csv", (ROOT / "evidence" / (name + ".csv")).read_bytes()
    for f, k in (("docs/tables.md", "README.md"), ("NOTICE.md", "NOTICE.md")):
        yield k, (ROOT / f).read_bytes()


def archive(path):
    with ZipFile(path, "x") as z:
        for name, body in tables():
            item = ZipInfo(name, date_time=(2026, 12, 27, 0, 0, 0))
            item.compress_type = ZIP_DEFLATED
            item.external_attr = 0o100644 << 16
            z.writestr(item, body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    archive(parser.parse_args().out)
