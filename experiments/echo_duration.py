"""Keep the 120 s limit, disclose the stopped attempt and test both end crops."""

from __future__ import annotations

import argparse
import json
import math
from copy import deepcopy

from closure import sounder, sweeps

from . import echo, echo_side
from . import echo_files as inputs
from . import echo_observe as observe
from . import echo_score as scoring
from .data import EVIDENCE, ROOT, digest, write

FIRST = "21d147d550a2b26bab4dfbca6e73a751392f52fe7f1914bdef32c0126c9daaf1"
SECOND = "0eab77e03d045e131a5614e420e4a86671430ae80f1a29b8a39439e308366b10"
SIDE = "3705bbe07b8a073a647234e25c95d75caf9aba9e6654cd0872e908b9642e0f7f"
ROLE = "N6RFM-40m"
STAMP = "1642"
COUNT = 5825808
RATE = 48000
LIMIT_S = 120
DURATION = EVIDENCE / "echo-duration.json"
SENSITIVITY = EVIDENCE / "echo-duration-check.json"
SIDE_CHECK = EVIDENCE / "echo-side-check.json"
RULES = (
    "experiments/DURATION.md",
    "experiments/echo_duration.py",
    "evidence/echo-prefix-readback.json",
)


def exception():
    """Only header and prior file identity checks, also for the pre-score record."""
    group = inputs.catalog()[ROLE]
    name = group[STAMP]
    if inputs.CAT[name]["blob"] != "cfd361f80e23de0f191a03856490873be17c9746":
        raise ValueError("unexpected exception identity")
    path = inputs.file(name, ROLE)
    with sounder.pcm(path) as f:
        if (f.getframerate(), f.getnframes(), f.getnchannels(), f.getsampwidth()) != (
            RATE,
            COUNT,
            1,
            2,
        ):
            raise ValueError("unexpected audio header")
    return path


def declaration():
    records = echo.verify_prefix(FIRST, SECOND)
    echo_side.verify(SIDE)
    path = exception()
    if records[ROLE][STAMP]["status"] != "no_pilot":
        raise ValueError("unanticipated early decision")
    try:
        sounder.audio(path)
    except ValueError as exc:
        message = str(exc)
        if message != "expected a nonempty recording of at most two minutes":
            raise
    else:
        raise ValueError("expected the duration failure")
    return {
        "schema": "closure-echo-duration/1",
        "forecast_sha256": FIRST,
        "prefix_sha256": SECOND,
        "side_sha256": SIDE,
        "rules": {k: digest(ROOT / k) for k in RULES},
        "file": path.name,
        "sha256": digest(path),
        "frames": COUNT,
        "rate_hz": RATE,
        "duration_s": COUNT / RATE,
        "scheduled": 110,
        "prefix": "no_pilot",
        "limit_s": LIMIT_S,
        "alternative_windows_s": [[0, 120], [1.371, 121.371]],
        "first_attempt": {
            "completed_file_calls_before_exception": 86,
            "stopped_at": 87,
            "exception": "ValueError",
            "reason": message,
            "prompt": "python -m experiments.echo score --gh --forecast-sha "
            + FIRST
            + " --prefix-sha "
            + SECOND,
            "local_log_sha256": "ec89927e7a8d1e1a66223ffe6413c97e6e9c382ba555ed16c6bd842c0e016141",
            "stored_target_labels": False,
            "computed_scores": False,
            "austin_present": False,
        },
    }


def measure(prefix, *, replaying):
    observe.preflight(inputs.RESERVED, prefix, replaying=replaying)
    groups = inputs.catalog()
    result = {}
    for role in inputs.RESERVED:
        series = {}
        for stamp, name in groups[role].items():
            if (role, stamp) == (ROLE, STAMP):
                exception()
                row = {**sweeps.summary([]), "sweeps": [], "unavailable": "over_duration"}
            else:
                row = sweeps.measure(inputs.file(name, role))
            series[stamp] = observe.numeric(row)
        result[role] = series
        print("Sweeps", role, len(series), flush=True)
    return result


def window(offset):
    """Apply the unchanged label picker to one declared 120 s span."""
    if type(offset) is not int or offset not in (0, COUNT - LIMIT_S * RATE):
        raise ValueError("undeclared crop")
    with sounder.pcm(exception()) as f:
        f.setpos(offset)
        samples, _ = sounder._read(f, LIMIT_S * RATE)
    result = sweeps.label(sounder.resample(samples, RATE))
    for row in result["sweeps"]:
        row["start_s"] += offset / RATE
    if result["train_start_s"] is not None:
        result["train_start_s"] += offset / RATE
    return observe.numeric(result)


def decisions(report, phase):
    return {
        "primary": report["primary"]["passes"],
        "both_stations": report["both_stations"],
        "austin": report["austin"]["passes"],
        "shape": report["shape"]["passes"],
        "phase_transfer": phase["same_site"],
        "specific": phase["specific"],
        "by_group": {
            r: {
                "coupling": report["coupling"][r]["passes"],
                "static": report["spatial"][r]["improves_on_static_geometry"],
                "beats_oracle": report["early"][r]["beats_oracle"],
                "signal_controls": report["early"][r]["beats_both_signal_controls"],
                "phase": phase["groups"][r]["passes"],
                "phase_checks": {
                    k: v
                    for k, v in (phase["groups"][r]["checks"] or {}).items()
                    if k != "angular_error_rad"
                },
            }
            for r in inputs.RESERVED
        },
    }


def score(observed, prefix, heights, supplement):
    forecast = json.loads(echo.FORECAST.read_bytes())["forecast"]
    training = json.loads(echo.TRAIN.read_bytes())

    def evaluate(records):
        report = scoring.report(training, forecast, prefix, records, heights)
        if (
            math.dist(
                report["shape"]["calibration"],
                json.loads(echo.FORECAST.read_bytes())["predictions"]["shape_reference"],
            )
            > 1e-8
        ):
            raise ValueError("shape reference changed")
        report.update(forecast_sha256=FIRST, prefix_sha256=SECOND)
        return report, echo_side.summarize(supplement, records)

    report, sign = evaluate(observed)
    outcome = decisions(report, sign)
    stress = {"baseline": outcome}
    for label, offset in [("first", 0), ("last", COUNT - LIMIT_S * RATE)]:
        alt = deepcopy(observed)
        trial = alt[ROLE][STAMP] = window(offset)
        other, phase = evaluate(alt)
        check = decisions(other, phase)
        if other["primary"] != report["primary"]:
            raise ValueError("an abstention was scored")
        stress[label] = {
            "offset_frames": offset,
            "measurement": trial,
            "decisions": check,
            "unchanged": check == outcome,
            "spatial": other["spatial"][ROLE],
            "coupling": other["coupling"][ROLE],
            "phase": phase["groups"][ROLE]["checks"],
        }
    return report, sign, stress


def run(sha, *, offline, gh, replaying):
    echo.check_receipt(DURATION, sha)
    prefix = echo.verify_prefix(FIRST, SECOND)
    supplement = echo_side.verify(SIDE)
    inputs.prepare(["reference", inputs.SOURCE, *inputs.RESERVED], offline=offline, gh=gh)
    if json.loads(DURATION.read_bytes()) != declaration():
        raise ValueError("duration declaration changed")
    if replaying:
        echo.check_archive(echo.TRAIN, observe.training())
    records = measure(prefix, replaying=replaying)
    inputs.prepare(["ionosonde"], offline=offline, gh=gh)
    heights = scoring.soundings(inputs.file(inputs.AUSTIN, "ionosonde"))
    report, phase, stress = score(records, prefix, heights, supplement)
    for path, doc in [
        (echo.LABELS, records),
        (echo.AUSTIN, heights),
        (echo.SCORES, report),
        (SIDE_CHECK, phase),
        (SENSITIVITY, stress),
    ]:
        if replaying:
            echo.check_archive(path, doc)
        else:
            write(path, doc)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["register", "score", "check"])
    p.add_argument("--sha")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--offline", action="store_true")
    g.add_argument("--gh", action="store_true")
    args = p.parse_args()
    if args.action == "register":
        inputs.absent(["ionosonde"])
        if any(
            path.exists()
            for path in (echo.LABELS, echo.AUSTIN, echo.SCORES, SIDE_CHECK, SENSITIVITY)
        ):
            raise ValueError("cannot register after scores")
        echo.commit(DURATION, declaration())
    else:
        check = args.action == "check"
        receipt = DURATION.with_suffix(".sha256").read_text().split()[0] if check else args.sha
        run(receipt, offline=args.offline, gh=args.gh, replaying=check)
