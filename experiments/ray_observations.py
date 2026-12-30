"""Recount the issued register, optionally remeasure the three held tones without NumPy."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import struct
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "evidence"


def require(value, message):
    if not value:
        raise ValueError(message)


def load(stem):
    return json.loads((E / f"{stem}.json").read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(station):
    name = "iq-b" if station == "target" else "iq-open"
    raw = (ROOT / f"work/data/code-{name}.wav").read_bytes()
    spec = json.loads((ROOT / "experiments/clock-holdout.json").read_bytes())[name]
    require(
        len(raw) == spec["bytes"]
        and hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == spec["blob"],
        "source mismatch",
    )
    require(raw[:4] == b"RIFF" and raw[8:12] == b"WAVE", "WAV")
    end = int.from_bytes(raw[4:8], "little") + 8
    pos = 12
    frames = []
    flags = None
    while pos < end:
        kind, size = struct.unpack_from("<4sI", raw, pos)
        pos += 8
        if kind == b"fmt ":
            flags = struct.unpack_from("<HHIIHH", raw, pos)
        elif kind == b"data":
            frames.append(raw[pos : pos + size])
        pos += size + (size % 2)
    require(end == pos and end <= len(raw) and flags, "WAV layout")
    mode, ch, rate, _, width, bits = flags
    require(
        ch == 2 and (mode, width, bits) == ((1, 4, 16) if station == "target" else (3, 8, 32)),
        "format",
    )
    return b"".join(frames), rate, width


def project(rx, samples, freq):
    data, rate, width = rx
    u, v = samples
    frames = struct.iter_unpack("<hh" if width == 4 else "<ff", data[u * width : v * width])
    scale = 32768 if width == 4 else 1
    x = [complex(r, i) / scale for r, i in frames]
    require(len(x) == v - u == round(rate / 5), "sample count")
    window = [math.sin(math.pi * j / (len(x) - 1)) ** 2 for j in range(len(x))]
    norm = math.fsum(window)
    signal = [z * w / norm for z, w in zip(x, window, strict=True)]
    out = []
    for df in (0, -25, 25, -35, 35, -45, 45):
        # Reduce cycles before calling the complex exponential.
        den = 8 * rate
        tick = 8 * df + freq
        a = [z * cmath.exp(-1j * math.tau * ((j * tick) % den) / den) for j, z in enumerate(signal)]
        out.append(complex(math.fsum(v.real for v in a), math.fsum(v.imag for v in a)))
    return {
        "amplitude": round(abs(out[0]) * 1e9),
        "guards": [round(abs(x) * 1e9) for x in out[1:]],
        "phase_mdeg": round(cmath.phase(out[0]) * 180000 / math.pi),
    }


def summarize(attempts):
    rows = [r for r in attempts if r["usable"]]
    return {
        "scheduled": len(attempts),
        "usable": len(rows),
        "sum_absolute_mdb": {
            k: sum(r["error_mdb"][k] for r in rows) for k in ("two", "same", "median")
        },
        "sum_absolute_phase_mdeg": sum(abs(r["phase_error_mdeg"]) for r in rows),
    }


def audit(*, raw=False):
    issue, receipt, measured = (load("ray-" + k) for k in ("prediction", "readback", "outcome"))
    h = digest(E / "ray-prediction.json")
    require(
        h == measured["prediction"] == receipt["files"]["evidence/ray-prediction.json"],
        "forecast receipt",
    )
    require(
        receipt["tag"] == "predictions-016" and receipt["absent"] == ["ray-outcome.json"],
        "public order",
    )
    for k, v in issue["inputs"].items():
        require(digest(ROOT / k) == v, f"changed {k}")
    results = measured["outcomes"]
    original = load("shape-issue")["first"]
    receivers = {}
    if raw:
        receivers = {k: source(k) for k in ("target", "pilot")}
    schedule = [(s, i, k) for s in ("target", "pilot") for i in (1, 2, 4) for k in (-5, 0, 5)]
    for (s, i, k), p, r in zip(schedule, issue["predictions"], results, strict=True):
        require((s, i, k) == (r["site"], r["level"], r["khz"]), "schedule")
        require(all(r[name] == v for name, v in p.items()), "forecast changed")
        saved = original["iq-b" if s == "target" else "iq-open"]
        copy = saved["copies"][0]
        rate = r["rate"]
        require(r["carrier_eighths"] == copy["carrier_eighths"], "carrier")
        first, second = r["first"], r["second"]
        for t, pair, actual in zip((150, 650), r["samples"], (first, second), strict=True):
            ms = saved["minute_ms"] + (12 + i) * 1000 + t
            start = (ms * rate + 500) // 1000 + copy["offset_frames"]
            require(pair == [start, start + round(rate / 5)], "sample window")
            if raw:
                require(rate == receivers[s][1], "rate")
                require(
                    project(receivers[s], pair, 8000 * k + r["carrier_eighths"]) == actual,
                    "native projection",
                )
        use = all(
            t["amplitude"] > 0 and all(3 * u <= t["amplitude"] for u in t["guards"])
            for t in (first, second)
        )
        require(r["usable"] == use, "coverage")
        if not use:
            require(set(r) == set(p) | {"first", "second", "usable"}, "weak row scored")
            continue
        db = round(20000 * (math.log10(second["amplitude"]) - math.log10(first["amplitude"])))
        diff = second["phase_mdeg"] - first["phase_mdeg"] - p["predicted_mdeg"]
        require(
            -180000 <= r["phase_error_mdeg"] < 180000
            and (diff - r["phase_error_mdeg"]) % 360000 == 0,
            "phase",
        )
        require(
            db == r["observed_mdb"]
            and r["error_mdb"]
            == {
                "two": abs(p["predicted_mdb"] - db),
                "same": abs(db),
                "median": abs(p["median_mdb"] - db),
            },
            "errors",
        )
    p = results[1]
    a, b = p["first"]["amplitude"], p["second"]["amplitude"]
    valid = p["usable"] and 2066 * 37 * a < 43000 * b and 37000 * b < 4825 * 43 * a
    require(valid == measured["primary_pass"], "registered decision")
    # Necessary fractional error just to close the gap between the predicted
    # upper end and the observed carrier, keeping the six inputs fixed.
    r = F(b, a)
    cost = max(F(), (r - F("4.825")) / (r + F("4.825")))
    return {
        "schema": "closure-ray-observation-check/1",
        "commit": receipt["commit"],
        "primary_pass": valid,
        "ratio": [r.numerator, r.denominator],
        "carrier_error_floor": [cost.numerator, cost.denominator],
        "scores": {
            s: {
                key: summarize(
                    [z for z in results if z["site"] == s and (key == "all" or z["khz"] != 0)]
                )
                for key in ("all", "outer")
            }
            for s in ("target", "pilot")
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw", action="store_true", help="reproject 252 native frequencies and windows"
    )
    values = parser.parse_args()
    result = audit(raw=values.raw)
    require(result == load("ray-observation-check"), "summary changed")
    print(
        "PASS 18 held changes", "and 252 native projections" if values.raw else "", result["scores"]
    )
