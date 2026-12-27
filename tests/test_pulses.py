import numpy as np

from experiments.pulses import ISSUES, forecast_one, label


def test_future_peak_and_missing():
    t = np.arange(-90, 35) + 0.5
    signal = 0.3 * np.cos(2 * np.pi * (t - 14.5) / 32) + 0.005 * t - 1
    for lag in [0.0, 5.0, -3.0]:
        a = forecast_one(signal[:90], lag)
        truth = label(0.3 * np.cos(2 * np.pi * (t[-30:] - lag - 14.5) / 32))
        assert a["period_min"] == 32
        assert a["offset_min"] == truth["offset_min"]
        assert a["height_hz"] == truth["height_hz"]
    assert forecast_one(np.full(90, np.nan), 0) is None
    assert label(np.full(30, np.nan)) is None
    assert max(ISSUES) + 35 <= 1440
