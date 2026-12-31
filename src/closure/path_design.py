"""Choose a withheld frequency with a provable departure from unchanged amplitude.

The numerical search suggests inequalities. A successful proof covers
the entire two-copy model, including fits the optimizer did not find.
Complete certificates and concrete counterexamples travel with a plan.
"""

from __future__ import annotations

import math
from fractions import Fraction as F

import numpy as np

from . import path_search, ray_model
from .path_search import _multipliers, _residual

RESERVED = (-5, 0, 5)


def _gain(v, ind, k):
    """Log later/earlier magnitude at a new tone and its real gradient."""
    c = np.insert(v[2:5] + 1j * v[5:8], ind, 1)
    p = v[0] / 2
    a, b = math.cos(k * p), math.sin(k * p) / math.sin(p)
    dx = -0.5 * math.sin(k * p) * k
    dy = 0.5 * (k * a - b * math.cos(p)) / math.sin(p)
    x = c[0] * a + c[1] * b
    y = c[2] * a + c[3] * b
    if min(abs(x), abs(y)) < 1e-11:
        raise ValueError("null extrapolation")
    g = np.delete([-a / x, -b / x, a / y, b / y], ind)
    z = (dx * c[2] + dy * c[3]) / y - (dx * c[0] + dy * c[1]) / x
    return math.log(abs(y / x)), np.r_[z.real, 0, g.real, -g.imag], y


def _extreme(data, fit, tol, k, sign):
    """Interior proposals for the smallest or largest gain at index k."""
    v, i = fit[3].copy(), fit[4]
    limit = tol * tol
    w = abs(data[1])
    for mu in [0.07, 0.015, 0.003, 0.0006, 0.00012, 0.000024, 0.0000048]:
        for _ in range(12):
            r, J, c, X, Y, den = _residual(data, v, i)
            slack = limit - abs(r) ** 2
            if min(slack) <= 0:
                raise ValueError("no strict feasible initialization")
            z, grad, y = _gain(v, i, k)
            cost = sign * z - mu * np.log(slack).sum()
            p = (J.conj() * r[:, None]).real
            jac = sign * grad + 2 * mu * ((1 / slack) @ p)
            hess = (
                2
                * mu
                * (
                    (J.conj().T @ (J / slack[:, None])).real
                    + 2 * p.T @ (p / (slack * slack)[:, None])
                )
                + np.eye(8) * 0.001
            )
            d = np.linalg.solve(hess, jac)
            if jac @ d < 1e-9:
                break
            step = 1
            while step > 1e-6:
                u = v - step * d
                u[0] = np.clip(u[0], 1e-5, np.pi)
                if np.max(abs(u)) < 60:
                    new = limit - abs(_residual(data, u, i, False)) ** 2
                    if min(new) > 0 and sign * _gain(u, i, k)[0] - mu * np.log(
                        new
                    ).sum() < cost - 0.01 * step * (jac @ d):
                        v = u
                        break
                step *= 0.5
            else:
                break
    r, J, c, X, Y, den = _residual(data, v, i)
    z, _, y = _gain(v, i, k)
    weights = mu / (limit - abs(r) ** 2) * w / den**2
    scale = weights.mean()
    prop = _multipliers(weights / scale, abs(Y) / w / abs(X))
    prop["constraint"] = round(sign * 0.5 / (abs(y) ** 2 * scale) * ray_model.WEIGHT)
    return ray_model.encode(v[0], v[1], c), prop, math.exp(z)


def unchanged(point, k, tol):
    """Can both measurements have exactly equal magnitudes at this frequency?"""
    factor = (1 - tol) / (1 + tol)
    return ray_model.between(point, k, factor, 1 / factor)


def _trial(tones, k, fit, tol):
    point = fit[1]
    ratio = abs(ray_model.ratio(point, k))
    if unchanged(point, k, tol):
        return {"status": "unchanged_possible", "example": point}
    data = path_search.arrays(tones, False)
    direction = 1 if ratio > 1 else -1
    bounds = {}
    for sign in (direction, -direction):
        try:
            with np.errstate(all="raise", under="ignore"):
                witness, prop, z = _extreme(data, fit, float(tol), k, sign)
                if ray_model.fits(witness, tones, tol) and unchanged(witness, k, tol):
                    return {"status": "unchanged_possible", "example": witness}
        except (np.linalg.LinAlgError, ArithmeticError, ValueError):
            continue
        if not 1e-5 < z < 1e5 or not 0 < sign * prop["constraint"] < 10**15:
            continue
        for margin in (0.0005, 0.015, 0.15):
            h = F(round(z * 100000 * (1 - margin * sign)), 100000)
            if h <= 0:
                continue
            proof = path_search.exclusion(
                tones, tol, guards=False, proposals=(fit[2], prop), bound=(k, sign, h)
            )
            if proof is not None:
                bounds["lower" if sign == 1 else "upper"] = {
                    "ratio": [h.numerator, h.denominator],
                    "proof": proof,
                }
                break
    if not bounds:
        return {"status": "open"}
    return {"status": "bounded", **bounds}


def interval(row, tol):
    """Conservative measured ratio, allowing error at both new readings."""
    a = F(*row["lower"]["ratio"]) * (1 - tol) / (1 + tol) if "lower" in row else None
    b = F(*row["upper"]["ratio"]) * (1 + tol) / (1 - tol) if "upper" in row else None
    return a, b


def priority(row, tol):
    """Largest proved factor away from unchanged amplitude. One means no guarantee."""
    a, b = interval(row, tol)
    return max(F(1), a or F(0), 1 / b if b else F(0))


def select(rows, tol):
    """Rank guarantees, resolving ties by absolute offset and then signed index."""
    choices = [r for r in rows if priority(r, tol) > 1]
    if not choices:
        return None
    return min(choices, key=lambda r: (-priority(r, tol), abs(r["khz"]), r["khz"]))["khz"]


def plan(tones, tol):
    if len(tones) != 6:
        return {
            "training": {"status": "open", "reason": "coverage"},
            "choices": [],
            "selected_khz": None,
        }
    fit = path_search.propose(tones, guards=False, starts=5)
    result = path_search.check(tones, tol, fit=fit)
    choices = []
    if result["status"] == "possible":
        for k in RESERVED:
            try:
                child = _trial(tones, k, fit, tol)
            except (ValueError, ArithmeticError):
                child = {"status": "open"}
            choices.append({"khz": k, **child})
    return {"training": result, "choices": choices, "selected_khz": select(choices, tol)}


def score(choice, reading, tol):
    """Use the same strict measured interval that was fixed before the reveal."""
    a, b = interval(choice, tol)
    if reading is None:
        return {"status": "unusable"}
    k, x, y, *_ = reading
    if choice["khz"] != k:
        raise ValueError("unexpected channel")
    ratio = F(y, x)
    inside = (a is None or a < ratio) and (b is None or ratio < b)
    return {
        "status": "inside" if inside else "miss",
        "amplitude_ratio": [ratio.numerator, ratio.denominator],
    }
