from fractions import Fraction

import numpy as np
import pytest

from closure import comb


def step(amplitudes, phases, n=10):
    def line(a, p):
        return {"amplitude": a, "phase_mdeg": p, "guards": [n] * 6}

    return {
        "step": 0,
        "sections": [
            {"lines": [line(1000, 0) for _ in range(6)]},
            {"lines": [line(a, p) for a, p in zip(amplitudes, phases, strict=True)]},
        ],
    }


def test_arbitrary_linear_phase_and_gain():
    q = comb.compare(step([333] * 6, [(k * 18141 + 313) % 360000 for k in comb.FREQUENCIES]))
    assert q["eligible"]
    assert q["gain"]["ratio"] == [1, 1]
    assert all(p["remaining_mdeg"] == 0 for p in q["phase"].values())


def test_extreme_gain_one_loss_and_no_signal():
    q = comb.compare(step([1500, 1000, 1000, 1000, 1000, 1000], [0, 70000, 0, 0, 0, 0]))
    assert Fraction(*q["gain"]["ratio"]) == Fraction(1490 * 990, 1010 * 1010)
    assert q["gain"]["over_2db"] and not q["one_loss"]["over_2db"]
    assert q["phase"]["negative"]["remaining_mdeg"] > 100000
    r = comb.compare(step([1500, 1700, 30, 1000, 0, 0], [0] * 6))
    assert r["one_loss"]["over_2db"]
    assert not comb.compare(step([0] * 6, [0] * 6))["eligible"]
    with pytest.raises(ValueError):
        comb.compare(step([100] * 6, [0] * 6), multiplier=-1)


def test_tone_projections_and_guard_interference():
    fs = 20249
    n = round(0.2 * fs)
    tau = 2j * np.pi * np.arange(n) / fs
    z = 0.2 * np.exp((17.75 - 4000) * tau) + 0.01j * np.exp((17.75 - 4000 + 35) * tau)
    a = comb.project(z, fs, 142)[0]
    assert a["amplitude"] / comb.UNIT == pytest.approx(0.2, abs=0.00001)
    assert max(a["guards"]) / comb.UNIT == pytest.approx(0.01, abs=0.00001)
    assert abs(a["phase_mdeg"]) < 1
    with pytest.raises(ValueError):
        comb.project(z[:-1], fs, 142)
