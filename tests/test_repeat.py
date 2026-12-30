import io
import wave
from itertools import combinations

import numpy as np
import pytest

from closure import repeat as r


def wav(samples, rate):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setparams((samples.ndim, 2, rate, 0, "NONE", "raw"))
        f.writeframes(samples.astype("<i2").tobytes())
    return buf.getvalue()


def inputs(rate=16000):
    ref = np.zeros(42 * 48000)
    noise = np.random.default_rng(9).normal(0, 9000, size=96000)
    ref[480000:576000] = ref[37 * 48000 : 39 * 48000] = noise
    t = wav(np.clip(ref, -30000, 30000), 48000)
    z = r.reference(t, rate)
    x = np.zeros(41 * rate, dtype=complex)
    for pos, sign in [(10, 1), (37, -1)]:
        a = (pos + 1) * rate + 17
        x[a : a + len(z)] = z * sign * 0.7 * (1 + 1j)
    return r.Receiver(wav(np.stack([x.real, x.imag], axis=1), rate)), z


@pytest.mark.parametrize("rate", [16000, 20249])
def test_fixed_fir_and_constant_phase_per_copy(rate):
    rx, z = inputs(rate)
    a = r.measure(rx, z, 1000, 0)
    b = r.measure(rx, z, 1000, 1, a)
    assert all(c["peak"]["offset_samples"] == 17 for p in (a, b) for c in p["copies"])
    assert not any(i < l and k < j for i, j in a["intervals"] for k, l in b["intervals"])
    assert r.admitted(a) == set(range(16))
    assert not r.select(a)["issued"]
    assert np.max(abs(r.differences(b))) == 0
    with pytest.raises(ValueError):
        r.measure(rx, z, 1000, 1)
    with pytest.raises(ValueError):
        r.measure(rx, z, 1000, 1, {"copies": [{"anchor": 0}]})


def fake(delta):
    def tile(v):
        return {
            "amplitude_mdb": v,
            "matched_mdb": v,
            "coherence_thousandths": [[1000] * len(v)] * 2,
        }

    blank = np.zeros_like(delta)
    return {
        "copies": [
            {"peak": {"lock": True}, "tiles": [tile(v) for v in values]}
            for values in (blank, delta)
        ]
    }


def test_signed_choice_missing_band_and_exact_bottleneck():
    dx = np.tile(np.arange(16) * 700, (4, 1))
    dx[1, :] *= -1
    a, b = fake(dx + 3700), fake(np.full_like(dx, -1200))
    p = r.select(a, b)
    assert p["best"]["bands"] == [15, 0] and p["best"]["margin_mdb"] == 10500
    assert p["issued"] and r.evaluate(p, a, b)["one_loss_pass"]
    assert not r.evaluate(p, b, a)["pass"]
    x = r.contrasts(a, b)
    pairs = list(combinations(range(16), 2))
    scores = [max(sorted(x[:, i] - x[:, j])[1], sorted(x[:, j] - x[:, i])[1]) for i, j in pairs]
    exact = max(
        min(scores[j], scores[i])
        for i, j in combinations(range(len(pairs)), 2)
        if set(pairs[i]).isdisjoint(pairs[j])
    )
    assert min(row["margin_mdb"] for row in p["one_loss"]) == exact
    a["copies"][0]["tiles"][1]["coherence_thousandths"][0][15] = 200
    assert not r.evaluate(p, a, b)["pass"]


def test_reject_unrelated_input_and_changed_reference():
    with pytest.raises(ValueError):
        r.Receiver(wav(np.zeros(44000), 22000))
    with pytest.raises(ValueError):
        r.reference(b"", 20000)
    x = np.zeros(42 * 48000)
    x[480000] = 1
    with pytest.raises(ValueError):
        r.reference(wav(x, 48000), 16000)
    assert r._peak(np.zeros(12), np.ones(8))[1] == 0
