"""Constructive, invariant, independent arithmetic and exact-certificate tests."""

import json
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
from math import comb

import numpy as np
import pytest

from closure import gain
from closure.cli import main
from experiments import gain_exact as exact
from experiments.data import EVIDENCE


def test_recoverable_product_zero_outer_and_scale():
    # Evaluate in time. No model construction using the code under test.
    z = np.exp(2j * np.pi * np.arange(32) / 32)
    h = np.array([0.0, -0.275j, 0.5 * np.exp(0.617j), 0.11 - 0.21j])
    x = 2 - 0.3j
    y = 0.4 + 1.3j
    response = 1 + 2 * np.real(h[:, None] * z)
    assert response.min() >= -1e-15
    series = (x + y * z) * response
    values = np.fft.fft(series)[:, [-1, 0, 1, 2]] / 32
    np.testing.assert_allclose(gain.model(h, x, y), values, atol=1e-14)
    results = gain.fit(values)
    assert max(results["lower"]) < 1e-8 and max(results["upper"]) < 1e-5
    np.testing.assert_allclose(abs(results["gain"]), abs(h), atol=0.001)
    scaled = values * np.array([1e-260, -1e279, 1e-73j, 3j])[:, None]
    recovered = gain.fit(scaled)
    assert max(recovered["upper"]) < 1e-5
    with pytest.raises(RuntimeError, match="budget"):
        gain.fit(values, limit=4)
    for item in ([[0j] * 4], [], [[np.nan] * 4]):
        with pytest.raises(ValueError):
            gain.fit(item)


def test_independent_matrix_projection_and_four_line_symmetries():
    rng = np.random.default_rng(511)
    ys = rng.normal(size=(4, 4)) + 1j * rng.normal(size=(4, 4))
    ys /= np.linalg.norm(ys, axis=1)[:, None]
    h = 0.45 * np.exp(1j * rng.uniform(-3.0, 3.0, 4))
    errors, x, y = gain.projection(h, ys)
    for j, z in enumerate(h):
        m = np.array([[z.conjugate(), 0], [1, z.conjugate()], [z, 1], [0, z]])
        res = np.linalg.lstsq(m, ys[j], rcond=None)
        assert res[0] == pytest.approx([x[j], y[j]])
        assert abs(float(res[1][0]) ** 0.5 - errors[j]) < 1e-12
    e = gain.fit(ys, tolerance=0.008)
    assert min(e["lower"]) > 0.025
    for transformed in (ys[:, ::-1], ys * np.exp(1j * 0.876 * np.arange(4)), ys.conj()):
        t = gain.fit(transformed, tolerance=0.008)
        assert np.all(t["lower"] <= e["upper"]) and np.all(t["upper"] >= e["lower"])
        assert np.all(t["upper"] <= e["flat"] + 2e-10)


def test_exact_polynomial_agrees_with_direct_least_squares():
    rng = np.random.default_rng(243)
    for _ in range(55):
        row = tuple(tuple(map(int, r)) for r in rng.integers(-500, 500, (4, 2)))
        v = np.array([complex(*z) for z in row])
        a, b = map(int, rng.integers(-50, 51, 2))
        z = complex(a, b) / 100
        m = np.array([[z.conjugate(), 0], [1, z.conjugate()], [z, 1], [0, z]])
        r = np.linalg.norm(v - m @ np.linalg.lstsq(m, v, rcond=None)[0]) / np.linalg.norm(v)
        k = int(exact.PRECISION * r)
        assert exact.quartic(row, a, b, 100, k) >= 0
        assert exact.quartic(row, a, b, 100, k + 1) <= 0


def evaluate_bernstein(grid, x, y):
    def basis(t, i):
        return comb(4, i) * t**i * (1 - t) ** (4 - i)

    return sum(
        Fraction(z) * basis(x, i) * basis(y, j)
        for i, row in enumerate(grid)
        for j, z in enumerate(row)
    )


def test_integer_square_cover_and_split_orientation():
    vals = ((1, 2), (7, 5), (-6, 3), (11, -5))
    grid = exact.bernstein(vals, 34567)
    factor = Fraction(grid[0][0], exact.quartic(vals, -2, -2, 4, 34567))
    assert factor > 0
    for iy, q in enumerate(exact.halves(grid)):
        for ix, cell in enumerate(exact.halves(q)):
            t = Fraction(7, 13)
            u = Fraction(1, 3)
            x, y = (ix + t) / 2, (iy + u) / 2
            got = evaluate_bernstein(cell, t, u)
            assert got == 256 * evaluate_bernstein(grid, x, y)
            d = 78
            a, b = int((x - Fraction(1, 2)) * d), int((y - Fraction(1, 2)) * d)
            assert got == factor * 256 * exact.quartic(vals, a, b, d, 34567) * Fraction(4, d) ** 4


def test_certifier_rejects_overstatement():
    # Gain 1/4, underlying lines 1 and 2, hence a perfect rational fit.
    tones = {"first_hz": 0, "second_hz": 14, "relative": [[0.25, 0], [1.5, 0], [2.25, 0], [0.5, 0]]}
    cert = {"lower": 0, "upper": 0, "gain": [exact.WITNESS // 4, 0]}
    assert exact.check(tones, cert) == 0
    assert exact.scaled(Decimal("0.123456789")) == 123456789
    with pytest.raises(ValueError):
        exact.scaled(Decimal(".1234567891"))
    with pytest.raises(ValueError):
        exact.check(tones, {**cert, "gain": [0, 0]})
    with pytest.raises(ValueError):
        exact.check(tones, {**cert, "lower": 1, "upper": 1})
    with pytest.raises(ValueError):
        exact.check(tones, {**cert, "gain": [exact.WITNESS, 0]})
    with pytest.raises(ValueError):
        exact.prove(exact.exact_row(tones), 1, max_nodes=1)


def test_cli_one_measured_development_case(tmp_path, capsys):
    case = json.loads((EVIDENCE / "echo-training.json").read_bytes())["labels"]["1413"]
    source = tmp_path / "measurement.json"
    out = tmp_path / "answer.json"
    source.write_text(json.dumps({"observed": case}))
    args = ["echo-gain", str(source), "--allowance", ".05", "--out", str(out)]
    assert main(args) == 0
    small = json.loads(capsys.readouterr().out)
    assert small["counts"] == {"compatible": 2, "excluded": 6, "unsupported": 2}
    result = json.loads(out.read_text())
    assert len(result["sweeps"]) == 10
    before = out.read_bytes()
    with pytest.raises(SystemExit):
        main(args)
    assert out.read_bytes() == before
    doc = {"observed": deepcopy(case)}
    doc["observed"]["sweeps"][-1]["slot"] = 0
    with pytest.raises(ValueError, match="repeated"):
        gain.report(doc, 0.1)
    assert gain.classify(0.049, 0.051, 0.05) == "unresolved"
