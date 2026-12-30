import struct

import numpy as np
import pytest

from closure import receiver_clock as r


@pytest.mark.parametrize(
    "hz,category", [(1000, "ordinary"), (1200, "ordinary"), (1500, "hour"), (440, "uncertain")]
)
def test_radio_marker_and_contradictions(hz, category):
    t = np.arange(8000) / 8000
    x = np.sin(2 * np.pi * hz * t)
    q = r.marker(x, 8000, 0)
    assert q["class"] == category
    conflict = x.copy()
    conflict[4000:] = np.sin(2 * np.pi * (1500 if category == "ordinary" else 1200) * t[4000:])
    assert r.marker(conflict, 8000, 0)["class"] == "uncertain"
    starts = ["2026-02-07T10:00Z", "2026-02-07T10:01Z"]
    cal = {"labels": starts, "listed": True, "count": 2}
    y = r.resolve(x, 8000, {"calendar": cal, "frames": [{"start_ms": 0}]})
    assert (
        y["labels"] == {"hour": starts[:1], "ordinary": starts[1:], "uncertain": starts}[category]
    )
    assert r.marker(x[:1000], 1000, 0)["class"] == "unavailable"


def test_riff_total_and_duplicate_channel_fix_fail_closed():
    x = np.arange(60000, dtype="<i2")
    stereo = np.column_stack([x, x]).astype("<i2").tobytes()
    fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, 2, 1000, 4000, 4, 16)
    stream = b"WAVE" + fmt + struct.pack("<4sI", b"data", len(stereo)) + stereo
    raw = b"RIFF" + struct.pack("<I", len(stream) + 8) + stream
    a, rate, meta = r.read(raw)
    assert np.array_equal(a, x) and rate == 1000
    assert meta["normalization"] == ["length_includes_header", "identical_channels"]
    with pytest.raises(ValueError, match="different channels"):
        r.read(raw[:-1] + b"X")
    for delta in (1, 4, 8, 9):
        with pytest.raises(ValueError):
            r.read(raw[:-delta])
    fake = b"RIFF" + struct.pack("<I", len(stream)) + stream
    with pytest.raises(ValueError):
        r.read(fake[:-8])
    assert np.array_equal(r.read(fake)[0], a)
