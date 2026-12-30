from datetime import UTC, datetime

import numpy as np
import pytest

from closure import low_if, timecode


def shifted_example(fs, carrier=1006):
    x = np.arange(60 * fs) / fs
    word = timecode.word(datetime(2032, 2, 29, 7, 43, tzinfo=UTC))
    data = dict(zip(timecode.SECONDS, word, strict=True))
    widths = [0] + [
        0.8 if k % 10 == 9 else 0.5 if data.get(k) == "1" else 0.2 for k in range(1, 60)
    ]
    a = (x % 1 >= 0.03) & (x % 1 < np.take(widths, np.floor(x).astype(int)))
    code = 0.19 * a * np.cos(2 * np.pi * 100 * x)
    drift = 0.45 * np.sin(2 * np.pi * x / 15) + 0.004 * x**2
    return (1 + code) * np.cos(2 * np.pi * carrier * x + drift) + np.random.default_rng(801).normal(
        0, 0.01, len(x)
    )


@pytest.mark.parametrize("rate", [8000, 11025, 48000])
def test_clock_through_unknown_phase(rate):
    y = low_if.examine(shifted_example(rate), rate)
    assert y["carrier_hz"] == 1006
    for q in y["readings"].values():
        assert q["calendar"]["labels"] == ["2032-02-29T07:43Z"]


def test_bare_carrier_unusable_or_silent():
    y = low_if.examine(np.zeros(60 * 8000), 8000)
    assert all(q["status"] == "no_frame" for q in y["readings"].values())
    with pytest.raises(ValueError):
        low_if.locate(np.ones(90000), 1000)
