import hashlib
import json
from pathlib import Path

import pytest

from closure import cli, mix_cli


def do(*args):
    return cli.main(["mix", *map(str, args)])


def test_real_counts_and_split_reveal(capsys, tmp_path, monkeypatch):
    where = Path(__file__).resolve().parents[1] / "examples/profiles"
    p = where / "first-two.csv"
    result = tmp_path / "prediction.json"
    assert do(p, "--total", 15800, "--predict", result) == 0
    raw = result.read_bytes()
    h = hashlib.sha256(raw).hexdigest()
    assert "Measure middle" in capsys.readouterr().out
    assert do(p, "--total", 15800, "--predict", result) == 0
    answer = tmp_path / "answer.json"
    target = where / "middle.txt"
    assert do(p, "--reveal", result, "--reading", target, "--sha256", h, "--out", answer) == 0
    check = json.loads(answer.read_bytes())
    assert check["count"] == 6341 and not check["fit"]["feasible"]
    assert do(where / "all-three.csv") == 0
    assert "7.273305%" in capsys.readouterr().out
    original = mix_cli._read

    def guard(path, n):
        assert path != target
        return original(path, n)

    monkeypatch.setattr(mix_cli, "_read", guard)
    with pytest.raises(SystemExit):
        do(p, "--reveal", result, "--reading", target, "--sha256", "a" * 64)
    for extra in (("--percent", "2"), ("--known", ""), ("--sha256", "")):
        with pytest.raises(SystemExit):
            do(p, "--reveal", result, "--reading", target, *extra)
    for corrupt in (
        {},
        {"plan": None},
        {"plan": {"read": []}},
        {"plan": {"read": {}}, "tolerance": [1, 2]},
    ):
        result.write_text(json.dumps(corrupt))
        with pytest.raises(SystemExit):
            do(p, "--reveal", result, "--reading", target)
    plan = json.loads(raw)
    plan["plan"]["recommended"] = ["near"]
    result.write_text(json.dumps(plan))
    with pytest.raises(SystemExit):
        do(p, "--reveal", result, "--reading", target)


def test_checked_inputs_and_bundled_examples(tmp_path, capsys):
    assert do("--bands", 4) == 0
    assert "3.252123%" in capsys.readouterr().out
    assert do("--day", "2021-11-03", "--side", "A") == 0
    assert "2.067684%" in capsys.readouterr().out
    p = tmp_path / "partial.csv"
    p.write_text("near,middle,far,unknown\n1,2,3,5\n10,20,30,40\n")
    assert do(p, "--losses") == 0
    assert do(p, "--total", 33, "--known", "near=12") == 0
    for args in [
        (p, "--total", 0),
        (p, "--day", "2021-11-03"),
        ("--percent", "NaN"),
        ("--percent", "-2"),
        (p, "--known", "near=2"),
        ("--total", 5, "--bands", 5),
    ]:
        with pytest.raises(SystemExit):
            do(*args)
    for raw in (
        b"",
        b"A,B\n1,2",
        b"near,middle,far\n1,-2,4",
        b"near,middle,far\n0,0,0",
        b"near,middle,far\n,,,",
    ):
        with pytest.raises(ValueError):
            mix_cli.parse(raw)
