"""A conditional test for a shared, first-order dispersive response on a common tuner."""

from __future__ import annotations

import numpy as np


def weights(freq_mhz, target_mhz, *, dispersion):
    """Unique interpolation with an additive IF shift and a fractional error.

    The third basis function tests a shared 1/f term. No turning-height or TEC
    estimate is implied for oblique HF.
    """
    f = np.asarray(freq_mhz, float)
    if f.ndim != 1 or len(f) != (3 if dispersion else 2) or len(np.unique(f)) != len(f):
        raise ValueError("use two or three distinct frequencies")
    if not (np.all((f > 0) & np.isfinite(f)) and 0 < target_mhz < np.inf) or target_mhz in f:
        raise ValueError("need a distinct positive target")
    x = np.r_[f, target_mhz]
    terms = [np.ones_like(x), x]
    if dispersion:
        terms.append(1 / x)
    design = np.stack(terms)
    if np.linalg.cond(design[:, :-1]) > 1e8:
        raise ValueError("ill-conditioned frequency set")
    return np.linalg.solve(design[:, :-1], design[:, -1])


def predict15(offsets):
    """A predetermined primary triplet and higher-frequency alternative."""
    out = {}
    for name, bands in (("affine", (10, 20)), ("low", (5, 10, 20)), ("high", (10, 20, 25))):
        if all(offsets.get(k) is not None for k in bands):
            y = np.array([offsets[k] for k in bands])
            if not np.isfinite(y).all():
                raise ValueError("omit unsupported measurements")
            w = weights(bands, 15, dispersion=len(y) == 3)
            out[name] = round(float(w @ y), 8)
    return out
