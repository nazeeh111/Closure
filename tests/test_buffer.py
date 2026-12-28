"""Validation of local differences, fixed portions and one-minute block custody."""

import json

import numpy as np
import pytest

from closure.buffer import (
    certify,
    native_roughness,
    priority,
    rolling_bounds,
    roughness,
    select,
    tile,
)
from experiments import tokyo


def smooth(line):
    return np.convolve(np.pad(line, (3, 0), mode="edge"), np.ones(4) / 4, mode="valid")


def test_no_loss_on_synthetic_startup_and_known_envelope():
    rng = np.random.default_rng(55)
    a = rng.uniform(0.1, 1, 360)
    m = smooth(a)
    restored, lo, hi = rolling_bounds(m, 0.0)
    assert np.allclose(restored, a)
    assert np.all(lo <= a) and np.all(hi >= a)
    assert np.array_equal(rolling_bounds(m[:120], 0.0)[0], restored[:120])
    f = rng.normal(1000, 0.27, len(a))
    assert np.allclose(roughness(smooth(f)), native_roughness(f))
    assert np.allclose(roughness(smooth(f + 1.5 + 0.002 * np.arange(len(f)))), native_roughness(f))
    local = smooth(f)
    after = local.copy()
    after[12:] += np.arange(len(after) - 12) * 0.1 + 30
    assert roughness(after)[0, 0] == roughness(local)[0, 0]
    assert roughness(after)[0, 1] == pytest.approx(roughness(local)[0, 1])
    with pytest.raises(ValueError):
        rolling_bounds([1.0, 0.1, 1.0, 0.1], 0.0)


def test_rounding_box_encloses_positive_blocks_and_known_winners():
    rng = np.random.default_rng(6016)
    z = rng.lognormal(-6, 1, size=60 * 50)
    levels = 20 * np.log10(np.round(smooth(z), 8))
    m = 10 ** (np.round(levels, 6) / 20)
    reconstructed, lo, hi = rolling_bounds(m, 5.0001e-9 + 5.8e-8 * m)
    assert (lo <= z).all() and (hi >= z).all()
    scale = tile(m)[:, :, :, -1]
    predicted, stable = certify(reconstructed, lo, hi, scale)
    assert stable.sum() > 1
    assert np.array_equal(predicted[stable], priority(z, scale).argmax(axis=1)[stable])
    shifted = levels.copy()
    shifted[120:] += 3
    with pytest.raises(ValueError, match="inconsistent"):
        rolling_bounds(10 ** (shifted / 20), 1e-8)


def test_signal_priority_is_scale_invariant_and_missing_is_not_zero():
    a = [1.0] * 60
    assert select(a)["status"] == "tie"
    a[15] = 0.03
    assert select(a)["offset_s"] == 12
    assert select(70 * np.array(a)) == select(a)
    assert select(a[:12] + [None] + a[13:])["status"] == "gap"
    assert select(a[:12] + [0.0] + a[13:])["status"] == "zero"
    for i in (-1, False, np.nan, "1"):
        with pytest.raises(ValueError):
            select([i] + a[1:])


def test_preissue_channel_split_and_rejected_labels(monkeypatch):
    assert len(tokyo.catalog()) == 20
    with pytest.raises(ValueError, match="withheld"):
        tokyo.load(3, "freq", "level")
    with pytest.raises(ValueError, match="withheld"):
        tokyo.load(10, "freq", "trial")
    monkeypatch.setattr(tokyo, "load", lambda *args: pytest.fail("unverified held input was read"))
    with pytest.raises(ValueError, match="receipt"):
        tokyo.verify(None)


def test_primary_decision_not_given_by_aggregate_alone():
    d = json.loads((tokyo.EVIDENCE / "tokyo-development.json").read_text())["daily"]
    fake = {str(k): json.loads(json.dumps(d[str(1 + k % 2)])) for k in tokyo.TEST}
    assert tokyo.decide(fake)["primary"]
    for j in (3, 4, 5):
        fake[str(j)]["matches"]["weak_mean"] = fake[str(j)]["matches"]["selected"]
    assert tokyo.decide(fake)["advantage_days"] == 5
    assert not tokyo.decide(fake)["primary"]
    for r in fake.values():
        r["both_stable"] = 0
    assert tokyo.decide(fake)["stable_criterion"] is None


def test_recorded_choices_agree_with_native_level_path_for_exact_data(monkeypatch):
    rng = np.random.default_rng(233)
    a = rng.uniform(0.01, 0.065, 60 * 6 + 12)
    monkeypatch.setattr(tokyo, "END", len(a))
    monkeypatch.setattr(tokyo, "SPAN", slice(12, len(a)))
    observed = tokyo.design(20 * np.log10(smooth(a)))
    assert len(observed) == 6
    assert [select(v)["offset_s"] // 12 for v in a[12:].reshape(6, 60)] == observed[:, 0].tolist()


def test_repeating_motion_can_be_invisible():
    f = np.tile([999.0, 1001.0, 1002.0, 998.0], 15)
    assert np.all(native_roughness(f) == 0)
    assert np.all(roughness(smooth(f)) == 0)


def test_label_rounding_strict_inequality():
    v = np.array([[0, 100001, 100001 + k, 50, 100] for k in (671, 672, 673)], dtype=np.int64)
    assert tokyo.separated_labels(v).tolist() == [False, False, True]
    with pytest.raises(ValueError, match="integer"):
        tokyo.separated_labels(v * 1e-6)
