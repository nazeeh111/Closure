import struct
from datetime import UTC, datetime

import numpy as np
import pytest

from closure import audio_code, broadcast, timecode
from experiments import clock_holdout as h


def chunk(tag, data):
    return tag + struct.pack("<I", len(data)) + data + (b"\0" if len(data) % 2 else b"")


def riff(payloads, *, rate=1000, width=16, kind=1, channels=1):
    fmt = struct.pack(
        "<HHIIHH", kind, channels, rate, rate * channels * width // 8, channels * width // 8, width
    )
    return (
        b"RIFF"
        + struct.pack("<I", 4 + 8 + len(fmt) + sum(map(len, payloads)))
        + b"WAVE"
        + chunk(b"fmt ", fmt)
        + b"".join(payloads)
    )


def test_blind_multi_chunk_samples_ignore_external_clock_payloads():
    w = timecode.word(datetime(2021, 7, 12, 23, 50, tzinfo=UTC))
    x = np.zeros(60000)
    for k in range(1, 60):
        end = (
            800
            if k % 10 == 9
            else 500
            if k in timecode.SECONDS and w[timecode.SECONDS.index(k)] == "1"
            else 200
        )
        x[1000 * k + 30 : 1000 * k + end] = 1
    i = np.arange(len(x))
    z = (0.4 + 0.1 * x * np.cos(2 * np.pi * i / 10)) * np.exp(2j * np.pi * 3 * i / 1000)

    def make(marker):
        parts = []
        for j in range(0, len(z), 512):
            parts += [
                chunk(b"kiwi", marker),
                chunk(b"data", z[j : j + 512].astype("<c8").tobytes()),
            ]
        return riff(parts, kind=3, width=32, channels=2)

    first = make(b"2026-02-02")
    other = make(b"2019-10-23")
    a, r, meta = audio_code.unpack(first, iq=True)
    b = audio_code.unpack(other, iq=True)[0]
    assert np.array_equal(a, b)
    assert meta["data_chunks"] == 118 and r == 1000
    assert broadcast.inspect(a, r)["calendar"]["labels"] == ["2021-07-12T23:50Z"]
    with pytest.raises(ValueError, match="mono"):
        audio_code.unpack(first)
    with pytest.raises(ValueError):
        audio_code.unpack(first[:-3], iq=True)


def test_signed_24_bit_and_prefix():
    vals = [-8388608, -1, 0, 8388607]
    audio = b"".join(i.to_bytes(3, "little", signed=True) for i in vals) * 100000
    raw = riff([chunk(b"JUNK", b"x"), chunk(b"data", audio)], width=24)
    with pytest.raises(ValueError, match="360"):
        audio_code.unpack(raw)
    a, r, m = audio_code.unpack(raw, prefix=True)
    assert list(a[:4]) == vals and len(a) == 360 * r and m["available"] == 400000


def test_name_formats_and_no_label():
    y = datetime(2031, 5, 7, 12, 43, 11, tzinfo=UTC)
    for k, name in (
        ("tone-a", "2031-05-07T12 43 11Z_foo.wav"),
        ("iq-a", "local_2031-05-07T12_43_11Z_foo.wav"),
        ("tone-b", "a/gqrx_20310507_124311_freq.wav"),
    ):
        assert h.reference_time(k, name) == y
    assert h.reference_time("unlabeled", "test.wav") is None
    with pytest.raises(ValueError):
        h.reference_time("iq-b", "unknown.wav")
    with pytest.raises(ValueError):
        h.check_names({k: "outcome" for k in h.BLIND})


def test_prediction_requires_public_readback_before_opening_recording(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "readback", lambda stage: tmp_path / "absent")
    monkeypatch.setattr(h, "read_audio", lambda *a, **kw: pytest.fail("opened audio"))
    with pytest.raises(ValueError, match="readback"):
        h.issue(offline=True)
    with pytest.raises(ValueError, match="readback"):
        h.replay(offline=True)
