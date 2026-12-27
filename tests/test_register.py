import numpy as np
import pytest

from closure.arrival import crest
from experiments import forecast, hardware, score


def test_positive_lead_is_not_proximity():
    peak = crest(np.full(20, -1.0), 0, 20)
    assert not score.positive_lead(peak, 3, 1)
    peak = {"hz": 0.5, "minute": 30}
    assert not score.positive_lead(peak, 29, 29)
    assert not score.positive_lead(peak, 32, 31)
    assert not score.positive_lead(peak, 45, 25)
    assert score.positive_lead(peak, 29, 25)


def test_censored_target(tmp_path, monkeypatch):
    f = tmp_path / "empty.csv"
    f.write_text("timestamp_utc,doppler_hz,snr_db\n")
    monkeypatch.setattr(forecast, "source", lambda *a, **kw: f)
    monkeypatch.setattr(score, "DAYS", {})
    monkeypatch.setattr(score, "europe", lambda *a, **kw: np.zeros(288))
    monkeypatch.setattr(score, "CAT", {})
    dummy = {"observables": {k: {"models": {}} for k in forecast.DERIVED}, "ebro": {}}
    result = score.score(dummy)
    assert result["ebro"]["all"]["n"] == 0
    assert all(r["observed"] is None for r in result["station"].values())


def test_control_exposure(monkeypatch):
    # 656 paired minutes after two hours, zero paired minutes in the shifted control.
    i = np.arange(1440)
    available = (i < 1433) & (i % 14 < 7)
    x = np.where(available[:, None], np.ones((1440, 600), complex), np.nan)
    assert available[120:].sum() == 656
    monkeypatch.setattr(
        hardware, "line_readings", lambda a: (np.full(len(a), np.nan), ["gap"] * len(a))
    )
    result = hardware.pair(
        x,
        x,
        {
            "prediction_hz": 0.139,
            "tolerance_hz": 0.015,
            "min_joint_minutes": 100,
            "minimum_confirmed": 60,
        },
    )
    assert result["matched_minutes"] == result["control_blocks"] == 0
    assert "timing_pass" not in result and "beat_pass" not in result


def test_commitment_mismatch(tmp_path):
    f = tmp_path / "receipt"
    f.write_text("{}")
    with pytest.raises(ValueError, match="commitment"):
        score.verify(f, "0" * 64)
