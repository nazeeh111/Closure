"""Post-reveal prefix and selected-second replays for six receiver recordings."""

from __future__ import annotations

import json
from datetime import datetime

from closure import clock_reader, clock_samples, time_slots

from . import clock_holdout, data

# The dates, lengths, spectra and earlier analyses were already known.
# Parameter choices are part of an engineering demonstration.
# acquisition, horizon, original errors, duration of erased burst, wrong new bits
CASES = {
    "iq-a": (160, 4, 1, 5, 1),
    "iq-b": (85, 1, 0, 0, 0),
    "tone-a": (115, 1, 1, 0, 0),
    "tone-b": (120, 1, 0, 0, 0),
    "tone-c": (110, 3, 1, 0, 1),
    "iq-open": (72, 1, 1, 0, 0),
}


def sample(key):
    raw = clock_holdout.acquire(key, offline=True).read_bytes()
    iq = key.startswith("iq")
    sec, minutes, errors, fade, wrong = CASES[key]
    tape = clock_samples.Tape(raw, iq=iq)
    initial = tape.acquire(sec, errors=errors)
    cal = initial["calendar"]
    design = time_slots.design(
        cal["labels"], step=cal["frames"], minutes=minutes, fade=fade, errors=wrong
    )
    result = tape.check(initial, design)
    # A second check using information from the first six minutes.
    reference = clock_reader.decode(raw, iq=iq, prefix=True)
    return {
        "hash": tape.digest,
        "source": key,
        "acquisition_seconds": sec,
        "rate": tape.rate,
        "available": tape.layout["available"],
        "reader": initial["reader"],
        "carrier_hz": initial.get("translated", {}).get("carrier_hz"),
        "first_ms": initial["frames"][0]["start_ms"],
        "frames": initial["frames"],
        "original_errors": errors,
        "labels": cal["labels"],
        "plan": design,
        "observed": result,
        "full_analysis": {"fragment": reference["fragment"], "extra_bit": reference["extra_bit"]},
    }


def replay():
    cases = {key: sample(key) for key in CASES}
    names = json.loads(clock_holdout.TARGET.read_bytes())
    clock_holdout.check_names(names)
    for key, r in cases.items():
        units = r["observed"]["matches"]
        stamp = (
            clock_holdout.reference_time(key, names[key])
            if key in names
            else datetime.fromisoformat("2021-11-15T19:07:49Z")
        )
        r["timestamp_comparison"] = clock_reader.intervals(
            [j["label"] for j in units],
            r["first_ms"],
            {"available": r["available"], "sample_rate": r["rate"]},
            stamp,
        )
        # Only compare the start here, no end-of-file score.
        for q in r["timestamp_comparison"]:
            del q["end"], q["end_minus_stamp_ms"]
    return {
        "schema": "closure-clock-samples/1",
        "status": "post-reveal demonstration",
        "cases": cases,
    }


def replay_masked(r):
    """Blank every normalized sample outside acquisition and the selected intervals."""
    raw = clock_holdout.acquire(r["source"], offline=True).read_bytes()
    iq = r["source"].startswith("iq")
    tape = clock_samples.Tape(raw, iq=iq)
    body = bytearray(tape.data)
    ranges = [(0, r["acquisition_seconds"] * tape.rate)]
    ranges += [
        (m["sample"], m["sample"] + tape.rate)
        for m in r["observed"]["measurements"]
        if "shifts" in m
    ]
    for base, start, stop in zip(tape.chunks, tape.edges[:-1], tape.edges[1:], strict=True):
        end = base + (stop - start) * tape.stride
        body[base:end] = bytes(end - base)
        for a, b in ranges:
            first = max(start, a)
            last = min(stop, b)
            if first < last:
                i = base + (first - start) * tape.stride
                j = i + (last - first) * tape.stride
                body[i:j] = tape.data[i:j]
    isolated = clock_samples.Tape(bytes(body), iq=iq)
    initial = isolated.acquire(r["acquisition_seconds"], errors=r["original_errors"])
    p = r["plan"]
    plan = time_slots.design(
        initial["calendar"]["labels"],
        step=initial["calendar"]["frames"],
        minutes=p["horizon_minutes"],
        fade=p["erased_run_s"],
        errors=p["wrong_bits"],
    )
    if (
        initial["frames"] != r["frames"]
        or initial["calendar"]["labels"] != r["labels"]
        or plan != p
        or isolated.check(initial, plan) != r["observed"]
    ):
        raise ArithmeticError("unscheduled samples changed the decision")
    if any(a < prev for (a, _), (_, prev) in zip(ranges[1:], ranges[:-1], strict=True)):
        raise ValueError("overlapping sample intervals")
    return tape.layout["available"] - sum(b - a for a, b in ranges)


def mask_check():
    cases = json.loads((data.EVIDENCE / "clock-samples.json").read_bytes())["cases"]
    return {
        "schema": "closure-masked-clock/1",
        "omitted_samples": {k: replay_masked(v) for k, v in cases.items()},
    }


if __name__ == "__main__":
    data.write(data.EVIDENCE / "clock-samples.json", replay())
