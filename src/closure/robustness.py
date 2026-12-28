"""Exact perturbation margins in normalized trace space and a finite label check."""

from __future__ import annotations

from collections import Counter
from math import asin, degrees

import numpy as np

from .recovery import PERMUTATIONS, block, normalized


def boundary(reference, query):
    """Distance from one trace to the nearest competing classification boundary.

    Work on one support mask for all four candidates. With a different mask,
    the original pairwise matcher may use different samples for each comparison.
    Report no margin in that case.
    """
    if len(reference) != 4:
        raise ValueError("need four templates")
    arrays = [block(t) for t in [query, *reference]]
    m = np.isfinite(arrays[0])
    if any(not np.array_equal(np.isfinite(a) & m, m) for a in arrays[1:]):
        return None
    signals = [
        normalized([float(v) if keep else None for keep, v in zip(m, a, strict=True)])
        for a in arrays
    ]
    if any(z is None for z in signals):
        return None
    u = np.asarray(signals, float)[:, m]
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    y = u[0]
    templates = u[1:]
    scores = templates @ y
    winner = int(scores.argmax())
    walls = []
    for j, x in enumerate(templates):
        if j == winner:
            continue
        normal = templates[winner] - x
        length = np.linalg.norm(normal)
        if length < 1e-10:
            return None
        radius = float(np.clip((normal @ y) / length, 0, 1))
        walls.append((radius, j))
    radius, other = min(walls)
    return {
        "winner": winner,
        "rival": other,
        "radius": radius,
        "angle_deg": degrees(asin(radius)),
        "support": int(m.sum()),
    }


def permutation_distribution(choices):
    """Exact score-count histogram under independent exchangeable labels per hour.

    Conditions on the guesses and abstentions. A shared permutation reassigns
    all four labels in an hour. Python integers avoid loss of combinatorial counts.
    """
    if len(choices) > 24:
        raise ValueError("one UTC day at most")
    hist = Counter({0: 1})
    correct = 0
    for row in choices:
        if len(row) != 4 or any(
            x is not None and (type(x) is not int or not 0 <= x <= 3) for x in row
        ):
            raise ValueError("each hour needs four guesses in 0..3 or null")
        correct += sum(k == x for k, x in enumerate(row))
        counts = Counter(
            sum(k == x for k, x in zip(labels, row, strict=True)) for labels in PERMUTATIONS
        )
        new = Counter()
        for s, c in hist.items():
            for t, m in counts.items():
                new[s + t] += m * c
        hist = new
    total = sum(hist.values())
    tail = sum(c for k, c in hist.items() if k >= correct)
    return {
        "observed": correct,
        "draws": str(total),
        "as_high": str(tail),
        "conditional_tail": tail / total,
        "mean": sum(k * c for k, c in hist.items()) / total,
        "histogram": {str(k): str(c) for k, c in sorted(hist.items())},
    }


def schedule_envelope(choices, hours):
    """Leave every possible contiguous, non-wrapping run of full hours out."""
    if type(hours) is not int or not 0 < hours < len(choices):
        raise ValueError("choose a positive duration shorter than the schedule")
    count = len(choices) - hours + 1
    parts = []
    for start in range(count):
        rows = choices[:start] + choices[start + hours :]
        hits = sum(i == k for r in rows for i, k in enumerate(r))
        support = sum(v is not None for row in rows for v in row)
        if support:
            parts.append((hits / support, start, hits, support))
    if not parts:
        return None
    value, start, hits, support = min(parts)
    return {
        "start": start,
        "duration": hours,
        "remaining_hits": hits,
        "remaining_n": support,
        "min_fraction": value,
    }
