import pytest

from experiments import flash_order as order


def test_order_does_not_choose_a_side_of_a_conflicting_repeat():
    a, b = (1.0, 2.0), (3.0, 2.0)
    rows = [(1, a), (2, a), (3, b), (1, b), (2, a), (3, a), (4, a)]
    for sample in (rows, sorted(rows), rows[::-1]):
        data, conflicts, _, extra = order.unique_seconds(sample)
        assert extra == 3
        assert conflicts == {1, 3}
        assert {k: v for k, v in data.items() if k not in conflicts} == {2: a, 4: a}
    assert order.unique_seconds(rows)[2] == [[3, 1]]


def test_clock_boundaries_and_receipt():
    assert order.civil_time("2021-10-28T13:17:16Z") == order.START
    assert order.civil_time("2021-10-28T13:19:30Z") == order.STOP
    with pytest.raises(ValueError):
        order.civil_time("2021-10-28T13:19:61Z")
    with pytest.raises(ValueError):
        order.verify("wrong digest")
