"""Brute-force three-state channels, with no reliance on the restoration lemma."""

from itertools import combinations, product

import pytest

from closure import trace_panel as panel


def sign(x):
    return int(x > 0) - int(x < 0)


def evaluate(word, gate):
    if len(word) < gate[0] or max(word) - min(word) < gate[1]:
        return 0
    # Direct pair sum, including ties. No centered frequency weights.
    z = sum((g - f) * (word[f] - word[g]) for f, g in combinations(word, 2))
    return sign(z) or -sign(sum(word.values()))


def family(hz, gate):
    for symbols in product((-1, 0, 1), repeat=len(hz)):
        full = {f: v for f, v in zip(hz, symbols, strict=True) if v}
        yield full, evaluate(full, gate)


def forced(universe, given, wrong):
    results = set()
    for other, d in universe:
        if given.keys() <= other.keys() and sum(other[k] != v for k, v in given.items()) <= wrong:
            results.add(d)
            if len(results) > 1:
                return 0
    return next(iter(results))


@pytest.mark.parametrize("gate", [(1, 0), (3, 13), (2, 27), (5, 41)])
def test_unread_channels_may_disappear_and_extra_support_can_be_essential(gate):
    hz = [13, 19, 20, 31, 48]
    universe = list(family(hz, gate))
    for given, _ in universe:
        for b in range(2):
            actual = panel.probe(hz, given, b, gate=gate)
            assert actual["direction"] == forced(universe, given, b)
            for direction, label in ((1, "increase"), (-1, "decrease")):
                alt = actual["alternatives"][label]
                proof = alt["fewest_extra"]
                if proof is not None:
                    assert len(proof) == len(dict(proof)) and not given.keys() & dict(proof).keys()
                    assert forced(universe, given | dict(proof), b) == direction
                show = alt["extreme"]
                trial = given | dict(show["add"])
                for f in show["reverse_hz"]:
                    trial[f] *= -1
                assert len(trial) == len(hz) and len(show["reverse_hz"]) <= b
                if actual["support_possible"]:
                    edge = actual["full_low" if direction == -1 else "full_high"]
                    assert evaluate(trial, gate) == sign(edge)
                # Enumerate all extensions strictly smaller than the proposed one.
                for extension, d in universe:
                    if d != direction or not given.items() <= extension.items():
                        continue
                    if proof is None or len(extension) - len(given) < len(proof):
                        assert forced(universe, extension, b) != direction


@pytest.mark.parametrize("gate", [(1, 0), (3, 17), (4, 19), (2, 44)])
def test_shortest_and_first_error_of_any_kind(gate):
    hz = [3, 5, 7, 11, 23, 47]
    universe = list(family(hz, gate))
    for word, d in universe:
        if len(word) < len(hz) or not d:
            continue
        flaws = panel.faults(word, gate=gate)
        flip = drop = any_fault = 100
        for trial, q in universe:
            if d == q:
                continue
            lost = len(hz) - len(trial)
            reverse = sum(v != word[k] for k, v in trial.items())
            any_fault = min(any_fault, lost + reverse)
            if not lost:
                flip = min(flip, reverse)
            if not reverse:
                drop = min(drop, lost)
        assert (flip, drop, any_fault) == (
            len(flaws["flip_hz"]),
            len(flaws["drop_hz"]),
            flaws["minimum_mixed"],
        )
        assert (
            evaluate({k: (-v if k in flaws["flip_hz"] else v) for k, v in word.items()}, gate) != d
        )
        assert evaluate({k: v for k, v in word.items() if k not in flaws["drop_hz"]}, gate) != d
        for b in range(3):
            best = panel.shortest(word, b, gate=gate)
            order = panel.read_order(word)
            count = panel.stop_at(word, b, gate=gate)
            expected = None
            for n in range(len(hz) + 1):
                observed = {k: word[k] for k in order[:n]}
                if forced(universe, observed, b):
                    expected = n
                    break
            assert count == expected
            assert (best is None) == (count is None)
            if best is not None:
                assert len(best) <= count
                assert forced(universe, {k: word[k] for k in best}, b) == d
                for subset in combinations(hz, len(best) - 1):
                    assert not forced(universe, {k: word[k] for k in subset}, b)


def test_invalid_and_no_answer():
    for gate in [(0, 3), (3, -1), (1, 2, 3)]:
        with pytest.raises(ValueError):
            panel.shortest({100: 1}, gate=gate)
    with pytest.raises(ValueError):
        panel.shortest({100: 1}, -1)
    with pytest.raises(ValueError):
        panel.stop_at({100: 0})
    with pytest.raises(ValueError):
        panel.faults({100: 1})
    assert panel.shortest({}) is None
    assert panel.probe([1, 2, 3], {})["next_hz"] is None


def test_discover_with_unknown_support_only_reads_needed_channels():
    hz = [5, 11, 13, 18, 22, 30, 33]
    gate = (3, 14)
    for actual, d in family(hz, gate):
        seen = set()
        eligible = set(hz)
        heard = {}

        def reader(f, seen=seen, actual=actual):
            assert f not in seen
            seen.add(f)
            return actual.get(f)

        plan = panel.discover(hz, reader, gate=gate)
        assert plan["direction"] == d
        assert plan["reads"] + plan["unread"] == len(hz)
        for f, x in plan["queries"]:
            weights = panel.trace_sign.leverage(eligible)
            assert f == min(eligible - heard.keys(), key=lambda j: (-abs(weights[j]), j))
            if x is None:
                eligible.remove(f)
            else:
                heard[f] = x
        if plan["direction"]:
            assert panel.trace_sign.verify_selection(eligible, heard)["direction"] == d
    with pytest.raises(ValueError):
        panel.discover(hz, lambda _: 0, gate=gate)
