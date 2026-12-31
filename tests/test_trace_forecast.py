"""Independent enumeration of short sign words and adversarial time/range inputs."""

from __future__ import annotations

import itertools
from datetime import UTC, date, datetime, timedelta

import pytest

from closure import ionogram as io
from closure import trace_forecast as tf
from closure import trace_sign as ts


def _score(word):
    # Pair differences implement minus covariance, independently of the integer weights.
    c = sum((i - j) * (word[j] - word[i]) for i, j in itertools.combinations(word, 2))
    return ts.sign(c) if c else ts.sign(-sum(word.values()))


def _flips(keys, n):
    for count in range(n + 1):
        yield from itertools.combinations(keys, count)


def _bounds(frequencies, given, wrong):
    rest = list(set(frequencies) - set(given))
    for fill in itertools.product([-1, 1], repeat=len(rest)):
        for flipped in _flips(given, wrong):
            assignments = dict(zip(rest, fill, strict=True))
            assignments.update({k: -v if k in flipped else v for k, v in given.items()})
            yield _score(assignments)


@pytest.mark.parametrize("freq", [(1, 2, 4, 7), (2, 6, 7, 10, 16), (3, 5, 8, 11)])
def test_all_sparse_certificates(freq):
    for signs in itertools.product((-1, 1), repeat=len(freq)):
        word = dict(zip(freq, signs, strict=True))
        r = ts.inspect_word(word)
        assert r["direction"] == _score(word)
        if not r["direction"]:
            continue
        for b in (0, 1, 2):
            selected = ts.certificate(word, r["direction"], b)
            expected = None
            for n in range(len(freq) + 1):
                if any(
                    all(v == r["direction"] for v in _bounds(freq, {k: word[k] for k in sub}, b))
                    for sub in itertools.combinations(freq, n)
                ):
                    expected = n
                    break
            assert (len(selected) if selected is not None else None) == expected
            if selected is not None:
                chosen = {k: word[k] for k in selected}
                assert ts.verify_selection(freq, chosen, b)["direction"] == r["direction"]
                assert set(_bounds(freq, chosen, b)) == {r["direction"]}


def test_sign_repair_count_and_partial_information():
    f = (1000000, 2500000, 3000000, 6000000, 8700000)
    word = dict(zip(f, [1, 1, 1, -1, -1], strict=True))
    q = ts.inspect_word(word)
    assert q["direction"] == 1 and q["vote"] == -1
    for b in range(4):
        found = ts.verify_selection(f, word, b)["direction"]
        assert (found != 0) == (b < q["changes"])
    assert ts.verify_selection(f, {})["next_hz"] == 8700000
    with pytest.raises(ValueError):
        ts.verify_selection(f, {22: 1})
    with pytest.raises(ValueError):
        ts.inspect_word({10: 0})


def sample(ranges="210.123 211.123 215.25", doppler="1.5625 -1.5625 99.0"):
    return f"""<SAORecordList><SAORecord FormatVersion="5.0" Source="Ionosonde" URSICode="ZZ099" StartTimeUTC="2025-09-02 -245 00:07:30.000">
        <TraceList><Trace Num="3" Layer="F2" Type="standard" Polarization="O">
        <FrequencyList Units="MHz">3.125 3.150 3.175</FrequencyList>
        <RangeList Units="km">{ranges}</RangeList>
        <TraceValueList Name="Amplitude" Units="dB">80 85 81</TraceValueList>
        <TraceValueList Name="DopplerShift" Units="Hz">{doppler}</TraceValueList>
        </Trace></TraceList></SAORecord></SAORecordList>""".encode()


def test_reader_keeps_outcome_separate():
    key = datetime(2025, 9, 2, 0, 7, 30, tzinfo=UTC)
    assert io.read(sample(ranges="hidden"), "signs") == ("ZZ099", {key: {3125000: 1, 3150000: -1}})
    assert io.read(sample(doppler="hidden"), "ranges")[1][key] == {
        3125000: 210123000,
        3150000: 211123000,
        3175000: 215250000,
    }
    assert (
        io.read(sample().replace(b'Polarization="O"', b'Polarization="X"'), "signs")[1][key] == {}
    )
    for corrupt in (
        b"<!DOCTYPE xml>" + sample(),
        sample().replace(b"-245", b"-246"),
        sample().replace(b"MHz", b"Hz"),
        sample().replace(b"3.150", b"3.125"),
    ):
        with pytest.raises(ValueError):
            io.read(corrupt, "signs")


def test_earlier_tie_no_quality_choice_and_exact_intersection():
    d = datetime(2025, 9, 2, tzinfo=UTC)
    record = {d + timedelta(seconds=k): v for k, v in [(130, {}), (-130, {1: 2}), (1081, {5: 4})]}
    assert tf.grid(record, d.date(), 1) == {0: (d - timedelta(seconds=130), {1: 2})}
    a = {1000000 + 40000 * k: k for k in range(16)}
    b = {f: 2 * x for f, x in a.items()}
    assert tf.change(a, b) == 15
    b.pop(min(b))
    assert tf.change(a, b) is None
    assert tf._peak([1, -1, 0]) is None
    assert tf._peak([2, -1, None]) is None
    assert tf._peak([2, 0, -3]) == 2


def test_unknown_station_roll_forward_and_missing_day():
    d = date(2025, 9, 2)
    base = datetime(2025, 9, 2, tzinfo=UTC)
    signs, ranges = {}, {}
    for j in range(2 * 96):
        t = base + timedelta(seconds=900 * j)
        g = 1 if j % 2 == 0 else -1
        signs[t] = {2500000 + 50000 * k: g if k < 10 else -g for k in range(20)}
        ranges[t] = {f: 200000000 + int(j % 2) * 1000000 for f in signs[t]}
    decisions = tf.issue(signs, d, 4)
    results = tf.score_local(decisions, ranges, d, 4)
    assert results["issued"] == results["paired"]["n"] == results["paired"]["hits"] == 190
    # Wrapping across 95 transitions can make a perfect alternation
    # look successful against rotations alone. Reversal must defeat it.
    assert results["shift_hits"] == [166, 174, 182, 182, 174, 166]
    assert results["history_half"] == 378 and results["last_half"] == 2
    assert not results["pass"]
    assert results["scheduled"] == 380 and results["days"][-1]["n"] == 0
    arrivals = tf.arrivals(ranges, d, 4)
    assert len(arrivals) == 48 and all(v["choice"] is None for v in arrivals)


def test_remote_arrival_uses_earlier_data_only():
    source, target = {}, {}
    start = datetime(2025, 9, 2, tzinfo=UTC)
    for j in range(48):
        for channel, lead, offset in ((source, 0, 180), (target, 4, -180)):
            for h in range(4):
                v = 10000 * int(h > j % 3)
                t = start + timedelta(seconds=(8 * j + lead + h) * 900 + offset)
                channel[t] = {2000000 + 50000 * k: 200000000 + v for k in range(16)}
    out = tf.score_arrivals(tf.arrivals(source, start.date(), 4), target, start.date(), 4)
    assert out["minimum_guard_s"] == 540
    assert out["timing_and_sign"] == 48
    assert out["fixed_bins"] == [16] * 3 and out["pass"]
