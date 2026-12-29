"""Construct and verify examples of an alternative explanation for four measured lines."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from statistics import median

from closure import gain

from . import gain_exact as exact
from .data import EVIDENCE, digest, write
from .echo_files import RESERVED, SOURCE

BUDGETS = (3000, 5000, 10000)


def select(records):
    """Same two-sided requirement and file inclusion as the phase comparison."""
    selected = {}
    for stamp, group in sorted(records.items()):
        sats = {}
        for item in group["sweeps"]:
            v = item["tones"]
            if not v or v["ratio"] < 0.18:
                continue
            row = gain.ordered(v)
            if min(abs(row[0]), abs(row[3])) < 0.03 or min(abs(row[1]), abs(row[2])) < 1e-10:
                continue
            sats[item["slot"]] = v
        if len(sats) >= 4:
            for j, tones in sats.items():
                selected[f"{stamp}/{j}"] = tones
    return selected


def certify(data):
    """Rounded rational witness and rational lower bound checked independently."""
    result = {}
    for i in range(0, len(data), 32):
        keys = list(data)[i : i + 32]
        r = gain.fit([gain.ordered(data[k]) for k in keys])
        for k, lo, hi, h in zip(keys, r["lower"], r["upper"], r["gain"], strict=True):
            cert = {
                "lower": max(0, math.floor(lo * exact.PRECISION)),
                "upper": min(exact.PRECISION, math.ceil((hi + 1e-8) * exact.PRECISION)),
                "gain": [round((1 - 1e-9) * t * exact.WITNESS) for t in (h.real, h.imag)],
            }
            easy = cert["lower"]
            # A tight local fit is only a suggestion. Retain a lower bound
            # exclusively when the integer checker can independently prove it.
            for gap in (1, 2, 8, 32, 202):
                cert["lower"] = max(easy, cert["upper"] - gap)
                try:
                    exact.check(data[k], cert)
                    break
                except ValueError:
                    if cert["lower"] == easy:
                        raise
            else:
                raise ValueError("unverified gain bracket")
            result[k] = cert
    return result


def tally(samples, records):
    n = len(samples)
    result = {"sweeps": n, "files": len({k.split("/")[0] for k in samples})}
    if not n:
        return result
    if set(samples) != set(records):
        raise ValueError("coverage changed")
    for tick in BUDGETS:
        bins = Counter()
        for k, r in samples.items():
            raw = exact.exact_row(records[k])
            value = (
                "excluded"
                if r["lower"] > tick
                else "compatible"
                if r["upper"] <= tick
                else "unresolved"
            )
            if exact.quartic(raw, 0, 0, 1, tick) <= 0:
                if value == "excluded":
                    raise ValueError("flat conflicts with gain model")
                bins["flat"] += 1
            bins[value] += 1
        result[str(tick)] = {
            name: bins[name] for name in ("flat", "compatible", "excluded", "unresolved")
        }
    result["median_ticks"] = [median(r[v] for r in samples.values()) for v in ("lower", "upper")]
    return result


def study(dev_only=False):
    a = EVIDENCE / "echo-training.json"
    b = EVIDENCE / "echo-labels.json"
    sources = {a.name: digest(a)}
    cases = {SOURCE: json.loads(a.read_bytes())["labels"]}
    if not dev_only:
        more = json.loads(b.read_bytes())
        if set(more) != set(RESERVED):
            raise ValueError("expected all held recordings")
        cases.update(more)
        sources[b.name] = digest(b)
    series = {}
    for role, rows in cases.items():
        records = select(rows)
        samples = certify(records)
        info = tally(samples, records)
        series[role] = {"cases": samples, "summary": info}
        print(role, info, flush=True)
    return {
        "status": "exploratory, after issue of both prediction sets",
        "coefficient_sha256": sources,
        "gain_denominator": exact.WITNESS,
        "relative_residual_denominator": exact.PRECISION,
        "series": series,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--development-only", action="store_true")
    v = p.parse_args()
    doc = study(v.development_only)
    if not v.development_only:
        write(EVIDENCE / "gain.json", doc)
