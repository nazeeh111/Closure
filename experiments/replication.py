"""Separate power-only prediction from held complex spectra on fixed days."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import numpy as np

from closure.fringe import estimate
from closure.inputs import sigmf_frames, utc
from closure.network import decode
from closure.recordings import separate

from .data import ROOT, digest, write
from .power import RULES as POWER_RULES
from .power import label, summary

RULES = (
    *POWER_RULES,
    "experiments/REPLICATION.md",
    "experiments/replication.py",
    "src/closure/recordings.py",
    "src/closure/network.py",
    "src/closure/radio.py",
)
CASES = {
    "ohio": ("2027-02-13", "EN80", 3_330_000, True, True),
    "england": ("2027-02-13", "IO91", 14_670_000, True, False),
    "pair": ("2027-02-13", "FN21", 10_000_000, True, None),
    "practice": ("2024-05-10", "FN21", 10_000_000, None, None),
}


def register():
    return {
        "format": "closure/spacing-replication/1",
        "methods": {p: digest(ROOT / p) for p in RULES},
        "predictions": {
            key: {
                "day_utc": date,
                "square": grid,
                "center_hz": hz,
                "distinct_reference": key == "pair",
                "same_window_meets_rule": same,
                "later_window_meets_rule": later,
            }
            for key, (date, grid, hz, same, later) in CASES.items()
            if key != "practice"
        },
    }


def identity(path):
    path = path / "signal.sigmf-meta" if path.is_dir() else path
    if path.suffix not in {".sigmf-meta", ".sigmf-data"}:
        raise ValueError("provide a SigMF pair")
    with path.with_suffix(".sigmf-data").open("rb") as f:
        samples = hashlib.file_digest(f, "sha256").hexdigest()
    return {"metadata": digest(path.with_suffix(".sigmf-meta")), "samples": samples}


def frames(key, path):
    date, _, frequency, _, _ = CASES[key]
    start = utc(date + "T00:00:00Z")
    last = -1
    for t, rate, tune, x in sigmf_frames(path, 20):
        pos = t - start
        if (
            pos <= last
            or pos % 20
            or pos >= 86400
            or rate != 10
            or tune != frequency
            or x.shape != (200,)
        ):
            raise ValueError("wrong day, time grid, sample rate or centre frequency")
        yield pos // 60, pos % 60, x
        last = pos
    if last == -1:
        raise ValueError("no complete 20-second frames")


def redact(key, path, second=None):
    """Custodian only. No complex samples, locations or human identifiers leave this step."""
    if (key == "pair") != (second is not None):
        raise ValueError("only the pair trial requires a second reference")
    if second is not None:
        separate(path, second)
    first = identity(path)
    target = identity(second) if second is not None else first
    values = [None] * 1440
    for minute, offset, x in frames(key, path):
        if offset == 0 and np.isfinite(x).all():
            values[minute] = (abs(np.asarray(x, complex)) ** 2).tolist()
    if identity(path) != first:
        raise ValueError("recording changed during redaction")
    return {"trial": key, "source": first, "reference": target, "power": values}


def _check(record):
    key = record["trial"]
    if key not in CASES:
        raise ValueError("unknown trial")
    distinct = record["source"]["samples"] != record["reference"]["samples"]
    if distinct != (key == "pair") or (not distinct and record["source"] != record["reference"]):
        raise ValueError("inconsistent reference identity")
    return key


def issue(redacted):
    """Analyst only. This function has no voltage file argument."""
    raw = redacted.read_bytes()
    obj = decode(raw)
    key = _check(obj)
    if set(obj) != {"trial", "source", "reference", "power"} or len(obj["power"]) != 1440:
        raise ValueError("invalid power file")
    forecasts = []
    for block in obj["power"]:
        if block is None:
            forecasts.append(None)
            continue
        if (
            not isinstance(block, list)
            or len(block) != 200
            or any(type(x) not in (int, float) for x in block)
        ):
            raise ValueError("expected 200 linear power values")
        a = np.asarray(block, float)
        if not np.isfinite(a).all() or np.min(a) < 0:
            raise ValueError("invalid linear power")
        r = {"status": "clipped"} if np.max(a) >= 0.999**2 else estimate(a, 10)
        forecasts.append({k: round(v, 8) if isinstance(v, float) else v for k, v in r.items()})
    return {
        "trial": key,
        "source": obj["source"],
        "reference": obj["reference"],
        "redacted_sha256": hashlib.sha256(raw).hexdigest(),
        "protocol": register(),
        "predictions": forecasts,
    }


def score(receipt, expected, target):
    raw = receipt.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("unverified predictions, reference not opened")
    doc = decode(raw)
    key = _check(doc)
    if doc["protocol"] != register() or len(doc["predictions"]) != 1440:
        raise ValueError("different protocol or missing forecast windows")
    if identity(target) != doc["reference"]:
        raise ValueError("reference differs from precommitted file")
    same, later = [None] * 1440, [None] * 1440
    for minute, offset, x in frames(key, target):
        if offset == 0:
            same[minute] = label(x)
        elif offset == 40:
            later[minute] = label(x)
    if identity(target) != doc["reference"]:
        raise ValueError("reference changed during scoring")
    result = {"trial": key, "prediction_sha256": expected}
    for name, truth, hypothesis in zip(
        ("same", "later"), (same, later), CASES[key][-2:], strict=True
    ):
        r = summary(doc["predictions"], truth)
        if hypothesis is None:
            status = "no prediction"
        elif r["favorable"] is None:
            status = "untested"
        elif r["favorable"] == hypothesis:
            status = "consistent"
        else:
            status = "contradicted"
        result[name] = {**r, "outcome": status}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    public = sub.add_parser("register")
    redact_cmd = sub.add_parser("redact")
    issue_cmd = sub.add_parser("issue")
    verify = sub.add_parser("score")
    redact_cmd.add_argument("trial", choices=list(CASES))
    redact_cmd.add_argument("path", type=Path)
    redact_cmd.add_argument("--second", type=Path)
    issue_cmd.add_argument("redacted", type=Path)
    verify.add_argument("receipt", type=Path)
    verify.add_argument("target", type=Path)
    verify.add_argument("--sha256", required=True)
    for parser in (public, redact_cmd, issue_cmd, verify):
        parser.add_argument("out", type=Path)
    a = p.parse_args()
    if a.command == "register":
        write(a.out, register())
    elif a.command == "redact":
        write(a.out, redact(a.trial, a.path, a.second))
    elif a.command == "issue":
        write(a.out, issue(a.redacted))
    else:
        write(a.out, score(a.receipt, a.sha256, a.target))
