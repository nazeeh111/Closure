"""Independent checks on the geometry, alignment separation and prior use."""

import itertools
import math

import numpy as np
import pytest

from closure import shape


def test_delay_and_complex_gain_do_not_change_shape():
    rng = np.random.default_rng(37)
    for i in range(6):
        x = rng.normal(size=90) + 1j * rng.normal(size=90)
        if i == 0:
            x[1:89] = 0
        y = x * (3 - 5j) * np.exp(2j * np.pi * (i + 0.5) / shape.GRID * np.arange(90))
        q = shape.similarity(x, y)
        assert q["upper"] == 1000000 and q["lower"] >= 999996
    assert shape.similarity(np.zeros(90), np.ones(90)) is None
    assert (math.pi * 44.5 / shape.GRID) ** 2 / 2 < 2.28e-6


def item(h, ok=True):
    v = h / np.linalg.norm(h)
    u = np.rint(np.stack([v.real, v.imag], axis=1) * 1e6).astype(int).tolist()
    return {"lock": ok, "coefficients": dict.fromkeys(("full", "early", "late", "hann"), u)}


def test_static_spectra_common_changes_and_gains():
    rng = np.random.default_rng(71)
    spectra = np.exp(1j * rng.uniform(-3, 3, (4, 90))) * rng.uniform(0.5, 1.5, (4, 90))
    k = np.arange(90)
    a = {
        "copies": [
            item(spectra[0] * spectra[2] * np.exp(1j * k)),
            item(1j * spectra[0] * spectra[3]),
        ]
    }
    b = {
        "copies": [
            item(spectra[1] * spectra[2]),
            item(5 * spectra[1] * spectra[3] * np.exp(-0.31j * k)),
        ]
    }
    q = shape.forecast(a, b)
    assert not q["issued"]
    assert q["selection_similarity"]["lower"] >= 999996
    assert q["triples"]["chosen"][0]["margin_mdeg"] < 5


def test_assignment_swap_and_lost_coverage():
    n = np.arange(90)
    a = {"copies": [item(np.exp(1j * n)), item(np.exp(1j * 0.61 * n * n))]}
    b = {"copies": [item(np.ones(90)), item(np.ones(90))]}
    states = shape.network(a, b)
    q = shape.forecast(a, b)
    assert q["issued"]
    result = shape.evaluate(q, states, states)
    assert result["primary_pass"] and result["secondary_pass"]
    assert not shape.evaluate(q, states, states[::-1])["primary_pass"]
    c = {"copies": [{**a["copies"][0], "lock": False}, a["copies"][1]]}
    assert not shape.evaluate(q, states, shape.network(c, b))["primary_pass"]


def test_equal_spacing_bound_and_phase_wrap():
    values = np.zeros(90, dtype=complex)
    for i, j in itertools.product((-1, 1), repeat=2):
        k = np.array([5, 21, 37])
        values[k] = np.exp(1j * (k * 1.8 + 3.1 + np.deg2rad([i * 20, j * 20, i * 20])))
        assert abs(shape._angle(values, k)) <= 80000
    with pytest.raises(ValueError):
        shape.similarity(np.zeros(50), np.zeros(50))
