"""Durable score and protocol invariants for the three held HamSCI matrices."""

from __future__ import annotations

import json

import pytest

from experiments import data, spot_check, spot_study
from experiments import spot_budget_check as alt


def test_recount_and_receipt_integrity():
    spot_study.check_public(False)
    spot_study.check_public(True)
    recorded = spot_check.audit()
    assert recorded == json.loads((data.EVIDENCE / "spot-check.json").read_bytes())
    assert recorded["same"]["recount"]["hit"] == 69
    assert recorded["next"]["recount"]["clock"] > recorded["next"]["points_twice"]
    assert recorded["turns"] == 0


def test_late_replacement_of_direction_is_detected(monkeypatch):
    original = spot_check.load

    def changed(name):
        obj = original(name)
        if name == "spot-local":
            obj["issued"]["2021-01-11"][4]["forecast"] = -21
        return obj

    monkeypatch.setattr(spot_check, "load", changed)
    with pytest.raises(ValueError, match="source issue"):
        spot_check.audit()


def test_sparse_chain_keeps_neighbor_consistent():
    cap = 2
    prices = {0: [1, 0, 2], 1: [3, 0, 4], 2: [4, 2, 0]}
    assert alt.sparse([[0, 1, 2]], {1: -2, 2: 1}, prices, cap) == [(0, 1), (1, -1)]
    assert alt.charges([25, 19, 56]) == [0, 1, 20]
