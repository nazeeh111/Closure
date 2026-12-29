"""Readable projections of the frozen JSON. Check or write a named stage only."""

from __future__ import annotations

import argparse
import csv
import io
import json

from closure.sweeps import compare, coupling

from . import echo
from .data import EVIDENCE
from .echo_files import RESERVED, SOURCE
from .echo_models import MODES


def utc(key):
    return f"2024-04-08T{key[:2]}:{key[2:]}:00Z" if key else ""


def issued(forecast):
    yield (
        "receiver_band",
        "scheduled_utc",
        "source_utc",
        "gap_min",
        "copied_us",
        *(k + "_us" for k in MODES),
        *(k + "_km" for k in MODES),
        "static_us",
        "static_km",
    )
    series = [(role, r["files"], r["fixed_us"]) for role, r in sorted(forecast["radios"].items())]
    for group, records, fixed in series + [("AU930", forecast["austin"], None)]:
        for key, d in sorted(records.items()):
            v = d or {}
            yield (
                group,
                utc(key),
                utc(v.get("source")),
                v.get("minutes"),
                v.get("same_us"),
                *(v.get("delays_us", {}).get(k) for k in MODES),
                *(v.get("heights_km", {}).get(k) for k in MODES),
                fixed,
                forecast["fixed_km"],
            )


def early(prefix):
    yield (
        "receiver_band",
        "utc",
        "status",
        "rate_hz",
        "read_frames",
        "issue_s",
        "delay_us",
        "folded_us",
        "autocorrelation_us",
        "shape_real",
        "shape_imag",
        "phase_lower",
        "phase_upper",
        "mirror_height",
        "peak_to_floor",
        "pcm_sha256",
    )
    for role, group in sorted(prefix.items()):
        for key, d in sorted(group.items()):
            info = d["prefix"]
            yield (
                role,
                utc(key),
                d["status"],
                info["rate_hz"],
                info["read_frames"],
                info["issue_s"],
                d.get("delay_us"),
                d.get("folded_us"),
                d.get("autocorrelation_us"),
                *d.get("shape", (None, None)),
                *d.get("phase_residual_fraction", (None, None)),
                d.get("mirror_height"),
                d.get("peak_to_floor"),
                info["pcm_sha256"],
            )


def outcomes(prefix, labels):
    yield (
        "receiver_band",
        "utc",
        "development",
        "forecast_status",
        "pair_status",
        "guard_s",
        "matched_sweeps",
        "usable_sweeps",
        "sweep_mad_us",
        "prediction_us",
        "observed_us",
        "ae_us",
        "within_125_us",
    )
    for role, group in sorted(labels.items()):
        for key, d in sorted(group.items()):
            r = prefix[role][key]
            test = compare(r, d)
            error = test["errors_us"].get("delay_us")
            yield (
                role,
                utc(key),
                int(role == SOURCE),
                r["status"],
                test["status"],
                test["guard_s"],
                d["matched"],
                d["usable"],
                d["mad_us"],
                r.get("delay_us"),
                d["spacing_us"],
                error,
                int(error <= 125) if error is not None else None,
            )


def lines(labels):
    yield (
        "receiver_band",
        "utc",
        "slot",
        "start_s",
        "match",
        "primary_hz",
        "secondary_hz",
        "ratio",
        "interval_us",
        "eligible",
        "left_phase_score",
        "right_phase_score",
    )
    for role, group in sorted(labels.items()):
        for key, d in sorted(group.items()):
            for row in d["sweeps"]:
                q = row["tones"] or {}
                qualifies = bool(q and q["ratio"] >= 0.18)
                yield (
                    role,
                    utc(key),
                    row["slot"],
                    row["start_s"],
                    row["score"],
                    q.get("first_hz"),
                    q.get("second_hz"),
                    q.get("ratio"),
                    q.get("spacing_us"),
                    int(qualifies),
                    *(coupling(q["relative"]) if qualifies else (None, None)),
                )


def heights(forecast, scores):
    """Keep every scheduled Austin epoch including the absent source."""
    yield (
        "scheduled_utc",
        "source_utc",
        "sounder_utc",
        "hmF2_km",
        "two_minus_one_km",
        "F_minus_E_km",
        "three_minus_one_km",
        "static_km",
    )
    matches = scores["austin"]["matched"]
    for key, row in sorted(forecast["austin"].items()):
        rec = matches.get(key)
        when = ""
        if rec:
            h, rem = divmod(rec["utc_s"], 3600)
            m, s = divmod(rem, 60)
            when = f"2024-04-08T{h:02}:{m:02}:{s:02}Z"
        yield (
            utc(key),
            utc(row["source"]) if row else None,
            when,
            rec["hmF2_km"] if rec else None,
            *(
                row["heights_km"][k] if row else None
                for k in ("two_minus_one", "F_minus_E", "three_minus_one")
            ),
            forecast["fixed_km"],
        )


def encode(rows):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    for row in rows:
        writer.writerow(round(x, 9) if type(x) is float else x for x in row)
    return buf.getvalue().encode()


def stage(name):
    if name == "forecast":
        yield "echo-issued", issued(json.loads(echo.FORECAST.read_bytes())["forecast"])
        return
    training = json.loads(echo.TRAIN.read_bytes())
    targets = json.loads(echo.PREFIX.read_bytes())["records"]
    if set(targets) != set(RESERVED):
        raise ValueError("incomplete prefix")
    prefix = {SOURCE: training["prefix"], **targets}
    if name == "early":
        yield "echo-early", early(prefix)
    elif name == "score":
        labels = {SOURCE: training["labels"], **json.loads(echo.LABELS.read_bytes())}
        yield "echo-delays", outcomes(prefix, labels)
        yield "echo-lines", lines(labels)
        yield (
            "echo-heights",
            heights(
                json.loads(echo.FORECAST.read_bytes())["forecast"],
                json.loads(echo.SCORES.read_bytes()),
            ),
        )
    else:
        raise ValueError("unknown echo stage")


def export(name, *, check=False):
    for stem, rows in stage(name):
        path = EVIDENCE / (stem + ".csv")
        content = encode(rows)
        if check or path.exists():
            if content != path.read_bytes():
                raise ValueError(f"changed table {stem}")
        else:
            with path.open("xb") as f:
                f.write(content)
        print("PASS", path.name, len(content.splitlines()) - 1, "rows", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("forecast", "early", "score"))
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    export(a.stage, check=a.check)
