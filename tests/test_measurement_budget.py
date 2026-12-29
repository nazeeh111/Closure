from fractions import Fraction as F
from itertools import combinations
from random import Random

from closure import comparison, comparison_io, rank_gap
from experiments import comparison_check


def cases(mode, grouped):
    rng = Random(9843)
    for _ in range(30):
        rows = ["id,group,a,b,y,time"]
        for j in range(rng.randint(3, 9)):
            y = str(rng.randint(-3, 4)) if rng.random() > 0.17 else ""
            rows.append(f"{j},{j % grouped},{rng.randint(0, 4)},{rng.randint(-1, 4)},{y},{j}")
        yield comparison_io.parse("\n".join(rows).encode(), mode=mode)[0]


def rank_margin(doc, ids, side):
    total = 0
    for g in {r[0] for r in doc["rows"]}:
        rows = [
            (int(r[2]), int(r[3]), int(r[4]) if r[4] is not None and i not in ids else None)
            for i, r in enumerate(doc["rows"])
            if r[0] == g
        ]
        q = rank_gap.compare(*zip(*rows, strict=True), design=False)
        total += q["min2"] if side == "a" else -q["max2"]
    return total


def loss(doc, ids, side):
    diff = 0
    for i, r in enumerate(doc["rows"]):
        a, b = map(int, r[2:4])
        if r[4] is None or i in ids:
            diff -= abs(a - b)
        else:
            y = int(r[4])
            diff += (abs(y - b) - abs(y - a)) * (1 if side == "a" else -1)
    return diff


def test_exact_small_schedules_by_enumerating_questionable_records():
    for kind, calculate in (("rank", rank_margin), ("error", loss)):
        for blocks in (1, 2):
            for doc in cases(kind, blocks):
                res = comparison.solve(doc)
                decision = res["decision"]
                if decision not in ("a", "b"):
                    assert res["breakdown"] is None
                    continue
                available = [i for i, r in enumerate(doc["rows"]) if r[4] is not None]
                k = next(
                    n
                    for n in range(len(available) + 1)
                    if any(calculate(doc, w, decision) <= 0 for w in combinations(available, n))
                )
                q = res["breakdown"]
                assert q["minimum"] == q["sufficient"] == len(q["rows"]) == k
                assert calculate(doc, q["rows"], decision) <= 0


def test_multiple_calibrations_preserve_budget_and_intervention():
    for sample in cases("error", 2):
        doc = {**sample, "offset": "0.25", "drift": "0.5", "noise": "0.1"}
        q = comparison.solve(doc)
        plan = q["breakdown"]
        if plan is None:
            continue
        ids = set(plan["rows"])
        assert 1 <= plan["minimum"] <= plan["sufficient"] == len(ids)
        edited = {**doc, "rows": [r[:] for r in doc["rows"]]}
        for i in ids:
            assert edited["rows"][i][4] is not None
            edited["rows"][i][4] = None
        assert comparison.solve(edited)["decision"] != q["decision"]


def test_minimal_favorable_set_accounts_for_ties_and_without_changing_group_clock():
    doc = comparison_io.parse(b"group,id,a,b,y\nG,z,0,1,0\nG,x,0,1,\nG,y,0,2,\n", mode="error")[0]
    q = comparison.solve(doc)
    assert q["favorable"] == [1, 2]
    assert q["limits"] == ["-2/3", "4/3"]
    # B can reach a tie but cannot win with one ideal answer.
    a = q["actions"][0]
    assert F(q["limits"][1]) == F(a["gain"])
    doc["rows"][a["row"]][4] = doc["rows"][a["row"]][3]
    assert comparison.solve(doc)["decision"] == "b_or_tie"


def test_reference_witness_proves_minimal_number_on_two_real_archives():
    evidence = comparison_check.verify()
    assert evidence["oregon"]["positive_slack2"] == 46
    assert evidence["oregon"]["adverse_margin2"] == -26
    assert evidence["oregon"]["minimum_changes"] == 14
    assert evidence["storm-10"]["minimum_changes"] == 7
    assert [evidence["storm-11"][side]["minimum"] for side in ("a", "b")] == [5, 18]
