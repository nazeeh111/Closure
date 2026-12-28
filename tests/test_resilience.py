import json
from itertools import combinations, pairwise
from pathlib import Path

import numpy as np
import pytest

from closure.aliases import joint_design
from closure.resilience import robust_design, tradeoff

EX = Path(__file__).resolve().parents[1] / "examples/phase.json"


def test_lower_envelope_with_one_more_receiver_unavailable():
    rows = joint_design(json.loads(EX.read_text()), all_sets=True)
    scores = {tuple(sorted(r["sites"])): r["worst_alias_sigma"] for r in rows}
    for n, expected in [(2, 55), (3, 165)]:
        frontier = tradeoff(rows, n)
        assert frontier["tested"] == expected
        intervals = frontier["envelope"]
        assert intervals[0]["from"] == 0 and intervals[-1]["to"] == 1
        assert all(a["to"] == pytest.approx(b["from"]) for a, b in pairwise(intervals))
        for q in np.linspace(0, 1, 41):
            choices = [z for z in intervals if z["from"] <= q <= z["to"]]
            assert choices
            best = max(
                (1 - q) * v + q * min(scores[s] for s in combinations(k, n - 1))
                for k, v in scores.items()
                if len(k) == n
            )
            for choice in choices:
                assert (1 - q) * choice["all_working"] + q * choice["one_offline"] == pytest.approx(
                    best
                )
        if n == 3:
            assert intervals[0]["sites"] == ["EM48", "EN50", "EN52"]
            assert intervals[-1]["sites"] == ["EN50", "EN52", "FM18"]
            assert intervals[-1]["one_offline"] == pytest.approx(2.652378, abs=1.0e-6)


def test_bad_cost_and_no_support_fail_closed():
    a = json.loads(EX.read_text())
    a["candidates"]["EM48"]["cost"] = 2
    with pytest.raises(ValueError, match="equal-cost"):
        robust_design(a)
    for v in a["candidates"].values():
        v["availability"] = 0
    with pytest.raises(ValueError, match="enough"):
        robust_design(a)
    with pytest.raises(ValueError, match="subset"):
        tradeoff([{"sites": ["a", "b"], "worst_alias_sigma": 1.0}], 2)
