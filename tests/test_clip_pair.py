import numpy as np
import pytest

from experiments.clip_pair import clips, compare, labels, ticks


def test_ticks_inverse_and_gaps():
    slope = -0.139 / 1000.139
    for t in [0, 80000, 86400]:
        d = -0.6 + slope * t
        assert ticks(t, -0.6, slope, reverse=False) == round(10 * d)
        assert ticks(t + d, -0.6, slope, reverse=True) == round(-10 * d)
    x = np.ones(1200, complex)
    assert clips(x, 0, -1) is None
    assert clips(x, 1, 1) is None
    assert clips(x, 1, 0) is not None
    x[599] = np.nan
    assert clips(x, 1, -1) is None
    assert clips(x, 0, 0) is None


def test_observables_and_broken_phase_at_boundaries():
    f = np.full(60, 0.13)
    f[26] = 2.13
    signal = np.exp(2j * np.pi * (f[:, None] * np.arange(10) / 10 + np.arange(60)[:, None] / 3))
    for v in labels(signal):
        np.testing.assert_allclose(v, [0, 0, 0.5, 0, 0], atol=1e-11)
    assert labels(np.ones((60, 10), complex)) is None


def test_alignment_recovered_from_selected_stream_only(monkeypatch):
    monkeypatch.setattr("experiments.clip_pair.MINUTES", 144)
    a = np.ones((144, 600), complex)
    for i, x in enumerate(a):
        sec = 4 + (i % 5) * 12
        x[sec * 10 : sec * 10 + 10] = 0.02 * np.exp(0.4j * np.arange(10))
    b = np.full_like(a, np.nan)
    b.ravel()[120:] = a.ravel()[:-120]
    r = compare(a, b, 12, 0)
    # With a full-clip time shift the uncorrected control can contain two
    # identical peaks or none. Matched support must omit both cases.
    assert r["minutes"] == [121, 122, 123, 126, 127, 128, 131, 132, 133]
    assert r["eligible"] == 9
    assert r["phase_steps"]["aligned"]["hits"] == 9
    assert r["phase_weighted"]["shifted"]["hits"] == 0
    with pytest.raises(ValueError):
        compare(a, b[:10], 12, 0)
