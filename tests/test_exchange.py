"""Checks made while only the source radar data were present."""

import json
import math
from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from closure.exchange import Window, combine, directional_gain, echo_proxy, evaluate
from experiments import radars


def series(values, hour=14):
    return {
        t: Window(t, 0.5, 20 - 0.1 * i, v, None, None)
        for i, v in enumerate(values)
        if (t := datetime(2016, 1, 2 * i + 1, hour))
    }


def test_coordinate_convention_and_persistent_bearings():
    assert directional_gain(0, 90, 0, 90) == pytest.approx(1)
    assert directional_gain(0, 90, 90, 0) == pytest.approx(-1)
    assert directional_gain(3, 3, 20, 295) == 0
    assert directional_gain(359, 1, 358, 2) > 0
    assert directional_gain(180, 0, 180, 0) == pytest.approx(2)
    a = series([0.12, 0.1, 0.1])
    for i, t in enumerate(a):
        a[t] = replace(a[t], period=36 if i < 2 else 50, azimuth=170)
    r = evaluate(a, a)
    assert r["direction_concordance"] == 0.5
    assert r["direction_ties"] == r["period_ties"] * 3 == 3
    assert r["direction_cosine_gain"] == 0
    assert r["period_concordance"] == pytest.approx(2.5 / 3)


def test_order_signs_and_actual_window_gap():
    source = series([1, 2, 3, 4])
    later = series([104, 113, 115, 116], 18)
    assert evaluate(source, later)["pairs"] == 0
    d = evaluate(source, later, lead=4)
    assert d["pairs"] == 6 and d["concordance"] == 1
    assert d["coverage"] == 0.5 and d["strength"] == 0
    assert d["mode_windows"] == 0 and d["period_concordance"] is None
    assert evaluate(source, series([10, 9, 3, 1]))["concordance"] == 0
    assert evaluate(source, series([3, 3, 3, 3]))["concordance"] == 0.5
    with pytest.raises(ValueError):
        evaluate(source, later, lead=2)


def test_pair_coverage_and_calendar_are_symmetric():
    d = series([1, 2])
    a, b = d.keys()
    assert evaluate(d, d)["pairs"] == 1
    for days, expected in [(1, 0), (2, 1), (28, 1), (29, 0), (31, 0)]:
        t = a + timedelta(days=days)
        f = {a: d[a], t: replace(d[b], start=t)}
        assert evaluate(f, f)["pairs"] == expected
    for frac, n in [(0.6, 1), (0.60001, 0)]:
        other = {a: d[a], b: replace(d[b], fraction=frac)}
        assert evaluate(d, other)["pairs"] == evaluate(other, d)["pairs"] == n
    t = datetime(2016, 1, 30, 14)
    v = {z: replace(d[a], start=z) for z in [t, t + timedelta(days=2)]}
    assert evaluate(v, v)["pairs"] == 0
    with pytest.raises(ValueError):
        evaluate(d, {a: d[b]})


def test_insufficient_coverage_cannot_pass_and_rivals_can_reverse():
    base = evaluate(series([1, 3, 5]), series([2, 5, 7]))
    win = {
        **base,
        "pairs": 100,
        "paired_days": 30,
        "concordance": 0.55,
        "coverage": 0.48,
        "strength": 0.49,
    }
    assert combine([win] * 5)["criterion"] is None
    assert combine([win] * 6)["criterion"] is True
    assert combine([{**win, "coverage": 0.47}] * 6)["criterion"] is False
    assert combine([{**win, "paired_days": 29}] * 10)["criterion"] is None
    big = {**win, "concordance": 1.0, "pairs": 1000000}
    assert combine([big] + [{**win, "concordance": 0.5}] * 5)["criterion"] is False
    with pytest.raises(ValueError):
        replace(next(iter(series([1]).values())), power=math.nan)


def test_reserved_file_and_method_gates(tmp_path, monkeypatch):
    radars.manifest()
    assert sum(len(list(radars.timeline(y))) for y in radars.WINTERS) == 7252
    assert radars.mode({"sig_001_period_min": "243", "sig_001_azm_deg": "25"}) == ("", "")
    assert radars.mode({"sig_001_period_min": "30", "sig_001_azm_deg": "-1"}) == (
        "30.000000",
        "359.000000",
    )
    with pytest.raises(ValueError, match="acquisition stage"):
        list(radars.file_rows(2012, "wal", "emitters"))
    with pytest.raises(ValueError, match="acquisition stage"):
        list(radars.file_rows(2017, "fhe", "reserved"))
    path = tmp_path / "dummy.json"
    path.write_text(json.dumps({}))
    monkeypatch.setattr(radars, "OUTPUT", path)
    monkeypatch.setattr(radars, "table", lambda _: pytest.fail("target was opened"))
    with pytest.raises(ValueError, match="before opening"):
        radars.score("0" * 64)


def test_selection_bounds_expose_lost_days():
    src = {}
    target = {}
    for month in (11, 12):
        for i in range(1, 31):
            t = datetime(2018, month, i, 16)
            src[t] = Window(t, 0.6, 10, i, None, None)
            target[t] = replace(src[t], power=i if i % 2 else 31 - i)
    complete = evaluate(src, target)
    assert complete["pairs"] == 810 and complete["concordance"] == 0.5
    restricted = evaluate(src, {t: v for t, v in target.items() if t.day % 2})
    assert restricted["pairs"] == 210 and restricted["concordance"] == 1.0
    assert restricted["unknown_pairs"] == 600
    assert restricted["lower"] < complete["concordance"] < restricted["upper"]
    assert restricted["observed_coverage_mismatch"] == 0
    assert restricted["source_pairs"] == 810


def test_nonmonotone_coverage_is_a_real_rival():
    src = {}
    for month in (11, 12):
        for i in range(1, 31):
            t = datetime(2018, month, i, 16)
            f = (0.46 if month == 11 else 0.51) + i / 1000
            src[t] = Window(t, f, 10, (f - 0.5) ** 2, None, None)
    r = evaluate(src, src)
    assert r["concordance"] == r["curvature"] == 1.0
    assert r["coverage"] == r["strength"] == 0.5
    assert combine([r] * 6)["criterion"] is False


def test_nonlinear_control_sees_only_past_days():
    t = datetime(2018, 11, 1, 14)
    inputs = {
        t + timedelta(days=i, hours=h): Window(
            t + timedelta(days=i, hours=h), 0.35 + i / 100, 10 + h, i + h + 1, None, None
        )
        for i in range(30)
        for h in (0, 2, 4, 6)
    }
    proxy = echo_proxy(inputs)
    assert sum(v is None for v in proxy.values()) == 32
    chosen = t + timedelta(days=12, hours=4)
    scrubbed = {
        s: replace(v, power=1e4) if s.date() >= chosen.date() else v for s, v in inputs.items()
    }
    other = echo_proxy(scrubbed)
    assert proxy[chosen] == other[chosen]
    assert proxy[max(proxy)] != other[max(other)]
    assert evaluate(inputs, {}, lead=4)["source_pairs"] == sum(
        1
        for a in inputs
        for b in inputs
        if a.hour == b.hour
        and a.hour in (14, 16)
        and 2 <= (b - a).days <= 28
        and abs(inputs[a].fraction - inputs[b].fraction) < 0.10000001
    )
