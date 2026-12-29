"""Bound how closely two lines times a real sinusoidal gain can fit four phasors.

This model tests one explanation for apparent extra lines in a dechirped
spectrum. A small residual does not establish either electronics or path count.
"""

from __future__ import annotations

import math

import numpy as np

GUARD = 1e-10
CORNERS = np.array([-1 - 1j, 1 - 1j, -1 + 1j, 1 + 1j])


def model(h, a, b):
    """Coefficients in increasing frequency order. Columns correspond to the input pair."""
    h = np.asarray(h)
    z = h.conj()
    return np.stack([z * a, a + z * b, b + h * a, h * b], axis=-1)


def projection(h, rows):
    """Least relative residual for a value of h, on unit-norm rows."""
    left, one, two, right = rows.T
    z = np.conj(h)
    x = h * left + one + z * two
    y = h * one + two + z * right
    size = (h * z).real
    diag = 1 + 2 * size
    det = 1 + 4 * size * size
    a = (diag * x - 2 * z * y) / det
    b = (diag * y - 2 * h * x) / det
    return np.linalg.norm(rows - model(h, a, b), axis=1), a, b


def fit(coefficients, *, tolerance=0.002, limit=1_500_000):
    """Bracket the minimum relative L2 residual over the *whole* gain disk.

    Input shape is (number of sweeps, 4), in the order low outer, low
    primary, high primary, high outer. A row can have any common scale,
    frequency offset or delay origin. The calculation assumes that the
    measured complex amplitudes refer to the stated four-frequency basis.
    """
    x = np.asarray(coefficients, dtype=complex)
    if x.ndim != 2 or not 1 <= len(x) <= 128 or x.shape[1] != 4 or not np.isfinite(x).all():
        raise ValueError("expected 1 to 128 finite complex quadruples")
    if (
        type(limit) is not int
        or limit < 1
        or not math.isfinite(tolerance)
        or not 0.0001 <= tolerance <= 0.1
    ):
        raise ValueError("invalid search budget or tolerance")
    peak = np.maximum(np.max(abs(x.real), axis=1), np.max(abs(x.imag), axis=1))
    if (peak <= 0).any():
        raise ValueError("an all-zero spectrum has no relative residual")
    scaled = x.real / peak[:, None] + 1j * (x.imag / peak[:, None])
    data = scaled / np.linalg.norm(scaled, axis=1, keepdims=True)
    n = len(data)
    row = np.arange(n)
    centres = np.zeros(n, dtype=complex)
    width = 0.5
    lower = np.full(n, np.inf)
    # Zero modulation gives the ordinary two-line fit.
    flat = np.hypot(abs(data[:, 0]), abs(data[:, 3]))
    best = flat.copy()
    h = np.zeros(n, dtype=complex)
    seen = 0
    while len(row):
        if seen + len(row) > limit:
            raise RuntimeError("gain search budget exhausted before bracketing the optimum")
        seen += len(row)
        radius = math.sqrt(2) * width
        # Projection onto a convex disk does not increase the distance
        # from the centre to any admissible point in the original square.
        probe = centres / np.maximum(1.0, 2 * abs(centres))
        residual, _, _ = projection(probe, data[row])
        changed = residual < best[row]
        if changed.any():
            np.minimum.at(best, row, residual)
            matches = np.flatnonzero(changed & (residual == best[row]))
            # Pick the first in an exact tie, including for repeated row indices.
            _, take = np.unique(row[matches], return_index=True)
            indices = matches[take]
            h[row[indices]] = probe[indices]
        # For a unit observation the fitted pair has norm at most sqrt(2).
        # Varying h changes the model operator by sqrt(2) times the change.
        bound = np.maximum(0.0, residual - 2 * radius - GUARD)
        refine = bound < best[row] + GUARD - tolerance
        np.minimum.at(lower, row[~refine], bound[~refine])
        if not refine.any():
            break
        if seen + int(refine.sum()) > limit or refine.sum() > 375_000:
            raise RuntimeError("gain search budget exhausted")
        width /= 2
        children = (centres[refine, None] + width * CORNERS).ravel()
        intersects = abs(children) <= 0.5 + math.sqrt(2) * width + GUARD
        row = np.repeat(row[refine], 4)[intersects]
        centres = children[intersects]
    # Refine the feasible point inside the bracket without relying on
    # local optimality. Project each neighbor onto the closed disk.
    directions = np.asarray([0.0, -1.0, 1.0, -1j, 1j, *CORNERS])
    normed = np.repeat(data, len(directions), axis=0)
    for j in range(22):
        candidates = h[:, None] + directions * (0.02 / 2**j)
        candidates /= np.maximum(1.0, 2 * abs(candidates))
        error = projection(candidates.ravel(), normed)[0].reshape(candidates.shape)
        h = candidates[np.arange(n), error.argmin(axis=1)]
    achieved, a, b = projection(h, data)
    upper = achieved + GUARD
    if (
        not np.isfinite(lower).all()
        or (lower > upper).any()
        or (upper - lower > tolerance + 3 * GUARD).any()
        or (abs(h) > 0.5 + GUARD).any()
    ):
        raise ArithmeticError("inconsistent gain fit")
    return {"lower": lower, "upper": upper, "flat": flat, "gain": h, "low": a, "high": b}


def classify(lower, upper, allowance):
    """The tolerance applies to the norm of the whole four-vector."""
    if not 0 <= lower <= upper or not math.isfinite(upper) or not 0 <= allowance <= 1:
        raise ValueError("invalid residual bracket or error allowance")
    if lower > allowance:
        return "excluded"
    return "compatible" if upper <= allowance else "unresolved"


def ordered(tones):
    """Order the fitted coefficients by dechirped audio frequency."""
    row = [complex(x, y) for x, y in tones["relative"]]
    if not isinstance(tones["first_hz"], (float, int)) or not isinstance(
        tones["second_hz"], (float, int)
    ):
        raise TypeError("invalid pair frequencies")
    if (
        not math.isfinite(tones["first_hz"] - tones["second_hz"])
        or tones["first_hz"] == tones["second_hz"]
    ):
        raise ValueError("need two distinct tones")
    return row if tones["first_hz"] < tones["second_hz"] else row[::-1]


def report(doc, threshold):
    """Give a witness in the unit norm convention for one echo-score file."""
    from collections import Counter

    if type(threshold) not in (int, float) or not 0 <= threshold <= 1:
        raise ValueError("use a four-coefficient relative error allowance from 0 to 1")
    rows = doc["observed"]["sweeps"]
    if type(rows) is not list or len(rows) > 10:
        raise ValueError("need an echo-score report with up to ten sweeps")
    cases = []
    for row in rows:
        i = row["slot"]
        if type(i) is not int or not 0 <= i <= 9 or any(r["slot"] == i for r in cases):
            raise ValueError("invalid or repeated sweep slot")
        tone = row["tones"]
        if tone is None:
            cases.append({"slot": i, "decision": "unsupported"})
            continue
        ratio = tone["ratio"]
        y = ordered(tone)
        if (
            not math.isfinite(ratio)
            or len(y) != 4
            or not np.isfinite(y).all()
            or abs(abs(complex(*tone["relative"][1])) - 1) > 1e-6
        ):
            raise ValueError("invalid ratios or phasors")
        if ratio < 0.18 or min(abs(y[0]), abs(y[3])) < 0.03 or min(abs(y[1]), abs(y[2])) < 1e-10:
            cases.append({"slot": i, "decision": "unsupported"})
            continue
        r = fit([y])
        lo, hi = (float(r[k][0]) for k in ("lower", "upper"))

        def pair(x):
            return [float(x.real), float(x.imag)]

        cases.append(
            {
                "slot": i,
                "decision": classify(lo, hi, threshold),
                "lower": lo,
                "upper": hi,
                "flat": float(r["flat"][0]),
                "gain": pair(r["gain"][0]),
                "low": pair(r["low"][0]),
                "high": pair(r["high"][0]),
            }
        )
    return {
        "schema": "closure-gain/1",
        "error_allowance": threshold,
        "meaning": "An example is a mathematical fit to four normalized coefficients. It does not identify a radio or a propagation mode.",
        "matched": len(rows),
        "counts": dict(Counter(q["decision"] for q in cases)),
        "sweeps": cases,
    }
