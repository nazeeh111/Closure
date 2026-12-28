"""Numerical and field interfaces behind the offline lab."""

import base64
import json
from pathlib import Path

import numpy as np
import pytest

from closure.cli import main
from closure.fragments import clip, report
from closure.network import Plan
from closure.radio import Reading
from closure.station import _check_header, station_grape
from experiments import lab, spectra
from experiments.data import EVIDENCE, digest

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
PL = EX / "neighbors.json"
ID = "N0000024"


def test_puzzle_and_two_custodians(tmp_path, capsys):
    puzzle = EX / "mystery.json"
    assert main(["match", str(puzzle)]) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["input_sha256"]["puzzle"] == digest(puzzle)
    a = got["independent"][0]
    assert a["minute_of_hour"] == 15
    assert a["scores"] == [0.21158671, 0.72314531, 0.26447995, -0.13877812]
    assert a["shape_margin"]["rival"] == 2
    doc = json.loads(puzzle.read_text())
    ref = tmp_path / "ref.json"
    q = tmp_path / "q.json"
    ref.write_text(json.dumps({"reference": doc["reference"]}))
    q.write_text(json.dumps({"queries": doc["queries"]}))
    path = tmp_path / "issue.json"
    args = ["match", str(ref), "--query", str(q), "--out", str(path)]
    assert main(args) == 0
    r = json.loads(path.read_text())
    assert r["independent"] == got["independent"]
    assert r["input_sha256"] == {"reference": digest(ref), "query": digest(q)}
    with pytest.raises(SystemExit):
        main(args)
    assert json.loads(path.read_text()) == r
    with pytest.raises(ValueError):
        report(q, ref)


def test_indeterminate_margin_and_missing_values(tmp_path):
    doc = json.loads((EX / "mystery.json").read_text())
    x = tmp_path / "p.json"
    doc["reference"][2][8] = None
    x.write_text(json.dumps(doc))
    row = report(x)["independent"][0]
    assert row["shared_bins"] == [90, 90, 89, 90]
    assert row["shape_margin"] is None
    doc["queries"][0][0:19] = [None] * 19
    x.write_text(json.dumps(doc))
    row = report(x)["independent"][0]
    assert row["choice"] is row["minute_of_hour"] is row["shape_margin"] is None


def test_packet_roundtrip_boundaries_out_of_order_and_conflicts(tmp_path):
    plan = Plan.load(PL)
    observation = Reading(0.1, 0.01, "ok")
    a = plan.packet(ID, plan.start, observation, 1)
    b = plan.packet(ID, plan.start + 890, observation, 1.1)
    c = plan.packet(ID, plan.start + 900, observation, 0.5)
    f = tmp_path / "node.ndjson"
    f.write_text("".join(json.dumps(v) + "\n" for v in [c, a, b, a]))
    out = tmp_path / "redacted.json"
    args = [
        "fragment",
        str(PL),
        ID,
        str(f),
        "--start",
        a["utc"],
        "--role",
        "query",
        "--out",
        str(out),
    ]
    assert main(args) == 0
    expected = {"queries": [[0.1] + [None] * 89]}
    assert json.loads(out.read_text()) == expected
    for role, rows, t in [
        ("query", [a, {**a, "hz": 0.2}], 0),
        ("reference", [a], 900),
        ("query", [c], 0),
        ("query", [a], 10),
        ("query", [a, {**a, "path": "N0000035"}], 0),
        ("query", [{**a, "plan": "other"}], 0),
    ]:
        with pytest.raises(ValueError):
            clip(plan, ID, rows, start=plan.start + t, role=role)


@pytest.mark.parametrize(
    ("tag", "carrier", "beacon"),
    [("WWV2p5", 2500000, "WWV"), ("CHU14", 14670000, "CHU"), ("CHU7", 7850000, "CHU")],
)
def test_verified_receiver_header_shorthands(tag, carrier, beacon):
    path = {"grid": "JO33kg", "carrier_hz": carrier, "beacon": beacon}
    row = ["#", "2022-01-15T00:00:00Z", ID, "JO33kg", "G1", tag]
    assert _check_header(row, path, ID) > 0
    with pytest.raises(ValueError):
        _check_header(row, {**path, "carrier_hz": 10000000}, ID)
    with pytest.raises(ValueError):
        _check_header(row[:-1] + [tag + "0"], path, ID)


def test_failed_node_first_frame_does_not_leave_a_file(tmp_path):
    f, out = tmp_path / "grape.csv", tmp_path / "packets.ndjson"
    f.write_text(
        "#,2022-01-15T00:00:00Z,N0000024,JO33kg,G1,CHU14\nUTC,Freq,Vpk\n"
        "2022-01-15T16:00:00Z,14000000,0.1\n"
    )
    args = ["node", str(PL), ID, "--grape", str(f), "--timing-s", "1", "--out", str(out)]
    with pytest.raises(SystemExit):
        main(args)
    assert not out.exists()


def test_spectrum_resolves_sign_and_preserves_exact_gaps():
    tone = np.exp(2j * np.pi * 0.75 * np.arange(600) / 10)
    a = np.tile(tone, (1440, 1))
    a[6] = np.nan
    image = spectra.slice_db(a)
    assert image.shape == (4320, 121)
    assert np.isnan(image[18:21]).all()
    assert np.argmax(image[0]) == 75
    assert abs(image[0, 75]) < 1e-6
    assert np.isfinite(image[17]).all() and np.isfinite(image[21]).all()


def test_lab_is_offline_and_derived_from_receipts():
    text = lab.render()
    assert text == (ROOT / "docs/lab.html").read_text()
    assert "default-src &#39;" not in text
    assert "default-src 'none'" in text and "SIL OPEN FONT LICENSE" in text
    assert "<script src" not in text and "fetch(" not in text
    contents = text.split('id="record">')[1].split("</script>")[0]
    p = json.loads(contents)
    assert len(p["network"]["sets"]) == 231 and len(p["network"]["worlds"]) == 16
    for band in ["single", "multiband"]:
        assert len(base64.b64decode(p["clock"][band], validate=True)) == 4320 * 121
    d = p["route"]["netherlands"]["doppler"]
    assert json.loads((EX / "mystery.json").read_text()) == {
        "reference": d["ref"]["observed"][64:68],
        "queries": [d["target"]["observed"][65]],
    }
    assert len(p["route"]["ohio"]["alert_rows"]) == 44
    assert "AGS-2426201" in p["credit"]
    assert len(base64.b64decode(p["clips"]["deficit"], validate=True)) == 11512 * 60
    assert len(base64.b64decode(p["clips"]["records"], validate=True)) == 11512 * 30
    assert p["clips"]["step_db"] == 0.2
    for name, count in [("kansas", 3104), ("oregon", 2257), ("virginia", 600)]:
        assert sum(len(w["pairs"]) for w in p["radar"][name]["0"]["years"]) == count
    original = EVIDENCE / "neighbor-forecast.json"
    assert digest(original) == (EVIDENCE / "neighbor.sha256").read_text().split()[0]
    for file, sha in json.loads(original.read_text())["rules"].items():
        assert digest(ROOT / file) == sha


def test_conflicts_remove_only_the_affected_epoch(tmp_path):
    plan = Plan.load(PL)
    raw = tmp_path / "grape.csv"
    lines = ["#,2022-01-15T00:00:00Z,N0000024,JO33kg,G1,CHU14", "UTC,Freq,Vpk"]
    for i in range(30):
        lines.append(f"2022-01-15T16:00:{i:02}Z,{14670000 + i * 0.012},0.01")
        if i == 11:
            lines.append("2022-01-15T16:00:11Z,14670000.9,0.01")
    raw.write_text("\n".join(lines))
    with pytest.raises(ValueError, match="conflicting"):
        list(station_grape(raw, plan, ID))
    with pytest.warns(RuntimeWarning, match="Withholding 1 complete"):
        result = list(station_grape(raw, plan, ID, mask_conflicts=True))
    assert [r.status for _, r in result] == ["ok", "gap", "ok"]
    assert result[1][1].hz is None
    assert [t - plan.start for t, _ in result] == [0, 10, 20]


def test_exported_timelines_include_misses():
    import csv
    from io import StringIO

    from experiments.tables import tables

    files = dict(tables())

    def rows(name):
        return list(csv.DictReader(StringIO(files[name].decode())))

    quarters = rows("quarters.csv")
    assert len(quarters) == 192
    assert sum(int(v["hit"]) for v in quarters) == 69
    forecasts = rows("peak-forecasts.csv")
    assert len(forecasts) == 88
    assert sum(int(v["hit"]) for v in forecasts) == 15
    assert sum(int(v["midpoint_hit"]) for v in forecasts) == 22
