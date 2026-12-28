"""Replay the one realized draw per minute and compare estimates with complete populations."""

from __future__ import annotations

import csv
import json
from hashlib import sha512

import numpy as np

from closure.buffer import select
from closure.survey import estimate, lottery, measure_clip

from .data import EVIDENCE, write
from .paired import streams

DAY = "2024-05-10"
LEVEL = 0.5
TICKETS = EVIDENCE / "clip-tickets.json"


def census(rows, picks):
    """Expected rates across all ten equiprobable draws, conditional on these data."""
    n = len(rows)
    tickets, observations, counts, choices = [], [], [], []
    above = unseen = 0
    best = 0
    for values, chosen in zip(rows, picks, strict=True):
        if len(values) != 5 or chosen is None:
            raise ValueError("this census requires a priority on every minute")
        above += sum(j is not None and j > LEVEL for j in values)
        unseen += values.count(None)
        best += values[chosen] is not None and values[chosen] > LEVEL
        for t in range(10):
            k, c = lottery(chosen, t)
            tickets.append(k == chosen)
            observations.append(values[k])
            counts.append(c)
            choices.append(values[k] is not None and values[k] > LEVEL)
    expected = estimate(observations, counts, LEVEL)
    if (
        abs(expected["estimated_over_fraction"] - above / (5 * n)) > 1e-10
        or abs(expected["estimated_over_or_unresolved_fraction"] - (above + unseen) / (5 * n))
        > 1e-10
        or sum(tickets) != 6 * n
    ):
        raise ValueError("expectation disagrees with full data")
    return {
        "total_clips": 5 * n,
        "total_over": above,
        "total_unresolved": unseen,
        "over_fraction": round(above / (5 * n), 9),
        "over_or_unresolved_fraction": round((above + unseen) / (5 * n), 9),
        "priority_naive_fraction": round(best / n, 9),
        "survey_naive_expectation": round(sum(choices) / (10 * n), 9),
        "weighted_expectation": round(expected["estimated_over_fraction"], 9),
        "weighted_upper_expectation": round(expected["estimated_over_or_unresolved_fraction"], 9),
    }


def tokyo():
    with (EVIDENCE / "tokyo-choices.csv").open() as f, (EVIDENCE / "tokyo-labels.csv").open() as g:
        rows, picks = [], []
        for a, b in zip(csv.DictReader(f), csv.DictReader(g), strict=True):
            if any(a[k] != b[k] for k in ("day", "minute")):
                raise ValueError("misaligned Tokyo data")
            rows.append([float(b[f"clip_{k}_hz"]) for k in range(5)])
            picks.append(int(a["selected"]))
        return census(rows, picks)


def receiver(frames, tickets):
    """Independent replay in memory from raw samples, without the SigMF exporter."""
    kept = [row for row in frames if np.isfinite(row).all()]
    labels, first, observed, tenths = [], [], [], []
    data = sha512()
    for x, ticket in zip(kept, tickets, strict=True):
        amp = abs(x.astype(np.complex128)).reshape(60, 10).mean(axis=1)
        chosen = select(amp)["offset_s"] // 12
        index, count = lottery(chosen, ticket)
        segments = x.reshape(5, 120)
        data.update(segments[index].astype("<c8").tobytes())
        row = [measure_clip(v, 10) for v in segments]
        labels.append(row)
        first.append(chosen)
        observed.append(row[index])
        tenths.append(count)
    return {
        "census": census(labels, first),
        "realized": estimate(observed, tenths, LEVEL),
        "saved_data_sha512": data.hexdigest(),
    }


def check(x=None):
    if x is None:
        x = streams(DAY, "storm")
    if x.shape != (1440, 10, 600):
        raise ValueError("unexpected recording shape")
    tickets = json.loads(TICKETS.read_text())
    return {
        "threshold_hz": LEVEL,
        "tokyo": tokyo(),
        **{
            name: receiver(x[:, column], [int(i) for i in tickets[name]])
            for name, column in (("multiband", 4), ("single", 9))
        },
    }


if __name__ == "__main__":
    write(EVIDENCE / "clip-survey.json", check())
