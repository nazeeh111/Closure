"""Whiten, remove unconstrained nuisance columns, and measure what is left."""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import combinations

import numpy as np

TOL = 1e-10


def _finite(a, ndim):
    x = np.asarray(a, dtype=float)
    if x.ndim != ndim or not np.all(np.isfinite(x)):
        raise ValueError("invalid matrix or vector")
    return x


def _rank(s, scale=0.0):
    return int(np.sum(s > TOL * max(s[0] if len(s) else 0, scale)))


def matrix(rows):
    """Sparse dictionaries to a shared design. Missing endpoints get no fictitious edge."""
    names = sorted(set().union(*(row.keys() for row in rows)))
    return names, np.array([[r.get(c, 0.0) for c in names] for r in rows], float).reshape(
        len(rows), len(names)
    )


class Contrast:
    """Q @ nuisance = 0 and Q @ covariance @ Q.T = I.

    Q has as many rows as independent nuisance-free scalars, possibly zero.
    """

    def __init__(self, nuisance, covariance):
        self.N = n = _finite(nuisance, 2)
        cov = _finite(covariance, 2)
        if (
            len(n) == 0
            or cov.shape != (len(n), len(n))
            or not np.allclose(cov, cov.T, rtol=1e-10, atol=0)
        ):
            raise ValueError("need a nonempty symmetric covariance for all rows")
        try:
            self.W = np.linalg.solve(np.linalg.cholesky(cov), np.eye(len(n)))
        except np.linalg.LinAlgError as error:
            raise ValueError("need positive definite covariance") from error
        x = self.W @ n
        # Unit column scaling prevents the nuisance parameter units setting the numerical rank.
        norm = np.linalg.norm(x, axis=0)
        norm[norm == 0] = 1
        u, s, vt = np.linalg.svd(x / norm, full_matrices=True)
        k = _rank(s)
        self.Q = u[:, k:].T @ self.W
        self.recover = ((vt[:k].T / norm[:, None]) / s[:k]) @ u[:, :k].T @ self.W

    def witness(self, a, b):
        """Shift nuisance in world B so that it looks as much like A as possible."""
        a, b = _finite(a, 1), _finite(b, 1)
        if a.shape != b.shape or len(a) != len(self.N):
            raise ValueError("world dimensions disagree")
        delta = a - b
        shift = self.recover @ delta
        residual = self.W @ (delta - self.N @ shift)
        d2 = float(residual @ residual)
        return {
            "nuisance_shift": shift.tolist(),
            "distance2": d2,
            "indistinguishable": bool(
                math.sqrt(d2) <= TOL * max(1.0, np.linalg.norm(self.W @ delta))
            ),
        }

    def fit(self, y, design):
        y, design = _finite(y, 1), _finite(design, 2)
        if len(y) != len(self.N) or len(design) != len(y):
            raise ValueError("observation dimensions disagree")
        return fit(self.Q @ y, self.Q @ design, np.linalg.norm(self.W @ design))


def fit(y, design, scale=0.0):
    """Minimum-norm representative. A whole family fits if null is nonempty."""
    y, x = _finite(y, 1), _finite(design, 2)
    if len(y) != len(x) or not x.shape[1]:
        raise ValueError("bad design shape")
    # Avoid allocating a data-by-data matrix for a long campaign.
    u, s, vt = np.linalg.svd(x, full_matrices=len(x) < x.shape[1])
    k = _rank(s, scale)
    basis = vt[:k].T / s[:k]
    theta = basis @ (u[:, :k].T @ y)
    err = y - x @ theta
    return {
        "rank": k,
        "dof": len(y) - k,
        "singular": s.tolist(),
        "null": vt[k:].tolist(),
        "representative": theta.tolist(),
        "cov_identifiable": (basis @ basis.T).tolist(),
        "misfit": float(err @ err),
        "energy": float(y @ y),
    }


@dataclass(frozen=True)
class Bundle:
    """A single action delivers all listed rows with the stated joint probability."""

    name: str
    rows: tuple[int, ...]
    cost: float = 1.0
    availability: float = 1.0


def discriminate(predictions, nuisance, covariance, existing, actions):
    """Maximize worst pairwise *increment* of profiled Gaussian KL per unit cost.

    All worlds include the same rows and endpoints, including future observations.
    C can couple proposed and current errors. A new independent offset can make
    even a spectacular predicted contrast worthless.
    """
    means = _finite(predictions, 2)
    n = _finite(nuisance, 2)
    cov = _finite(covariance, 2)
    if len(means) < 2 or means.shape[1] != len(n) or cov.shape != (len(n), len(n)):
        raise ValueError("need at least two complete rival predictions")

    def distance(rows):
        if len(set(rows)) != len(rows) or any(
            type(i) is not int or not 0 <= i < len(n) for i in rows
        ):
            raise ValueError("invalid or repeated observation")
        if not rows:
            return np.zeros(len(means) * (len(means) - 1) // 2)
        a = list(rows)
        op = Contrast(n[a], cov[np.ix_(a, a)])
        z = means[:, a] @ op.Q.T
        return np.array([0.5 * float((x - y) @ (x - y)) for x, y in combinations(z, 2)])

    base = distance(existing)
    out = []
    for a in actions:
        if not 0 < a.cost < math.inf or not 0 <= a.availability <= 1 or not a.rows:
            raise ValueError("invalid candidate cost, availability or rows")
        new = distance(tuple(existing) + a.rows)
        gain = np.maximum(0.0, new - base)
        gain[gain < 1e-10 * np.maximum(1.0, base)] = 0.0
        out.append(
            {
                "action": a.name,
                "gain_nats": gain.tolist(),
                "score": float(a.availability * gain.min() / a.cost),
                "mean_score": float(a.availability * gain.mean() / a.cost),
            }
        )
    return sorted(out, key=lambda b: (-b["score"], -b["mean_score"], b["action"]))
