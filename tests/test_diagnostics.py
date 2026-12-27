import json
from pathlib import Path

import numpy as np
import pytest
from quartzlab.recording import write_bundle

from closure.cli import main
from closure.diagnostics import fit_response, fringe_packets
from closure.network import Plan

ROOT = Path(__file__).resolve().parents[1]
STATES = ROOT / "examples/response.json"
PLAN = ROOT / "examples/polarization.json"
START = "2027-02-13T14:00:00Z"


def test_calibration_checks_and_response_binding(tmp_path, capsys):
    out = tmp_path / "jones.json"
    assert main(["calibrate", str(STATES), "--max-error", ".03", "--out", str(out)]) == 0
    fit = json.loads(out.read_text())
    j = np.asarray(fit["jones"], complex)
    assert j.shape == (2, 2)
    assert max(fit["check_errors"]) < 1e-10
    states = json.loads(STATES.read_text())
    states["check"]["measured"][1][1] = "0j"
    with pytest.raises(ValueError, match="verification error"):
        fit_response(json.dumps(states).encode(), 0.05)
    states["check"] = states["fit"]
    with pytest.raises(ValueError, match="distinct"):
        fit_response(json.dumps(states).encode(), 0.05)
    wrong = tmp_path / "wrong.json"
    wrong.write_text(json.dumps(dict(fit, carrier_hz=7_850_000)))
    cmd = [
        "node",
        str(PLAN),
        "plus",
        "--sigmf",
        str(tmp_path / "x"),
        "--other",
        str(tmp_path / "y"),
        "--timing-s",
        "0.5",
        "--jones",
        str(wrong),
    ]
    with pytest.raises(SystemExit):
        main(cmd)
    assert "different frequency" in capsys.readouterr().err
    assert len(Plan.load(PLAN).paths) == 2


def test_fringe_cli_file_and_phase_discard(tmp_path):
    curve = 0.4 * np.exp(2j * np.pi * 0.13 * np.arange(200) / 10)
    curve += 0.2 * np.exp(-2j * np.pi * 0.27 * np.arange(200) / 10)
    iq = write_bundle(
        tmp_path / "signal",
        curve,
        10,
        [{"core:sample_start": 0, "core:datetime": START, "core:frequency": 10_000_000}],
        {},
    )
    p = tmp_path / "power.ndjson"
    raw = {"utc": START, "rate_hz": 10, "power": (abs(curve) ** 2).tolist()}
    p.write_text(json.dumps(raw) + "\n")
    for opt, file in (("--power", p), ("--sigmf", iq)):
        dst = tmp_path / opt
        assert main(["fringe", opt, str(file), "--out", str(dst)]) == 0
        f = json.loads(dst.read_text())
        assert f["status"] == "strong" and f["difference_hz"] == pytest.approx(0.4, abs=1e-4)
        assert f["utc"] == START
    with pytest.raises(ValueError, match="overlap"):
        list(fringe_packets(sigmf=None, power=[p.read_text()] * 2))
    for damaged in ([], [-1.0] * 200, [0.3] * 199, [None] * 200):
        with pytest.raises(ValueError):
            list(fringe_packets(sigmf=None, power=[json.dumps(dict(raw, power=damaged))]))
