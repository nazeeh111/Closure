"""Match timestamp-free HF fragments after removing an affine baseline.

Input blocks contain one median per 10 s. Real missing bins are never imputed.
A score is a shape comparison and does not measure propagation speed.
"""

from __future__ import annotations

import itertools
import math
from pathlib import Path

import numpy as np

from .network import decode

LENGTH = 90
MINS = 72
PERMUTATIONS = tuple(itertools.permutations(range(4)))


def block(v):
    """Convert one 15-minute trace to an array with explicit missing bins."""
    if not isinstance(v, (list, tuple, np.ndarray)) or len(v) != LENGTH:
        raise ValueError("need 90 ten-second values per quarter hour")
    if any(
        a is not None
        and (
            isinstance(a, (bool, np.bool_))
            or not isinstance(a, (float, int, np.integer, np.floating))
            or not math.isfinite(a)
        )
        for a in v
    ):
        raise ValueError("use finite measurements and null for missing bins")
    return np.array(v, dtype=float)


def _fit(y, t):
    """Remove a line on common support, limit large residuals, centre and normalize."""
    g = np.column_stack([np.ones(len(t)), t])
    r = y - g @ np.linalg.lstsq(g, y, rcond=None)[0]
    r -= np.median(r)
    scale = 1.4826 * np.median(abs(r))
    if scale < 1e-8:
        return None
    r = np.clip(r, -3 * scale, 3 * scale)
    r -= r.mean()
    return r / np.linalg.norm(r)


def normalized(values):
    y = block(values)
    valid = np.isfinite(y)
    if int(valid.sum()) < MINS:
        return None
    z = _fit(y[valid], np.flatnonzero(valid))
    if z is None:
        return None
    y[valid] = z
    return [round(float(x), 8) if np.isfinite(x) else None for x in y]


def similarity(left, right):
    """Pairwise common-support, robust detrended correlation."""
    a, b = block(left), block(right)
    ix = np.flatnonzero(np.isfinite(a) & np.isfinite(b))
    if len(ix) < MINS:
        return None
    p, q = (_fit(v[ix], ix) for v in (a, b))
    if p is None or q is None:
        return None
    return round(float(np.clip(p @ q, -1, 1)), 8)


def order(scores):
    """Return the unique highest sum for assigning four fragments one-to-one."""
    a = np.asarray(scores, dtype=float)
    if a.shape != (4, 4) or np.any(~np.isfinite(a)):
        raise ValueError("need four scoreable fragments and four complete comparisons each")
    ranking = sorted(
        ((round(sum(float(a[j, k]) for j, k in enumerate(p)), 8), p) for p in PERMUTATIONS),
        reverse=True,
    )
    gap = round(ranking[0][0] - ranking[1][0], 8)
    return {
        "assignment": list(ranking[0][1]) if gap > 0 else None,
        "gap": gap,
        "total": ranking[0][0],
        "alternative": list(ranking[1][1]),
    }


def match(reference, unknown):
    """Align one fragment without using its true label or its file position."""
    if len(reference) != 4:
        raise ValueError("need four reference quarters")
    score = [similarity(unknown, r) for r in reference]
    if any(q is None for q in score):
        return {"choice": None, "scores": score, "gap": None}
    best, runner = sorted(score, reverse=True)[:2]
    return {
        "choice": score.index(best) if best > runner else None,
        "scores": score,
        "gap": round(best - runner, 8),
    }


def recover(reference, queries):
    """Accept from one to four traces, never assuming any ordering of the queries."""
    if not 1 <= len(queries) <= 4:
        raise ValueError("supply one to four unlabeled fragments")
    singles = [match(reference, q) for q in queries]
    out = {"independent": singles, "joint": None}
    if len(singles) == 4 and all(None not in v["scores"] for v in singles):
        out["joint"] = order([v["scores"] for v in singles])
    return out


def read_fragments(filename):
    doc = decode(Path(filename).read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or set(doc) != {"reference", "queries"}:
        raise ValueError("expected reference and queries arrays")
    return recover(doc["reference"], doc["queries"])
