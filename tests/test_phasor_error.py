"""Analytical, synthetic and negative cases for the disk certificates."""

import math
from fractions import Fraction as F

import pytest

from closure import phasor_error as p
from experiments import phasor_check as v


def test_exact_radial_critical_error_and_partition():
    # Relative disks. The gain intervals first touch when (1+e)/(1-e)=2.
    # A linear phase can absorb any two angles.
    rows = [(-3, 100, 100, 100, 100, 10000), (4, 100, 400, 100, 400, 350000000)]
    q = p.solve(rows)
    assert (q["lower"], q["upper"]) == (3333, 3334)
    v.case(rows, q)
    q["excluded_intervals"].pop(0)
    with pytest.raises(ValueError, match="partition"):
        v.case(rows, q)


def test_known_linear_phase_and_nonaffine_alternative():
    rows = [(k, 1000, 1500, 1000, 1500, (7000000 + k * 140000000) % p.TURN) for k in (-4, -3, 3, 4)]
    q = p.solve(rows)
    assert q["lower"] == 0 and q["upper"] == 1
    v.case(rows, q)
    rows[-1] = (*rows[-1][:5], (rows[-1][5] + 50000000) % p.TURN)
    q = p.solve(rows)
    assert q["lower"] > 10
    v.case(rows, q)
    q["witness"]["gain"] = [1, 1000000]
    with pytest.raises(ValueError, match="witness"):
        v.case(rows, q)


def test_independent_integer_trigonometry():
    v.check_pi()
    for angle in (0, 1, 100, 9999, 45000000, 89999999, 90000001, 179999990, 180000000):
        low, high = p._cos(angle)
        reflo, refhi = v.cosine(F(angle))
        assert low * v.Q <= reflo * p.UNIT <= refhi * p.UNIT <= high * v.Q
        assert math.isclose(math.cos(math.tau * angle / p.TURN), low / p.UNIT, abs_tol=1e-14)


def test_gapped_indices_wrap_and_nonparallel_strips():
    for slope in [1, 44999999, 270000001, 359999999]:
        arcs = [(j, (slope * j - 125) % p.TURN, 0) for j in (-4, -3, 2, 3, 4)]
        a, b = p._common(arcs)
        assert all((a + j * b - q) % p.TURN == 0 for j, q, w in arcs)
        arcs[-1] = (4, arcs[-1][1] + 1, 0)
        assert p._common(arcs) is None
    with pytest.raises(ValueError):
        p.solve([(0, 1, 1, 1, 1, 0)] * 2)


def test_joint_guards_one_omission():
    # Largest influence can switch when absolute and relative disks differ.
    import json
    from pathlib import Path

    q = json.loads(
        (Path(__file__).resolve().parents[1] / "evidence" / "phasor-study.json").read_bytes()
    )
    for basis, expect in [("guard", -2000), ("relative", 2000)]:
        rows = [
            r["result"]
            for r in q["plans"]
            if r["source"] == "target"
            and r["basis"] == basis
            and r["step"] == 0
            and len(r["result"]["frequencies_hz"]) == 5
        ]
        assert len(rows) == 6
        first, second, *_ = sorted(rows, key=lambda r: r["upper"])
        assert first["upper"] < second["lower"] and expect not in first["frequencies_hz"]
