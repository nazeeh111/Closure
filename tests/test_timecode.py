import itertools
import wave
from datetime import UTC, datetime, timedelta
from random import Random

import numpy as np
import pytest

from closure import broadcast, time_window, timecode
from closure.cli import main

T = datetime(2026, 9, 7, 1, 3, tzinfo=UTC)
FADED = "011011?0000?00000??001010010100"


def test_calendar_day_and_hour_carry_unknowns_and_single_error():
    t = datetime(2024, 12, 31, 23, 59, tzinfo=UTC)
    a, b, c = [timecode.word(t + timedelta(minutes=i)) for i in range(3)]
    assert timecode.candidates([a, b, c])["labels"] == ["2024-12-31T23:59Z"]
    f = a[:3] + str(1 - int(a[3])) + a[4:]
    assert timecode.candidates([f, b, c], errors=1)["labels"] == ["2024-12-31T23:59Z"]
    assert timecode.candidates([f, b, c])["status"] == "conflict"
    assert timecode.candidates(["?" * 31])["count"] == 52596000
    assert timecode.candidates(["?" * 31, b])["labels"] == ["2024-12-31T23:59Z"]
    # February 29 of an actual leap year and day 366, outside and inside a leap year.
    for stamp in ["2000-01-01T00:00Z", "2099-12-31T23:59Z", "2024-02-29T03:05Z"]:
        assert timecode.candidates([timecode.word(datetime.fromisoformat(stamp))])["labels"] == [
            stamp
        ]
    impossible = timecode.word(datetime(2024, 12, 31, tzinfo=UTC))
    assert timecode.candidates(["1010" + impossible[4:]])["status"] == "conflict"


def test_followup_plans_for_partial_timestamp():
    c = timecode.candidates([FADED])
    assert c["count"] == 16 and c["count_at_one_error"] == 376
    assert T.strftime("%Y-%m-%dT%H:%MZ") in c["labels"]
    assert c["next"]["minimum_seconds"] == [12, 20, 30, 31]
    for fade, e, minutes, length in [
        (5, 1, 3, None),
        (5, 1, 4, 192),
        (5, 0, 4, 77),
        (0, 1, 4, 132),
        (0, 0, 4, 17),
        (0, 0, 1, 19),
    ]:
        d = time_window.design(c["labels"], minutes=minutes, fade=fade, errors=e)
        assert (d["clip"] and d["clip"]["seconds"]) == length


def test_exhaustive_edges_of_bursts():
    rng = Random(102781)
    for n in range(1, 24):
        slots = sorted(rng.sample(range(50), n))
        for required, fade in itertools.product([1, 3, 5], [0, 1, 4, 19, 43]):
            for pos in range(n + 1):
                value, _ = time_window._before(slots, pos, required, fade)
                possible = []
                for b in range(51):
                    kept = [s for s in slots[pos:] if not b <= s < b + fade]
                    if len(kept) < required:
                        possible = []
                        break
                    possible.append(kept[required - 1])
                assert value == max(possible, default=None)


def test_random_calendar_plans_against_alternate_certificate_checker():
    from experiments.clock_check import verify_clip

    rng = Random(361)
    for _ in range(22):
        origin = datetime(2024, 12, 31, 23, 58, tzinfo=UTC)
        moments = [
            origin + timedelta(minutes=k) for k in rng.sample(range(-4, 7), rng.randint(2, 7))
        ]
        labels = [t.strftime("%Y-%m-%dT%H:%MZ") for t in moments]
        d = time_window.design(
            labels, minutes=rng.randint(1, 4), fade=rng.randint(0, 28), errors=rng.randint(0, 1)
        )
        verify_clip(moments, d)


def make_signal(t, *, rate=1000, count=1, lead_ms=0, noise=0.04):
    n = int(rate * (60 * count + lead_ms / 1000))
    clock = np.arange(n) / rate - lead_ms / 1000
    out = np.zeros(n)
    for m in range(count):
        bits = dict(zip(timecode.SECONDS, timecode.word(t + timedelta(minutes=m)), strict=True))
        for k in range(1, 60):
            width = 0.8 if k % 10 == 9 else 0.5 if bits.get(k) == "1" else 0.2
            start = lead_ms / 1000 + m * 60 + k
            out[round((start + 0.03) * rate) : round((start + width) * rate)] = 1
    return (
        out * np.cos(2 * np.pi * 100 * clock + 0.3)
        + np.random.default_rng(36).normal(size=n) * noise
    )


@pytest.mark.parametrize(
    "rate,lead", [(1000, 0), (800, 130), (8000, 44), (44100, 1375), (11025, 730)]
)
def test_phase_from_an_unlabeled_cut(rate, lead):
    x = make_signal(T, rate=rate, lead_ms=lead)
    r = broadcast.inspect(x, rate)
    assert r["status"] == "unique"
    assert r["calendar"]["labels"] == ["2026-09-07T01:03Z"]
    assert abs(r["frames"][0]["start_ms"] - lead) <= 8


def test_full_missing_intervening_frame_and_noise_controls():
    y = make_signal(T, count=3)
    y[60000:120000] = 0.0
    result = broadcast.inspect(y, 1000)
    assert len(result["frames"]) == 2
    assert result["calendar"]["labels"] == ["2026-09-07T01:03Z"]
    assert result["calendar"]["erasures"] == 31
    for bad in [
        np.zeros(60000),
        np.cos(2 * np.pi * 100 * np.arange(60000) / 1000),
        np.random.default_rng(3).normal(size=60000),
    ]:
        assert broadcast.inspect(bad, 1000)["status"] == "no_frame"


def test_cli_never_uses_filename_for_label(tmp_path, capsys):
    path = tmp_path / "2024-01-01T11-14.wav"
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 1000, 0, "NONE", "no compression"))
        out.writeframes(np.rint(5000 * make_signal(T)).astype("<i2").tobytes())
    output = tmp_path / "report.json"
    main(["clock", "--wav", str(path), "--out", str(output)])
    assert "2026-09-07T01:03Z" in capsys.readouterr().out
    buf = output.read_bytes()
    with pytest.raises(SystemExit):
        main(["clock", "--word", FADED, "--out", str(output)])
    assert output.read_bytes() == buf
    main(["clock", "--word", FADED, "--fade", "5", "--wrong", "1"])
    assert "192 seconds" in capsys.readouterr().out


def test_invalid_audio_and_word():
    for x in ["1", "0" * 30 + "x", [], [None], []]:
        with pytest.raises(ValueError):
            timecode.candidates(x)
    with pytest.raises(ValueError):
        timecode.candidates([FADED], errors=-1)
    with pytest.raises(ValueError):
        time_window.design(["bad", "time"])
    for x in [np.zeros(200), np.zeros((60000, 2)), np.full(60000, np.inf)]:
        with pytest.raises(ValueError):
            broadcast.inspect(x, 1000)
