"""Consequential cases from the independent field review."""

import os
from pathlib import Path

import pytest

from closure.demo import example, simulate
from closure.network import Plan, collect
from closure.pair import read_pair
from closure.prospective import issue
from closure.recordings import separate
from closure.station import station_grape

KEYS = ["quarry-WWV", "quarry-CHU", "flint-WWV", "flint-CHU"]


def test_physical_file_identity_and_copy(tmp_path):
    bundle = tmp_path / "iq"
    bundle.mkdir()
    data = bundle / "signal.sigmf-data"
    data.write_bytes(b"distinctive" * 40)
    alias = tmp_path / "alias.sigmf-data"
    os.link(data, alias)
    other = tmp_path / "other.sigmf-data"
    other.write_bytes(data.read_bytes())
    for name in (data.with_suffix(".sigmf-meta"), alias, other):
        with pytest.raises(ValueError, match="separate"):
            read_pair(bundle, name)
    other.write_bytes(b"x" * data.stat().st_size)
    separate(data, other)


def test_second_conflicts_and_exact_retries(tmp_path):
    p = Plan.load(Path(__file__).resolve().parents[1] / "examples/grape.json")
    csv = tmp_path / "freq.csv"
    for values in ((0.1, -0.1), (-0.1, 0.1), (0.1, 0.1)):
        text = "UTC,Freq,Vpk\n" + "".join(
            f"2022-01-15T12:00:{i:02d}Z,{1e7 + d + i / 10000},1\n"
            for i in range(60)
            for d in values
        )
        csv.write_text(text)
        rows = station_grape(csv, p, "N0000007")
        if values[0] != values[1]:
            with pytest.raises(ValueError, match="conflicting"):
                next(rows)
        else:
            [(t, r)] = list(rows)
            assert t == p.start and r.hz == pytest.approx(0.10295)


def plan():
    o = example().obj
    o["epochs"] = 216
    o["search"] = {
        "period_min": [48],
        "speed_m_s": [450, 600],
        "azimuth_deg": [135, 150, 165, 180, 195],
        "height_km": [260],
        "hops": [1],
    }
    return o


def test_close_geometry_conflict_and_clear_case(tmp_path):
    p = Plan(plan())
    rows = list(simulate(p, random_walk=2, drop=0, outage=False, split=0))
    for scale in (0.01, 1):
        db = tmp_path / str(scale)
        collect(db, p, (dict(r, hz=r["hz"] * scale) for r in rows))
        result = issue(p, db, KEYS, p.start + 144 * 60, 5, 60)
        if scale == 1:
            assert result["decision"] == "issue"
            assert result["near_fits"] == 1
        else:
            assert result["decision"] == "abstain"
            assert result["near_fits"] >= 2
            assert result["crest_epoch"] is None
            conflict = result["conflict"]
            assert conflict["increase"] < 6
            assert abs(conflict["best_epoch"] - conflict["other_epoch"]) > 5


def test_overlap_across_resolutions_and_explicit_alias(tmp_path):
    o = plan()
    for name in KEYS[:2]:
        path = o["paths"][name]
        o["paths"]["repeat" + name] = dict(path, station="repeat", grid="FN21mm")
        o["paths"]["relocated" + name] = dict(path, station="relocated", grid="EM12")
    p = Plan(o)
    db = tmp_path / "campaign"
    rows = list(simulate(p, random_walk=2, drop=0, outage=False, split=0))
    collect(db, p, rows)
    doc = issue(p, db, KEYS, p.start + 144 * 60, 5, 60, aliases=["relocated"])
    assert doc["excluded_stations"] == ["quarry", "relocated", "repeat"]
    assert doc["prefix_packets"] == 1152
    with pytest.raises(ValueError, match="overlaps"):
        issue(p, db, KEYS, p.start + 144 * 60, 5, 60, aliases=["flint"])
    with pytest.raises(ValueError, match="spatially"):
        issue(p, db, KEYS[:2] + ["repeat" + k for k in KEYS[:2]], p.start + 144 * 60, 5, 60)
