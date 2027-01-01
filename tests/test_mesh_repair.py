import json
from fractions import Fraction as F
from itertools import combinations
from random import Random

import pytest

from closure import cli, mesh, mesh_cli, repair


def test_compare_all_small_cycles_and_repairs():
    rng = Random(316)
    pairs = list(combinations("abcdef", 2))
    for _ in range(55):
        graph = [
            mesh.Band(
                str(j),
                x,
                y,
                F(rng.randrange(-14, 15), 3),
                F(rng.randrange(4), 5),
                F(rng.randrange(3), 2),
                rng.random() < 0.85,
            )
            for j, (x, y) in enumerate(rng.sample(pairs, 8))
        ]
        assert repair.minimize(graph) == mesh.minimum(graph)
        b = repair.search(graph, extra=F(1, 2), limit=2)
        for n in range(3):
            good = []
            for affected in combinations([e.key for e in graph if e.removable], n):
                keep = [e for e in graph if e.key not in affected]
                if mesh.diagnose(keep, F(1, 2))["conflict"] is None:
                    good.append(list(affected))
            if good:
                assert b["minimum"] == n
                assert sorted(good) == [r["removed"] for r in b["answers"]]
                break
        else:
            assert b["minimum"] is None


def test_real_network_and_counterfactuals(capsys, tmp_path):
    p = tmp_path / "network.json"
    assert cli.main(["mesh", "--out", str(p)]) == 0
    assert json.loads(p.read_bytes())["plan"]["any_separation"] == 17
    assert "R25 minus R09" in capsys.readouterr().out
    raw = mesh_cli.EXAMPLE.read_bytes()
    q = mesh_cli.analyze(raw)
    assert q["repairs"]["necessary"] == ["e33"]
    assert q["plan"]["full_separation"] == 17 and len(q["plan"]["best"]) == 4
    for x, expected in (("-2.6", "e501"), ("-12", "e936"), ("0", None)):
        r = mesh_cli.analyze(raw, checks=[f"R09,R25,{x},0.2"])
        a = r["repairs"]["answers"]
        if expected:
            assert len(a) == 1 and expected in a[0]["removed"]
        else:
            assert not a


def test_errors_and_trusted_bounds():
    a = mesh.Band("1", "a", "b", 3, 0)
    b = mesh.Band("2", "a", "b", 4, 0)
    r = repair.search([a, b], limit=1)
    assert len(r["answers"]) == 2
    assert repair.discriminate([a, b], r)["best"][0]["gap"] == 1
    with pytest.raises(ValueError, match="budget"):
        repair.search([a, b], max_cases=1)
    assert repair.search([a, mesh.Band("k", "a", "b", 4, 0, 0, False)])["necessary"] == ["1"]
    with pytest.raises(ValueError):
        repair.transfer("k", "a", "b", 4, 5, F(1))
    for raw in [b"", b"header", mesh_cli.EXAMPLE.read_bytes().replace(b"14097100", b"abc")]:
        with pytest.raises(ValueError):
            mesh_cli.parse(raw)
