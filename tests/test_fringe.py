import numpy as np
import pytest

from closure.fringe import estimate, resolved
from experiments.power import constant_hits, predict_first, reveal, summary


def wave(f, q=0.5):
    t = np.arange(600) / 10
    return 0.4 * (np.exp(-2j * np.pi * t * 0.2) + q * np.exp(2j * np.pi * t * (f - 0.2)))


def test_spacing_survives_arbitrary_phase_and_future_changes():
    x = wave(0.427)
    p = predict_first(x)
    assert p["status"] == "strong"
    assert p["difference_hz"] == pytest.approx(0.427, abs=0.001)
    assert p["two_tone_power_ratio"] == pytest.approx(0.25, abs=0.005)
    truth = resolved(x[:200], 10)
    assert truth["difference_hz"] == pytest.approx(0.427, abs=0.001)
    assert truth["power_ratio"] == pytest.approx(0.25, abs=0.005)
    rng = np.random.default_rng(105)
    z = x * np.exp(1j * rng.uniform(-np.pi, np.pi, len(x)))
    z[200:] = np.nan
    assert p == predict_first(z)
    assert p == predict_first(abs(x))
    assert resolved(z[:200], 10) is None
    assert predict_first(0.03 * x) == p
    # A nonzero background leaves the spacing but changes the implied power ratio.
    r = estimate(abs(x[:200]) ** 2 + 0.02, 10)
    assert r["difference_hz"] == pytest.approx(0.427, abs=0.001)
    assert r["two_tone_power_ratio"] < p["two_tone_power_ratio"]


def test_degenerate_fringe_cases():
    assert resolved(wave(0.3, 0)[:200], 10) is None
    assert predict_first(wave(0.3, 0))["status"] == "constant"
    assert predict_first(wave(0.3) * 3)["status"] == "clipped"
    assert estimate(np.full(200, np.nan), 10)["status"] == "missing"
    with pytest.raises(ValueError):
        estimate(wave(0.27), 10)
    with pytest.raises(ValueError):
        estimate(-np.ones(200), 10)
    with pytest.raises(ValueError):
        estimate(np.ones(20), 10)


def test_hindsight_baseline_and_coverage(tmp_path):
    assert constant_hits([0.2, 0.25, 0.275, 0.277, 0.9]) == 3
    r = predict_first(wave(0.3))
    assert summary([r], [None])["censored_issued"] == 1
    assert summary([r] * 110, [[0.3, 0.25]] * 110)["favorable"] is None
    a = summary([r] * 180, [[0.3, 0.25]] * 180)
    assert a["hits"] == a["best_constant_hits"] == 180
    assert not a["favorable"]
    with pytest.raises(ValueError, match="digest"):
        p = tmp_path / "wrong.json"
        p.write_text("invalid")
        reveal(p, "x")
