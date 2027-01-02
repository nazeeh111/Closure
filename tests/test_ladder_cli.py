import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

import pytest

from closure import cli
from closure import ladder_cli as c
from experiments import ladder_check


def test_signed_late_answer_and_precheck(tmp_path, capsys, monkeypatch):
    save = tmp_path / "exercise.json"
    start = ["ladder", "--predict", str(save)]
    assert cli.main(start) == 0 and cli.main(start) == 0
    captured = capsys.readouterr().out
    assert "[19, 24]" in captured and "[31, 39]" in captured and "4 MHz" in captured
    digest = hashlib.sha256(save.read_bytes()).hexdigest()
    q = tmp_path / "reply.txt"
    dest = tmp_path / "score.json"
    answer = ["ladder", "--reveal", str(save), "--reading", str(q)]
    q.write_text("35")
    assert cli.main([*answer, "--sha256", digest, "--out", str(dest)]) == 0
    assert json.loads(dest.read_bytes())["surviving"] == [[2, 1]]
    q.write_text("27")
    assert cli.main(answer) == 0
    assert "Remaining compared multipliers   none" in capsys.readouterr().out
    fetch = c._get

    def protect(path, n):
        assert path != q
        return fetch(path, n)

    monkeypatch.setattr(c, "_get", protect)
    with pytest.raises(SystemExit):
        cli.main([*answer, "--sha256", "0" * 64])
    with pytest.raises(SystemExit):
        cli.main([*answer, "--error", "2"])
    edited = json.loads(save.read_bytes())
    edited["ask"] = [[3, 1]]
    save.write_text(json.dumps(edited))
    with pytest.raises(SystemExit):
        cli.main(answer)


def test_gap_and_sweep_table_inputs():
    ex = (Path(__file__).resolve().parents[1] / "examples/ladder/paired.csv").read_bytes()
    assert c.parse(ex) == c.parse(c.DEMO)
    seen, extra = c.parse(ex)
    assert len(extra) == 2 and len(seen) == 5
    for raw in [
        b"bad",
        ex.replace(b"3.2", b"3.0"),
        ex.replace(b"3.2", b"3e7"),
        ex.replace(b"7,?", b"7,"),
    ]:
        with pytest.raises(ValueError):
            c.parse(raw)


def test_real_file_when_present():
    if not (ladder_check.ROOT / "work/data/00.npz").is_file():
        pytest.skip("optional ionogram archive missing")
    d = ladder_check.raw(0)
    raw = (
        ",".join(c.SWEEP) + "\n" + "".join(f"{f},{h},{p},{a}\n" for f, h, p, a in d if abs(p) == 90)
    )
    measured, possible = c.parse(raw.encode())
    lo, hi = ladder_check.tables(0)
    target = ladder_check.predicted(lo)
    assert measured == [
        (F(f, 10**6), F(x, 4000), F(hi[f][0] - hi[f][1], 2000)) for f, x in target if f in hi
    ]
    assert possible == [(F(f, 10**6), F(x, 4000)) for f, x in target if f not in hi]
