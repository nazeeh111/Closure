import numpy as np
import pytest

from closure.bands import predict15, weights
from experiments.bands import summary


def test_unknown_oscillator_and_displacement():
    assert np.allclose(weights([5, 10, 20], 15, dispersion=True), np.array([-1, 6, 4]) / 9)
    v = {k: 2 + 0.02 * k + 25 / k for k in (5, 10, 15, 20, 25)}
    h = predict15(v)
    assert h["low"] == pytest.approx(v[15])
    assert h["high"] == pytest.approx(v[15])
    assert predict15({f: x for f, x in v.items() if f != 15}) == h
    shifted = predict15({f: x + 5 - 0.1 * f for f, x in v.items()})
    for k in h:
        assert shifted[k] - h[k] == pytest.approx(3.5)
    assert not predict15({5: 0, 10: 1, 15: 2, 20: None})


def test_no_target_coverage():
    assert summary([{"affine": 0.0, "low": 0.5}], [None], "low") == {"issued": 1, "paired": 0}
