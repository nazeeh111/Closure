from itertools import product

import pytest

from closure import trace_budget as tb
from experiments import trace_budget_check as audit


def test_exact_chain():
    items = [(0, 1, -1, 1), (1, -1, -1, 0), (2, -1, 1, -1), (3, 0, 0, 0), (4, 1, 0, -1)]
    for orientation in (-1, 1):
        margins = tb._history(items, 2, orientation)
        for k, (score, _) in enumerate(margins):
            possible = []
            for ys in product((-1, 0, 1), repeat=len(items)):
                if any(x[3] and not y for x, y in zip(items, ys, strict=True)):
                    continue
                if sum(bool(x[3] and x[3] != y) for x, y in zip(items, ys, strict=True)) > k:
                    continue
                possible.append(
                    sum(
                        audit.margin(row[1], 0 if not i else ys[i - 1] * orientation, ys[i])
                        for i, row in enumerate(items)
                    )
                )
            assert score == min(possible)
        assert audit.history(items, orientation) == margins[0][0]


def test_independent_rotation_and_calendar_enumeration():
    items = [
        (i, -1 if i % 3 == 0 else 1, 1, 1 if i % 4 == 1 else -1 if i % 4 == 0 else 0)
        for i in range(11)
    ]
    n, shifts = audit.rotations(items)
    assert tb._rotations(items) == (shifts, [n])
    with pytest.raises(ValueError, match="enumerate"):
        tb._rotations(items, limit=2)
    with pytest.raises(ValueError, match="support"):
        tb.stability([])


def test_observed_challenge():
    result = audit.audit()
    assert result["minimum_twentieths_at_three_changes"] == 37
    assert result["four_changes"] == [363, 244, 454]
    assert result["failure_witness"] == [37, 42, 50, 65]
