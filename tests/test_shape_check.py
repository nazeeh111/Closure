"""Small analytical problems and hostile edits to the published measurement."""

import copy
import math
from fractions import Fraction

import pytest

from experiments import shape_check as check


def test_continuous_delay_certificate_at_an_off_grid_maximum():
    # |3 + (4i) z^13| has maximum seven. Rotate the first coefficient
    # so there is no reason the attaining nanosecond falls on an FFT bin.
    scale = 10**21
    z = [(3 * scale, 4 * scale), *([(0, 0)] * 12), (0, 2 * scale)]
    delta = 11 * scale
    r = check.enclose(z, delta**2)
    exact = Fraction(7 * check.TICK, 11)
    assert r["lower"] <= exact <= r["upper"]
    assert r["upper"] - r["lower"] <= 1000
    sign, j, m = r["rational_point"]
    point = complex(sign * (m * m - j * j), sign * 2 * j * m) / (j * j + m * m)
    assert math.isclose(abs(3 + 4j + 2j * point**13) / 11, 7 / 11, abs_tol=1e-8)


def test_recount_detects_refit_leakage_and_score_substitution():
    a = check.read("shape-issue")["first"]
    b = check.read("shape-scores")["second"]
    x = copy.deepcopy(b)
    x["iq-b"]["copies"][1]["interval"][0] -= 17
    with pytest.raises(ValueError, match="overlap"):
        check.verify_reads(a, x)
    x = copy.deepcopy(b)
    x["iq-b"]["copies"][0]["carrier_eighths"] += 2
    with pytest.raises(ValueError, match="refit"):
        check.verify_reads(a, x)
    wrong = check.read("shape-scores")["outcome"]["full"]["scores"][0][0]
    with pytest.raises(ValueError, match="grid point"):
        check.check_score(wrong, *check.states(b, "full"))


def test_disjoint_triples_and_phase_budget():
    u = check.read("shape-issue")
    r = check.read("shape-scores")
    q = u["choice"]["triples"]
    t = check.verify_triples(u["first"], r["second"], q, r["outcome"])
    assert [j["criteria"] for j in t] == [False, True]
    assert set(t[0]["bins"]).isdisjoint(t[1]["bins"])
    q["chosen"][0]["bins"][0] += 1
    with pytest.raises(ValueError, match="selection"):
        check.verify_triples(u["first"], r["second"], q, r["outcome"])
