import cmath
import json
import math

import numpy as np
import pytest

from experiments import echo_side as sides
from experiments.data import EVIDENCE


def test_ideal_compression_invariance_reversal_and_swap():
    a, b = 1.2 + 0.6j, 0.35 - 0.55j
    g = 0.08
    values = [
        -g * a**2 * b.conjugate(),
        a * (1 - g * (abs(a) ** 2 + 2 * abs(b) ** 2)),
        b * (1 - g * (2 * abs(a) ** 2 + abs(b) ** 2)),
        -g * b**2 * a.conjugate(),
    ]
    assert sides.factors(values) == pytest.approx((1, 1))
    values[-1] *= cmath.exp(-0.41j)
    z = sides.factors(values)
    assert z == pytest.approx((1, cmath.exp(-0.41j)))
    transformed = [0.74 * v * cmath.exp(1j * (0.17 + j * 1.7)) for j, v in enumerate(values)]
    assert sides.factors(transformed) == pytest.approx(z)
    assert sides.factors(transformed[::-1]) == pytest.approx(z[::-1])
    assert sides.cross(transformed, transformed) == pytest.approx(z[1])


def test_phase_bound_is_sharp_by_explicit_shift():
    row = [-0.13, 1.0, 0.8, -0.12 * cmath.exp(-0.55j)]
    cap = sides.bound([row], 0.01)
    assert -0.55 < cap < 0

    def tangent(z, sign):
        t = math.asin(0.01 / abs(z))
        return z * cmath.exp(1j * t * sign) * math.cos(t)

    corner = [row[0], tangent(row[1], 1), tangent(row[2], -1), tangent(row[3], 1)]
    assert all(abs(a - b) <= 0.010000000001 for a, b in zip(corner, row, strict=True))
    assert sides.factors(corner)[1].imag == pytest.approx(cap)
    assert sides.bound([row], 0.12) == 1.0
    radius = sides.sign_radius([row])
    assert sides.bound([row], radius - 1e-6) < 0 < sides.bound([row], radius + 1e-6)
    assert sides.sign_radius([row[:3] + [row[3].conjugate()]]) == 0
    with pytest.raises(ValueError):
        sides.angle_limit(row, -1)


def test_upper_boundary_across_wrap_and_unit_circle():
    phases = np.arange(-120, 120, 0.1)
    rng = np.random.default_rng(121)
    for angle, width in rng.uniform([-math.pi, 0], [math.pi, math.pi], (50, 2)):
        q = cmath.exp(1j * angle)
        calc = sides.upper_sine(q, width)
        values = np.sin(angle + phases * width / 120)
        assert np.max(values) <= calc + 1e-12
        assert calc - np.max(values) < 0.004


def test_development_signed_phase_results():
    data = json.loads((EVIDENCE / "echo-training.json").read_bytes())
    result = sides.field(data["labels"])
    assert result["negative"] == [46, 45, 13]
    assert result["used_sweeps"] == 396
    assert result["hi"]["angle"] == pytest.approx(-0.499155816)
    assert result["lo"]["angle"] == pytest.approx(0.17838512)
    assert result["hi"]["length"] == pytest.approx(0.94446351)
    assert result["unmatched"]["length"] == pytest.approx(0.00932792, abs=1e-7)
    assert result["accepted"] == 46 and result["higher_real"] == 42
    assert sides.score({"accepted": 2, "scheduled": 5}, 0.1) is None
