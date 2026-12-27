"""Network wave search in the observable subspace only."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations, islice, product

import numpy as np

from .geometry import BEACONS, C, Site, bounces, slowness
from .inputs import stamp
from .inverse import Bundle, Contrast, discriminate, fit, matrix


def nuisance(path):
    """Path-rate units. The two endpoints have arbitrary, epoch-specific errors."""
    clock = path["station"] + "/" + path["clock"]
    terms = {"rx/" + clock: 1.0}
    if path["error"] == "affine":
        terms["if/" + clock] = 10_000_000 / path["carrier_hz"]
    if path["beacon"] != "REF":
        terms[f"tx/{path['beacon']}/{path['carrier_hz']}"] = -1.0
    return terms


def _links(paths):
    return matrix([nuisance(p) for p in paths])


@dataclass
class Data:
    keys: list
    times: np.ndarray
    Q: np.ndarray
    y: np.ndarray
    joint: tuple
    coverage: dict
    availability: dict


def prepare(plan, rows):
    grouped = defaultdict(dict)
    keys = sorted(plan.paths)
    counts = Counter()
    support = Counter()
    for row in rows:
        t = plan.validate(row)
        k = row["path"]
        if k in grouped[t]:
            raise ValueError("duplicate row, use collect before solving")
        grouped[t][k] = row
        counts[row["status"]] += 1
        if row["status"] == "ok":
            support[k] += 1
    if not grouped:
        raise ValueError("no scheduled packets")
    joint = ()
    times, ops, data = [], [], []
    for t, group in sorted(grouped.items()):
        names = [k for k in keys if k in group and group[k]["status"] == "ok"]
        if not names:
            continue
        paths = [plan.paths[k] for k in names]
        conv = np.array([C / p["carrier_hz"] for p in paths])
        sigma = conv * np.array(
            [max(group[k]["sigma_hz"], plan.paths[k]["floor_hz"]) for k in names]
        )
        y = -conv * np.array([group[k]["hz"] for k in names])
        params, n = _links(paths)
        op = Contrast(n, np.diag(sigma**2))
        if (
            not joint
            or len(op.Q) > len(joint[1].Q)
            or (len(op.Q) == len(joint[1].Q) and len(names) > len(joint[2]))
        ):
            joint = (t, op, names, params, y)
        if len(op.Q):
            block = np.zeros((len(op.Q), len(keys)))
            block[:, [keys.index(k) for k in names]] = op.Q
            times.extend([t + plan.seconds / 2 - plan.start] * len(block))
            ops.append(block)
            data.append(op.Q @ y)
    periods = len(grouped)
    coverage = {
        "status": dict(counts),
        "packet_epochs": periods,
        "expected_epochs": plan.epochs,
        "missing": plan.epochs * len(keys) - sum(counts.values()),
        "contrasts": len(times),
        "usable_epochs": len(set(times)),
    }
    avail = {k: support[k] / periods for k in keys}
    return Data(
        keys,
        np.array(times),
        np.vstack(ops) if ops else np.empty((0, len(keys))),
        np.concatenate(data) if data else np.empty(0),
        joint,
        coverage,
        avail,
    )


def footprint(path, origin, hops, height):
    if path["beacon"] == "REF":
        return []
    points = bounces(BEACONS[path["beacon"]], Site.grid(path["grid"]), hops, height)
    return [(origin.xy(q), w * path["gain"]) for q, w in points]


def response(paths, origin, world):
    """Complex phasor per link for unit common shell-speed amplitude."""
    p = world["period_min"] * 60
    slow = slowness(world["azimuth_deg"], world["speed_m_s"]) if world["speed_m_s"] else np.zeros(2)
    return np.array(
        [
            sum(
                w * np.exp(-2j * np.pi * (xy @ slow + path["delay_s"]) / p)
                for xy, w in footprint(path, origin, world["hops"], world["height_km"])
            )
            for path in paths
        ],
        complex,
    )


def predict(paths, origin, world, seconds):
    z = response(paths, origin, world)
    phase = np.exp(2j * np.pi * np.asarray(seconds)[..., None] / (60 * world["period_min"]))
    a, b = world["representative"]
    return (phase * z * (a - 1j * b)).real


def _features(z):
    return np.stack([z.real, z.imag], axis=-1)


def _search(plan, d):
    """Evaluate entire grid in blocks. Fitting never uses target or future rows."""
    g = plan.search
    paths = [plan.paths[k] for k in d.keys]
    store = []
    split = plan.epochs * plan.seconds * 2 / 3
    train = d.times < split
    full_norm = np.linalg.norm(d.Q)
    train_norm = np.linalg.norm(d.Q[train])
    base = float(d.y @ d.y)
    holdout = float(d.y[~train] @ d.y[~train])
    for h, m in product(g["height_km"], g["hops"]):
        try:
            rays = [footprint(p, plan.origin, m, h) for p in paths]
        except ValueError:
            continue
        velocities = [(None, None), *product(g["speed_m_s"], g["azimuth_deg"])]
        s = np.array([slowness(az, v) if v else np.zeros(2) for v, az in velocities])
        delays = [
            [(xy @ s.T + p["delay_s"], w) for xy, w in r] for r, p in zip(rays, paths, strict=True)
        ]
        for period in g["period_min"]:
            omega = 2 * np.pi / (60 * period)
            phase = np.exp(1j * omega * d.times)
            z = np.array(
                [
                    sum((w * np.exp(-1j * omega * t) for t, w in r), np.zeros(len(s), complex))
                    for r in delays
                ]
            )
            # Chunk velocity columns so peak scratch memory is proportional to data size.
            for j in range(0, len(s), 32):
                coeff = z[:, j : j + 32]
                design = _features((d.Q @ coeff) * phase[:, None])
                for k, x in enumerate(np.moveaxis(design, 1, 0)):
                    v, az = velocities[j + k]
                    # Use a pre-projection scale floor to avoid fitting round-off.
                    scale = full_norm * np.linalg.norm(coeff[:, k])
                    full = fit(d.y, x, scale)
                    early = fit(d.y[train], x[train], train_norm * np.linalg.norm(coeff[:, k]))
                    err = d.y[~train] - x[~train] @ early["representative"]
                    store.append(
                        {
                            "period_min": period,
                            "speed_m_s": v,
                            "azimuth_deg": az,
                            "height_km": h,
                            "hops": m,
                            "order": len(store),
                            "train_cost": early["misfit"],
                            "train_rank": early["rank"],
                            "late_cost": float(err @ err),
                            "train_coeff": early["representative"],
                            **full,
                        }
                    )
    if not store:
        raise ValueError("no geometry above horizon, add hops or revise the height grid")
    return sorted(store, key=lambda r: r["misfit"]), base, holdout, split


def _witness(plan, d, world):
    if not d.joint:
        return None
    t, op, names, params, y = d.joint
    paths = [plan.paths[k] for k in names]
    v = predict(paths, plan.origin, world, t - plan.start + plan.seconds / 2)
    # Real data y can be explained as sky v plus estimated biases, or as no sky plus different biases.
    w = op.witness(v, np.zeros(len(names)))
    return {
        "utc": stamp(t),
        "paths": names,
        "sky_m_s": v.tolist(),
        "raw_m_s": y.tolist(),
        "basis": params,
        **w,
    }


def next_observation(plan, d, worlds):
    """For the next epoch, compare a spare link or synchronized bundle with the present array."""
    if not d.joint:
        return []
    t, _, names, _, _ = d.joint
    paths = [plan.paths[k] for k in names]
    total = len(paths)
    bundles = []
    new = []

    def add(k, p):
        new.append(p)
        i = total + len(new) - 1
        bundles.append(Bundle(k, (i,)))
        return i

    for k in d.keys:
        if k not in names:
            add("recover " + k, plan.paths[k])
    receivers = {}
    for p in paths:
        receivers.setdefault((p["station"], p["clock"]), []).append(p)
    pilots = []
    second = []
    for (station, clock), group in receivers.items():
        sky = [p for p in group if p["beacon"] != "REF"]
        if not sky:
            continue
        common = {**sky[0], "port": "I", "delay_s": 0}
        if not any(p["beacon"] == "REF" for p in group):
            pilots.append(
                add(f"reference {station}/{clock}", {**common, "beacon": "REF", "gain": 0})
            )
        if not any(p["beacon"] == "CHU" for p in group):
            q = {**common, "beacon": "CHU", "carrier_hz": 7_850_000, "gain": 1}
            try:
                for world in worlds:
                    footprint(q, plan.origin, world["hops"], world["height_km"])
            except ValueError:
                continue
            second.append(add(f"CHU 7.85 MHz {station}/{clock}", q))
    for ix in (pilots, second):
        for i, j in islice(combinations(ix, 2), 60):
            bundles.append(
                Bundle(bundles[i - total].name + " + " + bundles[j - total].name, (i, j), cost=2.0)
            )
    if not bundles:
        return []
    paths += new
    _, n = _links(paths)
    sigma = [C * p["floor_hz"] / p["carrier_hz"] for p in paths]
    scores = []
    # Refit nuisance independently at each projected future epoch.
    for i in range(1, 7):
        sec = (
            d.times.max() if len(d.times) else t - plan.start + plan.seconds / 2
        ) + i * plan.seconds
        v = [predict(paths, plan.origin, w, sec) for w in worlds]
        scores.append(discriminate(v, n, np.diag(np.square(sigma)), range(total), bundles))
    items = {}
    for ranking in scores:
        for r in ranking:
            items.setdefault(r["action"], []).append(r["gain_nats"])
    costs = {b.name: b.cost for b in bundles}
    out = []
    for name, matrix_of_gain in items.items():
        gain = np.sum(matrix_of_gain, axis=0)
        out.append(
            {
                "action": name,
                "nats_per_link": float(min(gain) / costs[name]),
                "mean_nats_per_link": float(np.mean(gain) / costs[name]),
            }
        )
    return sorted(out, key=lambda r: (-r["nats_per_link"], -r["mean_nats_per_link"], r["action"]))[
        :6
    ]


def solve(plan, rows, *, decision_band=None):
    d = prepare(plan, rows)
    out = {
        "campaign": plan.obj["id"],
        "digest": plan.digest,
        "coverage": d.coverage,
        "path_fraction": d.availability,
    }
    if not len(d.y):
        out["status"] = "no independent contrasts"
        if d.joint:
            g = plan.search
            w = {
                "period_min": g["period_min"][0],
                "speed_m_s": g["speed_m_s"][0],
                "azimuth_deg": g["azimuth_deg"][0],
                "height_km": max(g["height_km"]),
                "hops": max(g["hops"]),
                "representative": [1.0, 0.0],
            }
            out.update(
                {
                    "hypothetical": w,
                    "witness": _witness(plan, d, w),
                    "design": next_observation(plan, d, [w, {**w, "representative": [0.0, 0.0]}]),
                }
            )
        return out
    grid, energy, late, split = _search(plan, d)
    moving = [r for r in grid if r["speed_m_s"] is not None]
    common = [r for r in grid if r["speed_m_s"] is None]
    best = moving[0]
    if decision_band is not None:
        # A display rival is selected for a visibly different geometry. Issuing a
        # forecast requires the complete set, including close angles and other periods.
        out["near_fits"] = [w for w in grid if w["misfit"] - best["misfit"] <= decision_band]
    still = common[0]
    early = min(moving, key=lambda r: (r["train_cost"], r["order"]))
    early_null = min(common, key=lambda r: (r["train_cost"], r["order"]))
    alt = next(
        (
            r
            for r in moving
            if r["hops"] != best["hops"]
            or abs((r["azimuth_deg"] - best["azimuth_deg"] + 180) % 360 - 180) >= 45
            or abs(math.log(r["speed_m_s"] / best["speed_m_s"])) > 0.45
        ),
        None,
    )
    ok = (
        len(np.unique(d.times[d.times < split])) >= 8
        and len(np.unique(d.times[d.times >= split])) >= 4
        and early["train_rank"] == 2
        and best["rank"] == 2
        and energy > 0
        and late > 0
        and d.coverage["usable_epochs"] >= 12
        and d.times.max() - d.times.min() >= 120 * best["period_min"]
    )
    status = "insufficient support"
    if ok:
        status = "ambiguous"
        if early["late_cost"] < 0.8 * min(early_null["late_cost"], late) and best[
            "misfit"
        ] < 0.8 * min(still["misfit"], energy):
            status = "travelling candidate"
    worlds = [best, still]
    if alt:
        worlds.append(alt)

    def fitted_prefix(r):
        return {
            k: r[k]
            for k in (
                "period_min",
                "speed_m_s",
                "azimuth_deg",
                "hops",
                "height_km",
                "train_coeff",
                "train_rank",
                "train_cost",
                "late_cost",
            )
        }

    out.update(
        {
            "status": status,
            "moving": best,
            "common": still,
            "rival": alt,
            "energy": energy,
            "grid_count": len(grid),
            "early_only": {
                "moving": fitted_prefix(early),
                "common": fitted_prefix(early_null),
                "late_zero_cost": late,
                "split_s": split,
            },
            "witness": _witness(plan, d, best),
            "design": next_observation(plan, d, worlds),
            "conditional_modes": [
                {
                    "speed": r["speed_m_s"],
                    "azimuth": r["azimuth_deg"],
                    "period": r["period_min"],
                    "hops": r["hops"],
                    "height": r["height_km"],
                    "cost": r["misfit"],
                }
                for r in moving[:12]
            ],
        }
    )
    return out
