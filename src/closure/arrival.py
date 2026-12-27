"""Conditional inference on consistently picked crests, including geometric rivals."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .geometry import Site, slowness
from .inverse import Bundle, Contrast, discriminate


@dataclass(frozen=True)
class Pick:
    name: str
    site: Site
    time_s: float
    sigma_s: float


def _quantile(t, p, q):
    i = np.argsort(t)
    return np.interp(q, np.cumsum(p[i]), t[i])


def fronts(
    tx: Site,
    picks: list[Pick],
    targets: dict[str, Site],
    *,
    speeds=None,
    bearings=None,
    fractions=(0.5, 0.25, 0.75),
    target_sigma_s=300.0,
):
    """Profile out launch time under several bounce-point assignments. No target data."""
    if (
        len(picks) < 2
        or len({p.name for p in picks}) != len(picks)
        or set(targets) & {p.name for p in picks}
        or not targets
    ):
        raise ValueError("need distinct training names and disjoint targets")
    if not fractions or not all(0 < f < 1 for f in fractions) or not 0 < target_sigma_s < np.inf:
        raise ValueError("invalid route or timing uncertainty")
    if speeds is None:
        speeds = np.geomspace(100, 1200, 51)
    if bearings is None:
        bearings = np.arange(0, 360, 5)
    grid = np.array([(s, b) for s in speeds for b in bearings])
    slow = np.array([slowness(b, s) for s, b in grid])
    times = np.array([x.time_s for x in picks])
    sigma = np.array([x.sigma_s for x in picks])
    if not np.isfinite(times).all() or not np.all((sigma > 0) & np.isfinite(sigma)):
        raise ValueError("invalid timing")
    w = 1 / sigma**2
    points = [x.site for x in picks] + list(targets.values())
    n = len(picks)
    results = []
    predictions = []
    weights = []
    for frac in fractions:
        feet = [tx.at(z, frac) for z in points]
        origin = Site.from_unit(sum(f.unit for f in feet[:n]))
        xy = np.array([origin.xy(f) for f in feet])
        lags = slow @ xy.T
        intercept = ((times - lags[:, :n]) @ w) / w.sum()
        arrivals = lags + intercept[:, None]
        chi2 = ((arrivals[:, :n] - times) ** 2) @ w
        best = int(np.argmin(chi2))
        z = xy[:n] - np.average(xy[:n], axis=0, weights=w)
        s = np.linalg.svd(z / sigma[:, None], compute_uv=False)
        projection = Contrast(np.ones((n, 1)), np.diag(sigma**2)).fit(times, xy[:n])
        results.append(
            {
                "fraction": frac,
                "rank": projection["rank"],
                "geometry_singular_km_per_s": s.tolist(),
                "null": projection["null"],
                "unbounded_slowness_s_km": projection["representative"],
                "speed_m_s": float(grid[best, 0]),
                "azimuth_to_deg": float(grid[best, 1]),
                "chi2": float(chi2[best]),
                "train_fit_s": arrivals[best, :n].tolist(),
                "target_s": dict(zip(targets, arrivals[best, n:].tolist(), strict=True)),
            }
        )
        predictions.append(arrivals[:, n:])
        weights.append(-0.5 * chi2)
    logw = np.concatenate(weights)
    prob = np.exp(logw - logw.max())
    prob /= prob.sum()
    # Convolve the conditional crest times with pick and intercept uncertainty.
    # Stratified Gaussian quadrature, with fixed nodes for reproducible predictions.
    from statistics import NormalDist

    noise = np.array([NormalDist().inv_cdf((i + 0.5) / 51) for i in range(51)])
    noise *= np.sqrt(target_sigma_s**2 + 1 / w.sum())
    out = {}
    for name, values in zip(targets, np.concatenate(predictions).T, strict=True):
        z = (values[:, None] + noise).ravel()
        q = _quantile(z, np.repeat(prob / len(noise), len(noise)), [0.05, 0.5, 0.95])
        out[name] = q.tolist()
    for j, r in enumerate(results):
        r["grid_mass"] = float(prob.reshape(len(results), -1)[j].sum())
    for_design = []
    # Compare best route representatives and a simultaneous disturbance. The
    # phase epoch is a nuisance shared across sites, even for a new observation.
    for r in results:
        for_design.append(r["train_fit_s"] + list(r["target_s"].values()))
    for_design.append([float(np.average(times, weights=w))] * len(points))
    design = discriminate(
        for_design,
        np.ones((len(points), 1)),
        np.diag([*sigma**2, *([target_sigma_s**2] * len(targets))]),
        range(n),
        [Bundle(k, (n + i,)) for i, k in enumerate(targets)],
    )
    return {
        "routes": results,
        "simultaneous_s": float(np.average(times, weights=w)),
        "conditional_90_s": out,
        "design": design,
    }


def crest(values, lo, hi, radius=2):
    """Maximum centred running median, complete windows only. Earliest tie wins."""
    x = np.asarray(values, dtype=float)
    if (
        x.ndim != 1
        or not 0 <= lo < hi <= len(x)
        or type(radius) is not int
        or radius < 0
        or hi - lo < 2 * radius + 1
    ):
        raise ValueError("invalid crest window")
    windows = np.lib.stride_tricks.sliding_window_view(x[lo:hi], 2 * radius + 1)
    ok = np.isfinite(windows).all(axis=1)
    if ok.mean() < 0.6:
        return None
    sm = np.full(len(windows), -np.inf)
    sm[ok] = np.median(windows[ok], axis=1)
    i = int(np.argmax(sm))
    return {"minute": lo + radius + i, "hz": float(sm[i]), "window_support": float(ok.mean())}
