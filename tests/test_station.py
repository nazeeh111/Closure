import bz2
from pathlib import Path

import pytest

from closure.network import Plan
from closure.station import station_grape

ROOT = Path(__file__).resolve().parents[1]
NODE = "N0000007"


def test_local_station_mapping_and_boundary_gaps(tmp_path):
    plan = Plan.load(ROOT / "examples/grape.json")
    p = tmp_path / "node.bz2"
    head = "#,2022-01-15T00:00:00Z,N0000007,EN91f,G1,WWV10\nUTC,Freq,Vpk\n"
    data = "".join(
        f"2022-01-15T12:{m:02}:{i:02}Z,{10_000_000 + i / 100},0.1\n"
        for m in (1, 3)
        for i in range(60)
    )

    def write(h=head, d=data):
        p.write_bytes(bz2.compress((h + d).encode()))

    write()
    rows = list(station_grape(p, plan, NODE))
    assert [t - plan.start for t, r in rows] == [60, 120, 180]
    assert [r.status for t, r in rows] == ["ok", "gap", "ok"]
    alias = plan.obj
    alias["paths"][NODE]["station"] = "private"
    assert list(station_grape(p, Plan(alias), NODE, source=NODE)) == rows
    assert plan.paths[NODE]["station"] == NODE
    for before, after in [
        ("N0000007", "N0000008"),
        ("EN91f", "EN92h"),
        ("WWV10", "WWV5"),
        ("2022-01-15", "2022-01-14"),
    ]:
        write(head.replace(before, after))
        with pytest.raises(ValueError, match="Grape"):
            list(station_grape(p, plan, NODE))
    write(head.replace("01-15", "01-14"), data.replace("01-15", "01-14"))
    with pytest.raises(ValueError, match="overlap"):
        list(station_grape(p, plan, NODE))


def test_plan_digest_snapshots_source_and_copies():
    original = Plan.load(ROOT / "examples/array.json").obj
    campaign = Plan(original)
    expected = campaign.obj
    original["paths"].clear()
    campaign.obj["paths"].clear()
    assert campaign.obj == expected
    assert campaign.paths == expected["paths"]
    assert campaign.digest == Plan(expected).digest
