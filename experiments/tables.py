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


def clock_replays():
    yield (
        "source",
        "prefix_s",
        "rate_hz",
        "first_frame_ms",
        "old_errors",
        "new_errors",
        "fade_s",
        "initial_labels",
        "selected",
        "read",
        "remaining",
        "within_loss",
        "minute_if_unique",
        "label_offset_ms",
    )
    for k, r in sorted(load("clock-samples")["cases"].items()):
        a, p = r["observed"], r["plan"]
        matches = a["matches"]
        only = r["timestamp_comparison"][0] if len(matches) == 1 else {}
        yield (
            k,
            r["acquisition_seconds"],
            r["rate"],
            r["first_ms"],
            r["original_errors"],
            p["wrong_bits"],
            p["erased_run_s"],
            len(r["labels"]),
            len(a["slots"]),
            a["answers"].count("0") + a["answers"].count("1"),
            len(matches),
            int(a["within_fade"]),
            only.get("minute"),
            only.get("start_minus_stamp_ms"),
        )


def clock_schedules():
    yield (
        "old_errors",
        "labels",
        "schedule",
        "span_s",
        "kept_s",
        "slot",
        "followup_minute",
        "second",
    )
    for r in load("slot-study")["cases"]:
        for i, q in enumerate(r["plan"]["sparse"]["plans"], 1):
            for s in q["slots"]:
                m, t = divmod(s, 60)
                yield r["original_errors"], len(r["labels"]), i, q["span"], q["count"], s, m + 1, t


def packets():
    q = load("comb-prediction")
    return (
        ("W2NAF", load("comb-outcome")["target"]),
        ("N6GN", q["pilot"]),
        ("reference", q["source"]),
    )


def tone_lines():
    yield (
        "source",
        "level",
        "window",
        "start_sample",
        "stop_sample",
        "rate_hz",
        "baseband_hz",
        "carrier_offset_hz",
        "amplitude_units",
        "phase_mdeg",
        "guard_units",
        "minus25",
        "plus25",
        "minus35",
        "plus35",
        "minus45",
        "plus45",
    )
    for name, packet in packets():
        t = packet["measurement"]
        for s in t["steps"]:
            for w, r in zip(("early", "late"), s["sections"], strict=True):
                for k, v in zip((-4000, -3000, -2000, 2000, 3000, 4000), r["lines"], strict=True):
                    yield (
                        name,
                        s["step"] + 1,
                        w,
                        *r["samples"],
                        t["rate"],
                        k,
                        t["carrier_eighths"] / 8,
                        v["amplitude"],
                        v["phase_mdeg"],
                        max(v["guards"]),
                        *v["guards"],
                    )


def tone_results():
    yield (
        "source",
        "level",
        "early",
        "guards",
        "usable",
        "eligible",
        "spread_mdb",
        "gain_hit",
        "after_one_loss_mdb",
        "phase_negative_mdeg",
        "phase_positive_mdeg",
        "phase_hit",
    )
    for name, packet in packets():
        for guard, q in sorted(packet["checks"].items()):
            for r in q["pairs"]:
                phase = [
                    r["phase"].get(key, {}).get("remaining_mdeg")
                    for key in ("negative", "positive")
                ]
                yield (
                    name,
                    r["step"] + 1,
                    int(r["step"] < 5),
                    guard,
                    len(r["usable_hz"]),
                    int(r["eligible"]),
                    (r["gain"] or {}).get("spread_mdb"),
                    int(r["gain"]["over_2db"]) if r["gain"] else None,
                    (r["one_loss"] or {}).get("spread_mdb"),
                    *phase,
                    int(any(v is not None and v > 20000 for v in phase)) if r["phase"] else None,
                )


def tone_alignment():
    study = load("tone-shift")
    yield ("source", *study["columns"])
    for k, name in [("iq-b", "W2NAF"), ("iq-open", "N6GN")]:
        for r in study["records"][k]["rows"]:
            yield name, *r


def tone_error():
    yield (
        "source",
        "level",
        "error_scale",
        "retained_hz",
        "lower",
        "upper",
        "gain_num",
        "gain_den",
        "phase_udeg_num",
        "phase_udeg_den",
        "slope_udeg_num",
        "slope_udeg_den",
        "interval_count",
    )
    for row in load("phasor-study")["plans"]:
        q = row["result"]
        w = q["witness"]
        yield (
            "W2NAF" if row["source"] == "target" else "N6GN",
            row["step"] + 1,
            row["basis"],
            " ".join(map(str, q["frequencies_hz"])),
            q["lower"] / q["units"],
            q["upper"] / q["units"],
            *w["gain"],
            *w["phase_udeg"],
            *w["slope_udeg"],
            len(q["excluded_intervals"] or []),
        )


def band_support():
    yield (
        "record",
        "index",
        "center_hz",
        "level_mdb",
        "phase_mdeg",
        "weakest_ppm",
        "membership",
        "in_example",
    )
    for name, item in load("shape-bounds")["records"].items():
        q = item["fits"]["joint"]
        for r in item["contrasts"]:
            k = r["index"]
            status = next(g for g in ("always_kept", "always_dropped", "exchangeable") if k in q[g])
            yield (
                name,
                k,
                r["center_hz"],
                r["level_mdb"],
                r["phase_mdeg"],
                r["weakest_ppm"],
                status,
                int(k in q["witness"]["kept"]),
            )


def spectral_matches():
    yield (
        "window",
        "held_copy",
        "candidate_copy",
        "lower",
        "upper",
        "minimum_relative_correction",
        "maximum_of_minimum",
        "same_copy",
    )
    q = load("shape-check")
    for mode, s in q["comparisons"].items():
        for j, b in enumerate(s["pairs"], 1):
            for i, v in enumerate(b, 1):
                lo, hi = v["minimum_relative_error_ppm"]
                yield (
                    mode,
                    j,
                    i,
                    v["lower"] / q["score_scale"],
                    v["upper"] / q["score_scale"],
                    lo / 1e6,
                    hi / 1e6,
                    int(i == j),
                )


def carrier_test():
    """Preserve all 18 pre-issued choices and both projections at each additional line."""
    yield (
        "receiver",
        "level",
        "offset_khz",
        "first_frame",
        "second_frame",
        "frame_count",
        "rate_hz",
        "baseband_hz",
        "issued_change_mdb",
        "issued_phase_mdeg",
        "median_change_mdb",
        "usable",
        "first_nano",
        "second_nano",
        "first_guard_nano",
        "second_guard_nano",
        "observed_change_mdb",
        "phase_error_mdeg",
        "pair_absolute_error_mdb",
        "unchanged_absolute_error_mdb",
        "median_absolute_error_mdb",
        "primary",
        "primary_pass",
    )
    record = load("ray-outcome")
    for row in record["outcomes"]:
        site = "W2NAF" if row["site"] == "target" else "N6GN"
        primary = (site, row["level"], row["khz"]) == ("W2NAF", 1, 0)
        a, b = row["samples"]
        x, y = row["first"], row["second"]
        err = row.get("error_mdb", {})
        yield (
            site,
            row["level"],
            row["khz"],
            a[0],
            b[0],
            a[1] - a[0],
            row["rate"],
            row["carrier_eighths"] / 8,
            row["predicted_mdb"],
            row["predicted_mdeg"],
            row["median_mdb"],
            int(row["usable"]),
            x["amplitude"],
            y["amplitude"],
            max(x["guards"]),
            max(y["guards"]),
            row.get("observed_mdb"),
            row.get("phase_error_mdeg"),
            err.get("two"),
            err.get("same"),
            err.get("median"),
            int(primary),
            int(record["primary_pass"]) if primary else None,
        )


def omitted_tones():
    """Separate error scales and retain the unresolved part of each interval."""
    yield (
        "receiver",
        "level",
        "error_scale",
        "omitted_count",
        "omit_first_khz",
        "omit_second_khz",
        "excluded_through",
        "fits_by",
        "units",
        "comparison_allowance",
        "comparison_result",
    )
    for row in load("path-study")["cases"]:
        omitted = row["omit_khz"]
        a, b = row["excluded"], row["possible"]
        relative = row["basis"] == "relative"
        t = 900 if relative else 10000
        unit = 100 if relative else 10000
        yield (
            "W2NAF",
            1,
            row["basis"],
            len(omitted),
            *(omitted + [None] * (2 - len(omitted))),
            a / unit,
            b / unit,
            "percent" if relative else "guards",
            t / unit,
            "excluded" if t <= a else "fits" if t >= b else "open",
        )


def _sweeps():
    for name, code in (("trace", "MHJ45"), ("arctic", "TR169")):
        yield name, code, [r for r in load(name + "-local")["decisions"] if r["slot"] % 96 != 95]


def sweep_issued():
    """Only predictions and original ingredients. Keep all abstentions."""
    yield (
        "station",
        "slot",
        "utc",
        "read_utc",
        "signs",
        "issued",
        "direction",
        "vote",
        "slope",
        "min_flips",
        "keep_if_support_known",
        "keep_one_error",
    )
    for _, station, rows in _sweeps():
        for r in rows:
            q = r["sign"] or {}
            yield (
                station,
                r["slot"],
                r["utc"],
                r["read_utc"],
                r["support"],
                int(bool(q.get("direction"))),
                q.get("direction"),
                q.get("vote"),
                q.get("slope"),
                q.get("changes"),
                q.get("keep"),
                q.get("keep_one_error"),
            )


def _km(v):
    return None if v is None else f"{v / 2e6:.7f}".rstrip("0").rstrip(".")


def sweep_observed():
    yield (
        "station",
        "slot",
        "utc",
        "delta_km",
        "previous_km",
        "paired",
        "hit",
        "vote_points",
        "minimum_proof",
        "fixed_order_reads",
        "min_losses",
        "min_mixed_faults",
        "positions_queried",
        "numeric_direction",
        "calibration_invariant",
    )
    panels = load("trace-panels")["sites"]
    for name, station, rows in _sweeps():
        actual = load(name + "-outcome")["local"]["rows"]
        for q, info in zip(rows, panels[station]["rows"], strict=True):
            j = q["slot"]
            if info["slot"] != j:
                raise ValueError("sweep order")
            r = actual[j]
            used = r["paired"]
            sign = r["sign"]
            yield (
                station,
                j,
                q["utc"],
                _km(r["delta"]),
                _km(r["previous"]),
                int(used),
                int(r["truth"] == sign["direction"]) if used else None,
                (1 + r["truth"] * sign["vote"]) / 2 if used else None,
                info.get("shortest"),
                info.get("ordered"),
                info.get("loss"),
                info.get("mixed"),
                info.get("queries"),
                info.get("numeric"),
                int(info["invariant"] is not None) if "invariant" in info else None,
            )


def sweep_arrivals():
    yield (
        "block_utc",
        "source",
        "target",
        "source_last_start_utc",
        "predicted_index",
        "predicted_utc",
        "predicted_direction",
        "observed_index",
        "observed_direction",
        "paired",
        "timing_hit",
        "timing_and_sign_hit",
        "inner_gap_seconds",
    )
    for r in load("trace-outcome")["remote"]["rows"]:
        hit = r["choice"] == r["peak"]
        yield (
            r["block"],
            "AL945",
            "MHJ45",
            r["last_read"],
            r["choice"],
            r["target_start"],
            r["direction"],
            r["peak"],
            r["peak_direction"],
            int(r["paired"]),
            int(hit) if r["paired"] else None,
            int(hit and r["peak_direction"] == r["direction"]) if r["paired"] else None,
            r["guard_s"],
        )


def sweep_recovery():
    yield (
        "station",
        "slot",
        "utc",
        "hypothetical_only",
        "matched",
        "add_to_16",
        "lowest_km",
        "highest_km",
        "guaranteed_direction",
        "both_possible_every_placement",
        "in_cheapest",
        "in_swap",
        "required_for_pass",
    )
    q = load("arctic-design")
    slots = load("arctic-local")["decisions"]
    for r in q["candidates"]:
        j = r["slot"]
        yield (
            "TR169",
            j,
            slots[j]["utc"],
            1,
            r["matched"],
            r["cost"],
            _km(r["outer"][0]),
            _km(r["outer"][1]),
            r["direction"] or None,
            int(r["both_signs_every_placement"]),
            int(j in q["plans"]["misses"]["slots"]),
            int(j in q["plans"]["meets"]["slots"]),
            int(j in q["required_for_pass"]),
        )


def tables():
    for function in (
        timing,
        crests,
        windows,
        directions,
        spacing,
        quarters,
        peak_forecasts,
        clock_replays,
        clock_schedules,
        tone_lines,
        tone_results,
        tone_alignment,
        tone_error,
        carrier_test,
        omitted_tones,
        band_support,
        spectral_matches,
        sweep_issued,
        sweep_observed,
        sweep_arrivals,
        sweep_recovery,
    ):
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
        "comparison-witness",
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
