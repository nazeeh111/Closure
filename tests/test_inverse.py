import numpy as np
import pytest

from closure.demo import TRUTH, example, simulate
from closure.geometry import Site, bounces
from closure.inverse import Bundle, Contrast, discriminate, fit, matrix
from closure.network import Plan
from closure.waves import nuisance, prepare, solve


def test_distance_geometry():
    a, b = Site(25, 179), Site(25, -179)
    m = a.at(b)
    assert abs(m.lon) > 179.9
    assert a.distance(m) == pytest.approx(a.distance(b) / 2)
    assert Site.grid("FN21ei").lat == pytest.approx(41.354166666666664)
    with pytest.raises(ValueError):
        Site.grid("ZZ91")
    with pytest.raises(ValueError):
        Site(0, 0).at(Site(0, 180))
    _, g = bounces(a, b, 1, 250)[0]
    u = a.direction(b)[0] / 2
    from closure.geometry import R

    def length(h):
        return 2 * np.sqrt(R * R + (R + h) ** 2 - 2 * R * (R + h) * np.cos(u))

    assert g == pytest.approx((length(250.1) - length(249.9)) / 0.2, rel=2.0e-6)


def test_incomplete_network_and_projected_likelihood():
    p = example()
    paths = list(p.paths.values())[:4]
    _, n = matrix([nuisance(q) for q in paths])
    cov = np.diag([1.0, 0.25, 4.0, 1.0]) + np.full((4, 4), 0.2)
    c = Contrast(n, cov)
    assert c.Q.shape == (1, 4)
    assert np.allclose(c.Q @ n, 0)
    assert np.allclose(c.Q @ cov @ c.Q.T, np.eye(1))
    y = np.array([0.8, 2, 3, 4.0])
    w = np.linalg.inv(np.linalg.cholesky(cov))
    beta = np.linalg.lstsq(w @ n, w @ y, rcond=None)[0]
    assert np.linalg.norm(c.Q @ y) == pytest.approx(np.linalg.norm(w @ (y - n @ beta)))
    assert Contrast(n[:3], cov[:3, :3]).Q.shape == (0, 3)
    op = Contrast(n[:3], cov[:3, :3])
    witness = op.witness(y[:3], np.zeros(3))
    assert witness["indistinguishable"]
    assert np.allclose(n[:3] @ witness["nuisance_shift"], y[:3])
    assert not c.witness(y, np.zeros(4))["indistinguishable"]
    with pytest.raises(ValueError):
        Contrast(n, np.ones((4, 4)))


def test_rival_and_null_scales():
    v = np.array([1, 2, 3, 4.0])
    proj = Contrast(v[:, None], np.eye(4))
    r = proj.fit(v, np.column_stack([v, 2 * v]))
    assert r["rank"] == 0 and len(r["null"]) == 2
    assert np.allclose(r["representative"], 0)
    h = fit([3.0], [[1.0, 1.0]])
    assert len(h["null"]) == 1
    assert np.allclose(np.dot(h["null"], [1.0, 1.0]), 0)
    f = fit([], np.empty((0, 2)))
    assert f["dof"] == 0 and len(f["null"]) == 2


def test_design_requires_simultaneous_links():
    arr = list(example().paths.values())[:4]
    _, n = matrix([nuisance(q) for q in arr])
    decisions = discriminate(
        [[1.0, 0.0, -1.0, 0.0], [0.0, 0.0, 0.0, 0.0]],
        n,
        np.eye(4),
        [0, 2],
        [Bundle("first", (1,)), Bundle("second", (3,)), Bundle("both", (1, 3), 2, 0.5)],
    )
    assert decisions[0]["action"] == "both" and decisions[0]["score"] == pytest.approx(0.125)
    assert decisions[1]["score"] == decisions[2]["score"] == 0
    with pytest.raises(ValueError):
        discriminate([[1, 2, 3, 4.0], [0, 0, 0, 0]], n, np.eye(4), [0], [Bundle("repeat", (0,))])


def small():
    p = example().obj
    p["search"] = {
        "period_min": [36, 48],
        "speed_m_s": [300, 450],
        "azimuth_deg": [90, 165, 270],
        "height_km": [260],
        "hops": [1, 2],
    }
    return Plan(p)


def test_physical_recovery_and_rank_loss():
    p = small()
    frames = list(simulate(p))
    result = solve(p, frames)
    assert result["status"] == "travelling candidate"
    w = result["moving"]
    for k, v in TRUTH.items():
        if k != "representative":
            assert w[k] == v
    assert np.allclose(w["representative"], TRUTH["representative"], atol=0.3)
    assert result["coverage"]["missing"] > 0 and result["coverage"]["status"]["split"] > 0
    reduced = solve(p, [r for r in frames if r["path"].endswith("WWV")])
    assert reduced["status"] == "no independent contrasts"
    assert reduced["witness"]["indistinguishable"]
    assert reduced["design"][0]["nats_per_link"] > 0
    assert " + " in reduced["design"][0]["action"]


def test_fractional_vs_affine_and_decoupled_radios():
    p = small()
    frames = list(simulate(p))
    for field, value in [("error", "affine"), ("clock", "second")]:
        e = small().obj
        for k, v in e["paths"].items():
            if field == "error" or k.endswith("CHU"):
                v[field] = value
        alt = Plan(e)
        rows = [dict(row, plan=alt.digest) for row in frames]
        assert prepare(alt, rows).coverage["contrasts"] == 0


def test_arbitrary_drift_closes_on_same_rows():
    p = small()
    a = list(simulate(p))
    b = list(simulate(p, random_walk=0))
    assert np.allclose(prepare(p, a).y, prepare(p, b).y, atol=1e-9)
    schedule = prepare(p, a)
    assert schedule.coverage["usable_epochs"] < p.epochs
    with pytest.raises(ValueError):
        prepare(p, a + a[:1])


def test_prefix_unchanged_by_late_values():
    p = small()
    a = list(simulate(p))
    b = [
        dict(r, hz=-r["hz"]) if r["utc"] >= "2026-01-01T01:36:00Z" and r["hz"] is not None else r
        for r in a
    ]
    r, s = [solve(p, z)["early_only"]["moving"] for z in (a, b)]
    assert r.pop("late_cost") < s.pop("late_cost")
    assert r == s


def test_common_breathing_is_not_a_travelling_detection():
    p = small()
    world = {**TRUTH, "speed_m_s": None, "azimuth_deg": None}
    result = solve(p, simulate(p, world=world))
    assert result["status"] != "travelling candidate"
    assert result["common"]["misfit"] < result["moving"]["misfit"]


def test_unmeasurable_and_independent_clock():
    p = small()
    frames = list(simulate(p))
    gap = [dict(r, hz=None, status="gap", sigma_hz=None) for r in frames]
    assert solve(p, gap)["status"] == "no independent contrasts"
    assert not solve(p, gap).get("witness")
