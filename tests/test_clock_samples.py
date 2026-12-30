import io
import wave
from datetime import datetime, timedelta

import numpy as np
import pytest

from closure import clock_reader, clock_samples, time_slots, timecode
from closure.cli import main

FIRST = "2026-12-07T20:56Z"


def short_file():
    rate = 1000
    n = 84 * rate
    x = np.zeros(n)
    for m in range(2):
        t = datetime.fromisoformat(FIRST) + timedelta(minutes=m)
        bits = dict(zip(timecode.SECONDS, timecode.word(t), strict=True))
        for j in range(1, 60):
            if not m and j == 21:
                continue
            start = (m * 60 + j) * rate
            stop = 800 if j % 10 == 9 else 500 if bits.get(j) == "1" else 200
            x[start + 30 : start + stop] = 1500
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "raw"))
        w.writeframes(np.rint(x * np.cos(np.arange(n) * np.pi / 5)).astype("<i2").tobytes())
    return buf.getvalue()


def test_short_recording_supports_previous_ambiguity_and_one_slot(tmp_path, capsys):
    raw = short_file()
    q = clock_reader.decode(raw)
    assert q["calendar"]["count"] == 2
    assert q["extra_bit"] == {"answer": "0", "slot": 21, "conflict": False, "labels": [FIRST]}
    corrupted = {**q["fragment"], "symbols": "M" + q["fragment"]["symbols"][1:]}
    assert clock_reader.extra_bit(corrupted, q["calendar"])["conflict"]
    p = tmp_path / "new.wav"
    p.write_bytes(raw)
    main(["clock", "--wav", str(p), "--acquire", "61", "--minutes", "1"])
    text = capsys.readouterr().out
    assert "Follow-up leaves 1 compatible label" in text and FIRST in text


def test_observation_reads_only_selected_second():
    tape = clock_samples.Tape(short_file())
    rec = tape.acquire(61)
    plan = time_slots.design(rec["calendar"]["labels"], minutes=1)
    start = rec["frames"][0]["start_ms"] + 81000
    original = tape.samples
    seen = []

    def monitor(i, n):
        seen.append((i, n))
        return original(i, n)

    tape.samples = monitor
    q = tape.check(rec, plan)
    assert seen == [(start, 1000)]
    assert q["answers"] == "0" and q["matches"] == [{"label": FIRST, "disagreements": []}]
    tape.samples = lambda i, n: np.zeros(n)
    silent = tape.check(rec, plan)
    assert silent["answers"] == "?" and len(silent["matches"]) == 2
    assert not silent["within_fade"]
    with pytest.raises(ValueError):
        tape.check({**rec, "wav_sha256": "other"}, plan)
    with pytest.raises(ValueError):
        tape.check(rec, plan, 1)
    tape.samples = original
    with pytest.raises(ValueError):
        tape.acquire(100)


def test_do_not_reuse_a_slot_in_acquisition():
    tape = clock_samples.Tape(short_file())
    rec = tape.acquire(82)
    plan = time_slots.design(rec["calendar"]["labels"], minutes=1)
    result = tape.check(rec, plan)
    assert result["examined_seconds"] == 0
    assert result["measurements"][0]["status"] == "overlaps_prefix"
    assert len(result["matches"]) == 2


def test_reject_bad_trial_options(tmp_path):
    with pytest.raises(SystemExit):
        main(["clock", "--word", "?" * 31, "--acquire", "120"])
    path = tmp_path / "empty.wav"
    path.write_bytes(short_file())
    with pytest.raises(SystemExit):
        main(["clock", "--wav", str(path), "--acquire", "120", "--prefix"])
    with pytest.raises(ValueError):
        clock_samples.Tape(short_file(), iq=True)
