"""Compare the cost policy with all individual next queries and all ternary outcomes."""

import json
from fractions import Fraction
from functools import cache
from itertools import product
from random import Random

import pytest

from closure import cli
from closure import recover as r
from closure import recover_cli as c


def brute(rows, minimum, lead, weights):
    def passes(values):
        score = lambda signs: sum(
            0.5 if y == 0 else int(y == u) for y, u in zip(values, signs, strict=True)
        )
        n = len(rows)
        actual = score([p.call for p in rows])
        side = max(score([v] * n) for v in [-1, 1])
        ctrl = max(score([v * z.control for z in rows]) for v in [-1, 1])
        return 100 * actual >= minimum * n and 100 * (actual - side) >= lead * n and actual > ctrl

    @cache
    def visit(values):
        if None not in values:
            return frozenset([passes(values)]), Fraction(0)
        totals = []
        seen = set()
        for i, q in enumerate(rows):
            if values[i] is not None:
                continue
            target = Fraction(q.cost)
            for n, w in enumerate(weights):
                states, v = visit((*values[:i], (n - 1) * q.call, *values[i + 1 :]))
                seen.update(states)
                target += Fraction(w, sum(weights)) * v
            totals.append(target)
        return frozenset(seen), min(totals) if len(seen) > 1 else Fraction(0)

    vals = tuple(p.seen for p in rows)
    possible, ev = visit(vals)
    optimum = {"pass": None, "fail": None}
    for which in product([0, 1], repeat=len(rows)):
        who = [i for i, v in enumerate(which) if v and vals[i] is None]
        cost = sum(rows[i].cost for i in who)
        for tag, helpful in [("pass", 1), ("fail", -1)]:
            value = tuple(
                p.call * (helpful if i in who else -helpful) if p.seen is None else p.seen
                for i, p in enumerate(rows)
            )
            if passes(value) == (tag == "pass") and (optimum[tag] is None or cost < optimum[tag]):
                optimum[tag] = cost
    return ("open" if len(possible) > 1 else "pass" if True in possible else "fail"), ev, optimum


def test_unequal_costs_and_all_missing_permutations():
    rng = Random(4702)
    for _ in range(24):
        u = rng.choice([40, 55, 75])
        l = rng.choice([0, 3, 19])
        w = rng.choice([(1, 0, 1), (2, 1, 2), (1, 2, 4), (0, 1, 0)])
        rows = [
            r.Pair(
                str(i),
                rng.choice([-1, 1]),
                rng.choice([-1, 1]),
                rng.choice([-1, 0, 1]) if i < 2 else None,
                rng.randrange(1, 5),
            )
            for i in range(6)
        ]
        out = r.design(rows, minimum=u, lead=l, weights=w)
        verdict, ev, cert = brute(rows, u, l, w)
        assert verdict == out["verdict"]
        assert ev == Fraction(*out["expected"]) <= Fraction(*out["greedy_expected"])
        for k, v in out["certificates"].items():
            assert (v["cost"] if v is not None else None) == cert[k]


def test_recovery_rejects_silent_changes(tmp_path, capsys):
    raw = b"id,prediction,control,observed,cost\na,first,second,?,2\nb,second,second,?,1\n"
    path = tmp_path / "schedule.csv"
    path.write_bytes(raw)
    target = tmp_path / "report.json"
    args = ["recover", str(path), "--out", str(target)]
    assert cli.main(args) == 0
    assert cli.main(args) == 0
    assert "Verified" in capsys.readouterr().out
    assert json.loads(target.read_bytes())["design"]["first"] == "b"
    with pytest.raises(SystemExit):
        cli.main([*args, "--observed", "a=first"])
    with pytest.raises(SystemExit):
        cli.main(["recover", str(path), "--observed", "a=tie", "--observed", "a=second"])
    for bad in [
        b"",
        raw.replace(b",?,2", b",,2"),
        raw.replace(b",2\n", b",0\n"),
        raw.replace(b"\nb,", b"\na,"),
        raw.replace(b"\na,first", b"\na,tie"),
    ]:
        with pytest.raises(ValueError):
            c.parse(bad)
    for w in [(0, 0, 0), (1, 0), (4, -1, 1)]:
        with pytest.raises(ValueError):
            c.calculate(raw, weights=w)


def test_winter_schedule_and_both_decisive_recoveries():
    raw = c.EXAMPLE.read_bytes()
    out = c.calculate(raw)["design"]
    assert out["reduced"] == {"earlier": 6, "inverse": 18}
    assert len(out["unneeded"]) == 4
    assert out["expected"] == [15117889, 1048576]
    assert out["greedy_expected"] == [17812537, 1048576]
    assert out["cost_if_all"] == 38 and out["verdict"] == "open"
    rows = {p.key: p for p in c.parse(raw)}
    for label, certificate in out["certificates"].items():
        assert certificate["cost"] == {"pass": 10, "fail": 6}[label]
        sign = 1 if label == "pass" else -1
        fills = [
            i + ("=first" if rows[i].call * sign < 0 else "=second") for i in certificate["pairs"]
        ]
        assert c.calculate(raw, fills)["design"]["verdict"] == label
        assert c.calculate(raw, fills[:-1])["design"]["verdict"] == "open"
