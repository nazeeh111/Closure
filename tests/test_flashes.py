"""Trigger chronology, missing-data gates, false controls and independent satellite timing."""

from __future__ import annotations

import numpy as np
import pytest

from closure import flash
from experiments import flash_inputs as inputs
from experiments import flashes as exp


def scenario(origin=925):
    tracks = {
        k: flash.Track(np.zeros(1440), np.zeros(1440)) for k in (*inputs.DEV, *inputs.RESERVED)
    }
    for k in (*flash.SOURCES, *inputs.REGION, 35):
        tr = tracks[k]
        tr.hz[origin : origin + 4] = [0.20, 0.95, 2.1, 0.88]
        tr.db[origin + 6 : origin + 16] = -12
    sat = np.full(1440, 2e-6)
    sat[origin + 2 : origin + 7] = np.linspace(0.0001, 0.00014, 5)
    return tracks, {"xrsb": sat, "xrsa": sat.copy()}


def test_innovations_cancel_affine_drift_and_respect_gaps():
    v = np.arange(1440) * 0.012 - 889
    assert not flash.innovations(v)[12:].any()
    v[920] = np.nan
    q = flash.innovations(v)
    assert np.isnan(q[920])
    assert q[925] == pytest.approx(0)
    v[921] = np.nan
    assert np.isnan(flash.innovations(v)[925])


def test_causality_of_each_public_message(monkeypatch):
    tracks, _ = scenario()
    alerts = flash.alarms(tracks)
    assert alerts[0]["issue"] == 926 and alerts[0]["stage"] == "watch"
    assert alerts[1]["issue"] == 927 and alerts[1]["stage"] == "confirmation"
    for stop in (0, 779, 925, 926, 927, 930, 940, 1102):
        cutoff = {k: flash.Track(x.hz[:stop], x.db[:stop]) for k, x in tracks.items()}
        assert flash.alarms(cutoff) == [a for a in alerts if a["issue"] <= stop]
    tracks[4].hz[:] = 0
    assert flash.alarms(tracks) == []
    monkeypatch.setattr(inputs.data, "check", lambda *_: pytest.fail("withheld data accessed"))
    with pytest.raises(ValueError, match="withheld"):
        inputs.radio(9, "training")
    with pytest.raises(ValueError, match="withheld"):
        inputs.source("satellite", "layout")
    with pytest.raises(ValueError, match="receipt"):
        exp.verify(None)


def test_association_distinct_from_forward_hit_and_missing_is_unknown():
    tracks, _ = scenario()
    t = 925
    f = tracks[7]
    assert flash.score_window(f, t)["joint"]
    assert flash.score_window(f, t)["after_guard"]
    f.hz[t + 1] = 3.2
    r = flash.score_window(f, t)
    assert r["joint"] and not r["after_guard"]
    f.hz[t + 4] = np.nan
    r = flash.score_window(f, t)
    assert r["prompt"] is None and r["joint"] is None and r["faded"]
    f.db[t + 7 : t + 10] = np.nan
    assert flash.score_window(f, t)["faded"] is None
    assert exp.counts([{"v": x} for x in (True, False, None)], "v") == {
        "hits": 1,
        "n": 3,
        "unknown": 1,
    }


def test_joint_rule_controls_xrs_and_shifted_missing_counts():
    tr, sat = scenario()
    r = {"stages": flash.alarms(tr)}
    q = exp.compare(tr, sat, r)
    assert q["decisions"]["joint"]
    assert q["decisions"]["future_fade"]
    assert q["satellite"]["xrsb"]["change_time"] == "2021-10-28T15:27:00Z"
    assert q["regional_same"]["joint"]["hits"] == 6
    assert q["travel_models"]["midpoint"]["excluded_at_60s"]
    assert q["travel_models"]["variable"]["error_s"] == 0
    for k in inputs.REGION:
        tr[k].hz[925 + 60] = np.nan
    q = exp.compare(tr, sat, r)
    assert q["control_upper"]["joint"] == 6
    assert not q["decisions"]["joint"]
    sat["xrsb"][:100] = np.nan
    assert not exp.xray(sat["xrsb"], 927.5)["supported"]
    assert not exp.quiet_enough(sat["xrsb"], 925)
    assert exp.quiet_enough(sat["xrsb"], 760)


def test_negative_and_high_noise_cases_and_amplitude_units():
    tr, sat = scenario()
    f = tr[7]
    a = flash.score_window(f, 925)
    b = flash.score_window(flash.Track(f.hz - 22, f.db + 50), 925)
    for k in ("peak_minute", "peak_rise_hz", "loss_db", "joint", "after_guard"):
        assert a[k] == b[k]
    sat["xrsb"] = np.roll(sat["xrsb"], 10)
    assert not exp.xray(sat["xrsb"], 927.5)["passes"]
    assert not exp.xray(np.ones(1440), 927.5)["passes"]
    assert len(exp.traces(tr, sat).splitlines()) == 1441
    x = flash.innovations(np.full(500, np.nan))
    assert np.isnan(x).all()


def test_header_shorthand_does_not_mask_a_different_station():
    header = ["#", "date", "N00009", "fn20g", "receiver", "WWV10"]
    assert inputs.header_matches(header, 9, "FN20ge", "WWV10")
    assert not inputs.header_matches(header, 10, "FN20ge", "WWV10")
    assert not inputs.header_matches(header, 9, "FN20mg", "WWV10")
    assert not inputs.header_matches(header, 9, "FN20ge", "WWV5")
    assert inputs.header_matches(
        ["#", "date", "N0035", "JO33", "C1", "CHU14.67"], 35, "JO33lg", "CHU14"
    )


def test_late_control_must_have_opportunity_and_local_unknown():
    tracks, sat = scenario()
    stages = flash.alarms(tracks)
    for k in inputs.REGION:
        tracks[k].hz[930:932] = np.nan
    tracks[13].hz[:] = np.nan
    tracks[13].db[:] = np.nan
    report = exp.compare(tracks, sat, {"stages": stages})
    q = report["guarded_watches"]
    assert q["unknown"] == 6 and q["later_rule_upper"] == 6
    assert not q["passes"] and q["hits"] == 0
    assert report["decisions"]["near_transmitter"] is None
    tracks[13].db[:] = tracks[7].db
    assert exp.compare(tracks, sat, {"stages": stages})["decisions"]["near_transmitter"] is False


def test_half_tick_differences_on_both_thresholds():
    f = np.zeros(1440)
    f[920:925] = 1e-7
    f[927] = 0.5
    level = np.zeros(1440)
    level[920:925] = -1e-7
    level[932:941] = -8
    y = flash.score_window(flash.Track(f, level), 925)
    assert y["peak_rise_hz"] == 0.49999995
    assert y["loss_db"] == 7.99999995
    assert not y["strong"] and not y["faded"]


def test_680_seconds_have_an_explicit_traveling_explanation():
    from closure.geometry import slowness

    grids = [inputs.grid(k) for k in (7, *inputs.REGION)]
    full = flash.positions(grids) @ slowness(156.4884, 100)
    assert np.max(0.25 * full) < 1614.5
    assert np.min(0.75 * full) > 2294.5
    times = np.array([0, 3, 5, 86, 678, 680, 41])
    frac = (times + 1614.5) / full
    assert np.all((0.25 < frac) & (frac < 0.75))
    np.testing.assert_allclose(-1614.5 + frac * full, times, atol=1e-8)
