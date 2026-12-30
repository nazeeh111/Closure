import io
import json
import wave

import numpy as np
import pytest

from closure import tone_reader as t
from closure.cli import main


def waveform(fs, starts=(3200,), hz=6.5, seed=11, orientation=1):
    n = (16 + 15 * max(len(starts) - 1, 0)) * fs
    time = np.arange(n) / fs
    rng = np.random.default_rng(seed)
    noise = rng.normal(size=n) + 1j * rng.normal(size=n)
    y = 3000 + 10 * noise
    for start in starts:
        length = round(start * fs / 1000)
        scale = 1300 * 2 ** (-0.5 * np.arange(10))
        q = np.arange(10 * fs) / fs
        y[length : length + 10 * fs] += np.repeat(scale, fs) * sum(
            np.exp(2j * np.pi * k * q) for k in t.comb.FREQUENCIES
        )
    z = y * np.exp(2j * np.pi * hz * time)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((2, 2, fs, 0, "NONE", "raw"))
        out.writeframes(
            np.stack((z.real, z.imag * orientation), axis=1).round().astype("<i2").tobytes()
        )
    return buf.getvalue()


@pytest.mark.parametrize(
    "fs,hz,where,orientation",
    [(12000, 17.75, 1711, -1), (24000, -3, 4100, 1), (20249, 0.375, 2870, 1)],
)
def test_new_rate_orientation_and_offset(fs, hz, where, orientation):
    report = t.read(waveform(fs, (where,), hz, orientation=orientation))
    assert report["search"]["status"] == "located"
    assert abs(report["search"]["start_ms"] - where) < 100
    assert report["search"]["carrier_eighths"] == 8 * orientation * hz
    assert report["checks"]["1"]["eligible_early"] == 5
    assert report["checks"]["1"]["gain_early"] == 0


def test_gaps_and_two_different_placements():
    assert t.read(waveform(12000, ()))["search"]["status"] == "no_sequence"
    raw = waveform(12000, (2400, 16500))
    q = t.read(raw)
    assert q["search"]["status"] == "ambiguous" and len(q["search"]["candidates"]) == 2
    assert "measurement" not in q
    assert t.read(raw, start_ms=2400)["search"]["status"] == "located"
    with pytest.raises(ValueError):
        t.read(raw, start_ms=25000)
    with pytest.raises(ValueError):
        t.carrier(2.18)


def test_output_owned_and_new(tmp_path, capsys):
    p = tmp_path / "unknown.wav"
    p.write_bytes(waveform(12000))
    new = tmp_path / "result.json"
    main(["tones", str(p), "--start-ms", "3200", "--carrier", "6.5", "--out", str(new)])
    before = new.read_bytes()
    assert "First level at 3.200" in capsys.readouterr().out
    assert json.loads(before)["search"]["manual_line"]
    with pytest.raises(SystemExit):
        main(["tones", str(p), "--out", str(new)])
    assert new.read_bytes() == before
