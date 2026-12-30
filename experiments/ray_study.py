"""Register 016. Form every prediction from the six already published coefficients."""

from __future__ import annotations

import argparse
import json
import math
import re
from fractions import Fraction as F
from statistics import median

import numpy as np

from closure import comb, phasor_error, ray_model, ray_proof, repeat

from . import clock_holdout, data

INPUTS = (
    "experiments/RAYS.md",
    "experiments/ray_study.py",
    "experiments/ray-candidates.json",
    "experiments/clock-holdout.json",
    "experiments/clock_holdout.py",
    "src/closure/audio_code.py",
    "src/closure/repeat.py",
    "src/closure/comb.py",
    "src/closure/phasor_error.py",
    "src/closure/ray_model.py",
    "src/closure/ray_proof.py",
    "evidence/comb-outcome.json",
    "evidence/comb-prediction.json",
)
ISSUE = data.EVIDENCE / "ray-prediction.json"
SCORES = data.EVIDENCE / "ray-outcome.json"
NOTE = data.EVIDENCE / "ray-readback.json"
CANDIDATES = data.HERE / "ray-candidates.json"
STATIONS = {"target": "iq-b", "pilot": "iq-open"}
LIMIT = F(3, 40)
LOW, HIGH = F("2.066"), F("4.825")
INTERVAL = (LOW * F(37, 43), HIGH * F(43, 37))
OTHER = (-5, 0, 5)


def record(site):
    filename = "comb-outcome.json" if site == "target" else "comb-prediction.json"
    return json.loads((data.EVIDENCE / filename).read_bytes())[site]["measurement"]


def certify(tones, candidates):
    p, w = candidates["examples"], candidates["proposals"]
    proofs = {}
    for name, tolerance, bound, tests in (
        ("closest", F("0.064969"), None, ("focus",)),
        ("guard", F("0.7545"), None, ("guard",)),
        ("low", LIMIT, (0, 1, LOW), ("focus", "low")),
        ("high", LIMIT, (0, -1, HIGH), ("focus", "high")),
    ):
        multipliers = [ray_model.uniform(len(tones)), *(w[key] for key in tests)]
        rows = [
            ray_model.quadratic(tones, tolerance, v, guards=name == "guard", bound=bound)
            for v in multipliers
        ]
        tree = ray_proof.cover(rows, max_depth=42)
        if tree is None:
            raise ValueError(f"could not certify {name}")
        proofs[name] = {"conditions": list(tests), "cover": tree}
    fits = ray_model.fits
    between = ray_model.between
    if not (
        fits(p["closest"], tones, F("0.0649692"))
        and fits(p["guard"], tones, F("0.7546"), guards=True)
        and all(fits(p[name], tones, LIMIT) for name in ("low", "high", "edges"))
        and between(p["low"], 0, LOW, F("2.067"))
        and between(p["high"], 0, F("4.824"), HIGH)
        and all(between(p["edges"], k, F(37, 43), F(43, 37)) for k in (-5, 5))
    ):
        raise ValueError("two-copy construction failed")
    return proofs


def forecasts():
    candidates = json.loads(CANDIDATES.read_bytes())
    measurements = {site: record(site) for site in STATIONS}
    groups = {
        site: [phasor_error.pairs(s) for s in m["steps"][:5]] for site, m in measurements.items()
    }
    levels = [i for i in range(5) if all(len(g[i]) == 6 for g in groups.values())]
    if levels != [0, 1, 3]:
        raise ValueError("changed coverage")
    rows = []
    for site, measurement in measurements.items():
        for i in levels:
            point = candidates["other_fits"][f"{site}-{i + 1}"]
            if site == "target" and i == 0 and point != candidates["examples"]["closest"]:
                raise ValueError("primary fit changed")
            tones = groups[site][i]
            if not ray_model.fits(point, tones, F(1, 10)):
                raise ValueError("numerical proposal exceeds 10% reference allowance")
            spread = median(20000 * math.log10(b / a) for _, a, b, *_ in tones)
            for k in OTHER:
                value = ray_model.ratio(point, k)
                rows.append(
                    {
                        "site": site,
                        "level": i + 1,
                        "khz": k,
                        "samples": [s["samples"] for s in measurement["steps"][i]["sections"]],
                        "carrier_eighths": measurement["carrier_eighths"],
                        "rate": measurement["rate"],
                        "predicted_mdb": round(20000 * math.log10(abs(value))),
                        "predicted_mdeg": round(
                            1000 * math.degrees(math.atan2(value.imag, value.real))
                        ),
                        "median_mdb": round(spread),
                    }
                )
    return rows


def issue():
    """No waveform reads on this path, including during the proof."""
    tones = phasor_error.pairs(record("target")["steps"][0])
    return {
        "schema": "closure-ray-issue/1",
        "inputs": {k: data.digest(data.ROOT / k) for k in INPUTS},
        "proofs": certify(tones, json.loads(CANDIDATES.read_bytes())),
        "predictions": forecasts(),
        "primary": {
            "site": "target",
            "level": 1,
            "khz": 0,
            "strict_interval": [[x.numerator, x.denominator] for x in INTERVAL],
        },
    }


def public():
    note = json.loads(NOTE.read_bytes())
    if (
        note["tag"] != "predictions-016"
        or note["absent"] != [SCORES.name]
        or note["inputs"] != len(INPUTS)
        or note["files"] != {"evidence/ray-prediction.json": data.digest(ISSUE)}
        or not all(re.fullmatch(r"[0-9a-f]{40}", note[j]) for j in ("commit", "tag_object", "tree"))
    ):
        raise ValueError("missing a public prediction")


def projection(rx, samples, khz, carrier):
    x = rx.read(*samples)
    if rx.form == 1:
        x = x / (2 ** (rx.bits - 1))
    if len(x) != repeat.at(200, rx.rate):
        raise ValueError("changed projection window")
    weights = np.hanning(len(x))
    hz = 1000 * khz + carrier / 8 + np.asarray(comb.NEAR)
    phase = -2j * np.pi / rx.rate * hz[:, None] * np.arange(len(x))
    v = (np.exp(phase) * x * weights).sum(axis=1) / weights.sum()
    amplitudes = [round(10**9 * float(abs(t))) for t in v]
    return {
        "amplitude": amplitudes[0],
        "guards": amplitudes[1:],
        "phase_mdeg": round(1000 * math.degrees(float(np.angle(v[0])))),
    }


def score(row, first, second):
    a, b = first["amplitude"], second["amplitude"]
    ok = all(p["amplitude"] > 0 and p["amplitude"] >= 3 * max(p["guards"]) for p in (first, second))
    result = {**row, "first": first, "second": second, "usable": ok}
    if ok:
        db = round(20000 * math.log10(b / a))
        err = second["phase_mdeg"] - first["phase_mdeg"] - row["predicted_mdeg"]
        result.update(
            observed_mdb=db,
            phase_error_mdeg=(err + 180000) % 360000 - 180000,
            error_mdb={
                "two": abs(db - row["predicted_mdb"]),
                "same": abs(db),
                "median": abs(db - row["median_mdb"]),
            },
        )
    return result


def scores():
    public()
    plan = json.loads(ISSUE.read_bytes())
    if (
        plan["inputs"] != {k: data.digest(data.ROOT / k) for k in INPUTS}
        or plan["predictions"] != forecasts()
    ):
        raise ValueError("prediction inputs changed")
    if plan["primary"]["strict_interval"] != [[x.numerator, x.denominator] for x in INTERVAL]:
        raise ValueError("decision changed")
    receivers = {
        site: repeat.Receiver(clock_holdout.acquire(key, offline=True).read_bytes())
        for site, key in STATIONS.items()
    }
    outcomes = []
    for row in plan["predictions"]:
        rx = receivers[row["site"]]
        if row["rate"] != rx.rate:
            raise ValueError("receiver rate changed")
        first, second = (
            projection(rx, s, row["khz"], row["carrier_eighths"]) for s in row["samples"]
        )
        outcomes.append(score(row, first, second))
    (primary,) = [r for r in outcomes if (r["site"], r["level"], r["khz"]) == ("target", 1, 0)]
    result = (
        primary["usable"]
        and INTERVAL[0]
        < F(primary["second"]["amplitude"], primary["first"]["amplitude"])
        < INTERVAL[1]
    )
    return {
        "schema": "closure-ray-result/1",
        "prediction": data.digest(ISSUE),
        "primary_pass": result,
        "outcomes": outcomes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("issue", "scores", "replay"))
    stage = parser.parse_args().stage
    if stage == "issue":
        if SCORES.exists():
            raise ValueError("use replay for the published comparison")
        data.write(ISSUE, issue())
    elif stage == "scores":
        data.write(SCORES, scores())
    else:
        if (
            data.canonical(issue()) != ISSUE.read_text()
            or data.canonical(scores()) != SCORES.read_text()
        ):
            raise ValueError("published record changed")
        print("PASS all proof trees and 18 forecasts")
