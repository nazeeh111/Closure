import numpy as np
import pytest

from closure.timing_bounds import profile, simultaneous


def check(x, t, u, limits=(0.25, 0.75), speeds=(100, 1000)):
    f = np.array(u["fractions"])
    s = np.array(u["slowness_s_km"])
    assert ((limits[0] <= f) & (f <= limits[1])).all()
    assert 1000 / speeds[1] - 2e-9 <= np.linalg.norm(s) <= 1000 / speeds[0] + 2e-9
    pred = u["offset_s"] + np.array(x) @ s * f
    np.testing.assert_allclose(pred, u["predicted_s"], atol=1e-7)
    assert max(abs(pred - np.array(t))) == pytest.approx(u["error_s"], abs=1e-7)


def test_fixed_minimum_width_square_and_collinear():
    x = np.array([[0, 0], [0, 200], [200, 0], [200, 200]])
    s = simultaneous(x)
    assert s["error_s"] == pytest.approx(50)
    check(x, [0] * 4, s, (0.5, 0.5))
    assert simultaneous(x[:2])["error_s"] == pytest.approx(0)
    assert simultaneous([[14, 90], [14, 90]])["error_s"] < 1e-7
    assert profile(x[:2], [1, 10])["error_s"] < 1e-5
    assert profile(x[:2], [0, 1100])["error_s"] == pytest.approx(50, abs=1e-5)
    assert profile(x, [7] * 4)["offset_s"] == pytest.approx(s["offset_s"] + 7)


def test_known_tilt_and_relaxation():
    x = np.array([[11, 2], [134, 33], [88, 17], [-90, 40], [87, 19], [1, -20]])
    t = (x @ np.array([1.2, -2.1])) * np.array([0.25, 0.29, 0.75, 0.44, 0.51, 0.65]) + 700
    result = profile(x, t, (0.25, 0.75))
    check(x, t, result)
    assert result["error_s"] < 2e-5
    assert profile(x, t)["error_s"] > 10
    assert profile([[2, 0], [2, 0]], [0, 10])["error_s"] == pytest.approx(5, abs=1e-5)
    with pytest.raises(ValueError):
        profile(x, t[::-2])
    with pytest.raises(ValueError):
        simultaneous(x, (0.8, 0.4))


def test_polytope_against_independent_fixed_speed_bearings():
    rng = np.random.default_rng(123)
    n = 14400
    theta = np.arange(n) * 2 * np.pi / n
    rays = np.stack((np.sin(theta), np.cos(theta)))
    for i in range(12):
        x = rng.normal(size=(6, 2)) * 200
        t = rng.uniform(0, 600, size=len(x))
        a, b = (0.5, 0.5) if i % 2 else (0.25, 0.75)
        q = x @ rays
        radius = np.linalg.norm(x, axis=1).max() * b * np.pi / n
        for obs in [t, np.zeros_like(t)]:
            smallest, largest = np.minimum(a * q, b * q), np.maximum(a * q, b * q)
            loss = (
                (obs[:, None] - largest).max(axis=0) - (obs[:, None] - smallest).min(axis=0)
            ) / 2
            scan = max(0, loss.min())
            result = profile(x, obs, (a, b), slowest=1000, fastest=1000)
            check(x, obs, result, (a, b), (1000, 1000))
            # A nearest explicit bearing is at most pi/n away.
            assert -1e-4 <= scan - result["error_s"] <= radius + 1e-4
