import json

import pytest

from closure import cli, fault_cli
from experiments import bridge_faults, data


def test_live_default_and_usage_roundtrip():
    assert fault_cli.EXAMPLE.read_bytes() == bridge_faults.expanded()
    evidence = json.loads((data.EVIDENCE / "bridge-faults.json").read_bytes())["results"]
    raw = fault_cli.EXAMPLE.read_bytes()
    groups = fault_cli.usage(fault_cli.mesh_cli.parse(raw)[0], fault_cli.USAGE.read_bytes())
    assert groups == evidence["report"]["groups"]
    report = fault_cli.analyze(raw, "receiver")
    assert report["family"]["repairs"] == evidence["receiver"]["repairs"]
    assert report["design"]["patterns"]["informative"] == 8


def test_field_rollover_and_malformed_data(tmp_path, capsys):
    p = tmp_path / "pairs.csv"
    p.write_text(
        ",".join(fault_cli.mesh_cli.HEADER) + "\nA,J,K,200,100,0,6,3\nB,J,K,200,100,0,0,1\n"
    )
    link = tmp_path / "uses.csv"
    link.write_text("id,report\nA,r0\nA,r1\nB,r0\nB,r2\n")
    out = tmp_path / "fit.json"
    args = ["faults", str(p), "--unit", "report", "--uses", str(link), "--out", str(out)]
    assert cli.main(args) == 0
    assert cli.main(args) == 0
    assert "Verified" in capsys.readouterr().out
    family = json.loads(out.read_bytes())["family"]
    assert family["minimum"] == 1 and family["number"] == 3
    with pytest.raises(SystemExit):
        cli.main([*args, "--error", "5"])
    with pytest.raises(SystemExit):
        cli.main(["faults", str(p), "--unit", "report"])
    for v in (b"", b"id,report\nA,r0", b"id,report\nA,r0\nA,r0\nB,r1", b"id,report\nC,r1"):
        with pytest.raises(ValueError):
            fault_cli.analyze(p.read_bytes(), "report", v)
    blind = fault_cli.analyze(p.read_bytes(), trusted=["J,K,0,0", "J,K,1,0"])
    assert blind["family"]["blocked"]
    with pytest.raises(ValueError):
        fault_cli.analyze(p.read_bytes(), trusted=["J,L,0,1"])
