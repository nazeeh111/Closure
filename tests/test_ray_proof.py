"""Non-grid tests on public measurements and independent artificial channels."""

import cmath
import json
import math
from fractions import Fraction as F

import numpy as np
import pytest

from closure import phasor_error, ray_proof
from closure import ray_model as model
from experiments import ray_check, ray_study


def example():
    p = json.loads(ray_study.CANDIDATES.read_bytes())
    tones = phasor_error.pairs(ray_study.record("target")["steps"][0])
    return p, tones


def test_two_copies_with_arbitrary_static_filters_and_clock():
    a, b, c, d = 0.8 + 0.2j, -0.33j, 0.5 - 0.3j, 0.9 + 0.4j
    slope = -1.723
    h = 0.383
    point = model.encode(
        2 * h, slope, [a + b, 1j * (a - b) * math.sin(h), c + d, 1j * (c - d) * math.sin(h)]
    )
    tones = []
    for k in range(-5, 6):
        g = cmath.rect(0.05 + (k + 6) ** 2, 0.3 * k * k - 0.3 * k)
        z = cmath.exp(1j * k * h)
        x = g * (a * z + b / z)
        y = g * (c * z + d / z) * cmath.exp(1j * k * slope)
        assert model.ratio(point, k) == pytest.approx(y / x, abs=1e-9)
        tones.append(
            (
                k,
                round(abs(x) * 1e9),
                round(abs(y) * 1e9),
                3,
                4,
                round(math.degrees(cmath.phase(y / x)) * 1e6),
            )
        )
    assert model.fits(point, tones, F(1, 100000))
    # No valid dual can exclude the constructive fit, even on a partial comb.
    some = [row for row in tones if row[0] not in (-3, 0, 1, 3)]
    q = model.quadratic(some, F(1, 10000), model.uniform(len(some)))
    assert ray_proof.cover([q], max_depth=10) is None


def test_first_level_and_missing_tone():
    p, tones = example()
    pt = p["examples"]["closest"]
    assert model.fits(pt, tones, F("0.0649692"))
    assert not model.fits(pt, tones, F("0.064969"))
    assert not model.fits(pt, tones, F("0.0649692"), guards=True)
    assert model.fits(p["examples"]["guard"], tones, F("0.7546"), guards=True)
    assert model.between(pt, 0, F("2.9035"), F("2.9036"))
    assert model.fits(pt, tones[1:], F("0.0649692"))
    assert model.between(p["examples"]["edges"], -5, F(37, 43), F(43, 37))
    assert model.between(p["examples"]["edges"], 5, F(37, 43), F(43, 37))
    assert not model.between(p["examples"]["edges"], 0, F(37, 43), F(43, 37))


def test_prediction_uses_only_six_published_pairs(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("input WAV access")

    monkeypatch.setattr(ray_study.clock_holdout, "acquire", blocked)
    plan = json.loads(ray_study.ISSUE.read_bytes())
    assert ray_study.forecasts() == plan["predictions"]
    assert plan["predictions"][1]["predicted_mdb"] == 9259
    assert len(plan["predictions"]) == 18
    assert ray_study.INTERVAL == (F(38221, 21500), F(8299, 1480))


def test_predicted_and_measured_phase_use_own_sample_origin():
    fs = 20249

    class Rx:
        rate = fs
        form = 3

        def read(self, start, end):
            return 0.18 * np.exp(2j * np.pi * 5000 * np.arange(start, end) / fs)

    a = ray_study.projection(Rx(), [0, 4050], 5, 0)
    b = ray_study.projection(Rx(), [10124, 14174], 5, 0)
    assert a["amplitude"] == b["amplitude"] == 180000000
    assert a["phase_mdeg"] == 0
    assert b["phase_mdeg"] == round(-180000 * 5000 / fs)
    q = {"predicted_mdeg": b["phase_mdeg"], "predicted_mdb": 0, "median_mdb": 2}
    p = ray_study.score(q, a, b)
    assert (
        p["usable"]
        and p["phase_error_mdeg"] == 0
        and p["error_mdb"] == {"two": 0, "same": 0, "median": 2}
    )
    weak = ray_study.score(q, a, dict(b, amplitude=0))
    assert not weak["usable"] and "observed_mdb" not in weak


def test_interval_proof_matches_independent_integer_interpolation():
    p, tones = example()
    q = model.quadratic(tones, F(3, 40), p["proposals"]["low"], bound=(0, 1, F("2.066")))
    a = ray_proof._surfaces(q, 14)
    independent = ray_check.control(q)
    for x, w in zip(a, independent, strict=True):
        y = np.array(w, dtype=object)
        assert all(type(z) is int for z in x.flat)
        assert x[0, 0] != 0 and x[0, 0] * y[0, 0] > 0
        assert np.array_equal(x * y[0, 0], y * x[0, 0])
    assert ray_proof.cover([q], budget=0) is None
    with pytest.raises(ValueError):
        model.quadratic(tones, F(3, 40), p["proposals"]["low"], bound=(0, -1, F("2.066")))


def test_counterfeit_rectangle_and_invalid_candidate():
    p, tones = example()
    with pytest.raises(ValueError, match="uncertified rectangle"):
        ray_check.leaves(0, 0, [[[-1]]])
    with pytest.raises(ValueError, match="zero earlier"):
        model.prediction(dict(p["examples"]["low"], mix=[[0, 0]] * 4), 0)
    with pytest.raises(ValueError):
        model.quadratic(tones, F(3, 40), {"weights": [1] * 6, "splits": [0] * 6})
    with pytest.raises(ValueError):
        ray_proof.cover([{k: (-1, 0, 1, 1) for k in (1, 2)}])
    with pytest.raises(ValueError):
        model.prediction(dict(p["examples"]["closest"], cosine=model.PRECISION), 3)
