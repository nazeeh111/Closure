"""Enumerate phase-equivalent fronts and design one receiver to distinguish them."""

from __future__ import annotations

import math
from itertools import combinations, product

import numpy as np

from .geometry import BEACONS, Site


def _wrapped(time, period):
    return (time + period / 2) % period - period / 2


def branch(tx, sites, delays, period, fraction, speed_range):
    """Solve each phase winding exactly for a three-footprint array."""
    if len(sites) != 3 or len(delays) != 3 or not np.isfinite(delays).all():
        raise ValueError("use three finite phase delays")
    low, high = speed_range
    if not 0 < low < high < math.inf or not 0 < period < math.inf or not 0 < fraction < 1:
        raise ValueError("invalid wave bounds")
    feet = [tx.at(site, fraction) for site in sites]
    origin = Site.from_unit(sum(p.unit for p in feet))
    xy = np.array([origin.xy(p) for p in feet])
    A = xy[1:] - xy[0]
    if np.linalg.cond(A) > 100:
        raise ValueError("near-collinear array")
    delta = np.array(delays[1:]) - delays[0]
    # |A_j s| <= |A_j| / minimum velocity. Bound each winding without truncating.
    L = np.linalg.norm(A, axis=1) * 1000 / low
    bounds = [
        range(math.ceil((-l - d) / period), math.floor((l - d) / period) + 1)
        for l, d in zip(L, delta, strict=True)
    ]
    if math.prod(map(len, bounds)) > 5000:
        raise ValueError("narrow the speed range or increase the period")
    worlds = []
    for k in product(*bounds):
        s = np.linalg.solve(A, delta + period * np.array(k))
        invspeed = np.linalg.norm(s)
        if 1000 / high <= invspeed <= 1000 / low:
            t0 = float(delays[0] - xy[0] @ s)
            worlds.append(
                {
                    "fraction": fraction,
                    "winding": list(k),
                    "speed_m_s": float(1000 / invspeed),
                    "azimuth_deg": math.degrees(math.atan2(*s)) % 360,
                    "slowness_s_km": s.tolist(),
                    "epoch_s": t0,
                    "error_s": float(np.max(abs(_wrapped(t0 + xy @ s - delays, period)))),
                }
            )
    return worlds, origin, A, xy[0]


def design(obj):
    """Worst pair separation of distinct windings, even under different route assumptions.

    A wrapped nearest-image distance divided by propagated timing error is a
    discrimination margin, not a posterior probability.
    """
    tx = BEACONS[obj["beacon"]]
    samples = obj["observations"]
    if len(samples) != 3:
        raise ValueError("this phase design requires three independent sites")
    period = float(obj["period_s"])
    d = np.array([r["delay_s"] for r in samples], float)
    noise = np.array([r["sigma_s"] for r in samples], float)
    if np.any(noise <= 0) or not np.isfinite(noise).all():
        raise ValueError("invalid timing scatter")
    sites = [Site.grid(r["grid"]) for r in samples]
    candidates = obj["candidates"]
    if not candidates:
        raise ValueError("supply at least one candidate")
    alternatives = []
    predictions = {k: [] for k in candidates}
    fractions = obj.get("fractions", [0.5])
    if not fractions or len(set(fractions)) != len(fractions):
        raise ValueError("specify distinct bounce fractions")
    for f in fractions:
        worlds, origin, A, x0 = branch(tx, sites, d, period, f, obj["speed_m_s"])
        alternatives.extend(worlds)
        if len(alternatives) > 250:
            raise ValueError("more than 250 aliases, narrow the physical bounds")
        for key, c in candidates.items():
            x = origin.xy(tx.at(Site.grid(c["grid"]), f))
            u, v = np.linalg.solve(A.T, x - x0)
            b = np.array([1 - u - v, u, v])
            if not 0 < c["sigma_s"] < math.inf:
                raise ValueError("invalid timing scatter")
            sig = math.hypot(c["sigma_s"], np.linalg.norm(b * noise))
            for world in worlds:
                delay = world["epoch_s"] + x @ world["slowness_s_km"]
                predictions[key].append(
                    {
                        "delay_s": float(_wrapped(delay, period)),
                        "sigma_s": sig,
                        "weights": b.tolist(),
                    }
                )
    ranking = []
    for key, values in predictions.items():
        c = candidates[key]
        availability = c.get("availability", 1.0)
        cost = c.get("cost", 1.0)
        if not 0 <= availability <= 1 or not 0 < cost < math.inf:
            raise ValueError("invalid cost or availability")
        margins = []
        geom = []
        for i, j in combinations(range(len(values)), 2):
            x, y = values[i], values[j]
            separation = abs(_wrapped(x["delay_s"] - y["delay_s"], period))
            margin = separation / max(x["sigma_s"], y["sigma_s"])
            table = geom if alternatives[i]["winding"] == alternatives[j]["winding"] else margins
            table.append((margin, i, j))
        worst, i, j = min(margins, default=(0.0, None, None))
        ranking.append(
            {
                "candidate": key,
                "grid": c["grid"],
                "worst_alias_sigma": worst,
                "binding_pair": [i, j],
                "score": worst**2 * availability / cost,
                "worst_route_sigma": min(geom)[0] if geom else None,
                "by_world": values,
            }
        )
    ranking.sort(key=lambda a: (-a["score"], a["candidate"]))
    return {
        "worlds": alternatives,
        "ranking": ranking,
        "recommendation": ranking[0]["candidate"]
        if ranking and ranking[0]["score"] > 1e-12
        else None,
    }


def joint_design(obj, *, max_sites=3, all_sets=False):
    """Exhaustive small-array design. Retain shared phase-pick covariance and periodicity.

    For each rival pair, find the closest wrapped Mahalanobis distance under
    either rival's propagated covariance. With all_sets, return every tested
    combination in increasing size. A coordinate bound follows from
    Cauchy-Schwarz in the covariance metric.
    """
    result = design(obj)
    if max_sites not in (1, 2, 3) or len(result["ranking"]) > 24:
        raise ValueError("enumeration supports up to 3 of at most 24 locations")
    period = obj["period_s"]
    nodes = obj["candidates"]
    sigma = np.array([r["sigma_s"] for r in obj["observations"]])
    worlds = result["worlds"]
    ix = [
        (i, j)
        for i, j in combinations(range(len(worlds)), 2)
        if worlds[i]["winding"] != worlds[j]["winding"]
    ]
    if not ix:
        return []
    left, right = np.array(ix).T
    out = []
    for count in range(1, max_sites + 1):
        trials = []
        for action in combinations(result["ranking"], count):
            name = [r["candidate"] for r in action]
            available = math.prod(nodes[k].get("availability", 1.0) for k in name)
            cost = sum(nodes[k].get("cost", 1.0) for k in name)
            values = np.array([[z["delay_s"] for z in r["by_world"]] for r in action]).T
            weights = np.array([[z["weights"] for z in r["by_world"]] for r in action]).transpose(
                1, 0, 2
            )
            cov = (weights * sigma) @ (weights * sigma).transpose(0, 2, 1) + np.diag(
                [nodes[k]["sigma_s"] ** 2 for k in name]
            )
            precision = np.linalg.inv(cov)
            diff = _wrapped(values[left] - values[right], period)
            # Pairwise minima commute. A single finite search bound for the
            # global minimum avoids enumerating an excessive box for easy pairs.
            which = np.concatenate((left, right))
            v = np.concatenate((diff, diff))

            def distance2(z, mat):
                return np.einsum("ni,nij,nj->n", z, mat, z)

            M = precision[which]
            best = distance2(v, M)
            bound = np.sqrt(np.max(np.diagonal(cov, axis1=1, axis2=2), axis=0) * best.min())
            cycles = np.floor(bound / period + 0.5).astype(int)
            if math.prod(2 * c + 1 for c in cycles) > 100000:
                raise ValueError("uncertainty too large for reliable wrapped distance")
            for k in product(*(range(-c, c + 1) for c in cycles)):
                if any(k):
                    best = np.minimum(best, distance2(v + np.array(k) * period, M))
            i = int(np.argmin(best))
            trials.append(
                {
                    "sites": name,
                    "worst_alias_sigma": math.sqrt(best[i]),
                    "binding_pair": list(ix[i % len(ix)]),
                    "score": float(best[i] * available / cost),
                }
            )
        if all_sets:
            out.extend(trials)
        elif trials:
            out.append(max(trials, key=lambda a: a["score"]))
    return out
