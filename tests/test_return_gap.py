from itertools import combinations
from math import ceil
from random import Random

import numpy as np
import pytest

from closure import return_gap as g
from experiments import ladder


def test_physical_gate_and_integer_medians():
    rows = [
        (3500000, k, p, 10000)
        for k in (179999, 180000, 439999, 440000, 889999, 890000)
        for p in (-90, 90)
    ]
    assert not g.sweep(rows, g.LOW) and not g.sweep(rows, g.HIGH)
    x = np.array(
        [
            [3.1, 250, 90, 0, 40, 0, 0, 0, 0, 0],
            [3, 440, -90, 0, 33, 0, 0, 0, 0, 0],
            [3.5, 540, 90, 0, np.nan, 0, 0, 0, 0, 0],
        ]
    )
    assert list(ladder.points(x, g.LOW)) == [(3100000, 250000, 90, 40000)]
    with pytest.raises(ValueError):
        list(ladder.points(x, g.HIGH))
    assert g.peak([(200000, 12000), (200003, 6000), (224000, 5000)]) == 400003


def test_even_donor_rule_ignores_odd_locations_and_constant_delay():
    a = {3000000: (600000, 580000), 3100000: (100, 200), 3200000: (600000, 565000)}
    assert g.predict(a) == [(3100000, 55000)]
    a[3100000] = (440000, 120000)
    assert g.predict(a) == [(3100000, 55000)]
    assert g.predict({k: (x + 8000, y + 8000) for k, (x, y) in a.items()}) == g.predict(a)
    assert g.observations(g.predict(a), {3100000: (1200000, 1145000)}) == [(3100000, 55000, 110000)]
    assert g.evaluate([(1, 1, 2)] * 5) is None


def test_width_compared_with_all_subsets():
    rng = Random(1195)
    for n in range(6, 12):
        residuals = [rng.randint(-20, 20) for _ in range(n)]
        k = ceil(7 * n / 10)
        expected = min(max(row) - min(row) for row in combinations(residuals, k))
        assert g.errors(residuals)["width4"] == expected
        assert g.errors([x + 6200 for x in residuals])["width4"] == expected


def test_separation_of_acquisition_and_late_access(monkeypatch):
    def stop(local=False):
        raise ValueError("publication required" if not local else "second issue required")

    monkeypatch.setattr(ladder, "check_public", stop)
    monkeypatch.setattr(ladder.field_archive, "source", lambda *a: pytest.fail("early read"))
    with pytest.raises(ValueError, match="publication"):
        ladder.read(32, g.LOW, True)
    with pytest.raises(ValueError, match="second issue"):
        ladder.read(32, g.HIGH, True)
    with pytest.raises(ValueError, match="second issue"):
        ladder.score(offline=True)
