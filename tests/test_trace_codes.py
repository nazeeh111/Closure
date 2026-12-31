from itertools import product

import pytest

from closure import trace_codes, trace_sign


def test_ordered_calibration_counterexamples():
    hz = (2100000, 2150000, 2900000, 6000000, 6200000)
    for seq in product((-3, -1, 1, 3), repeat=5):
        w = dict(zip(hz, seq, strict=True))
        q = trace_codes.compare(w)
        signs = {k: trace_sign.sign(v) for k, v in w.items()}
        assert q["signed"] == trace_sign.inspect_word(signs)["direction"]
        if q["fixed"] is not None:
            assert q["fixed"] == q["numeric"]
        else:
            assert len(q["examples"]) == 2
        for label, example in q["examples"].items():
            assert sorted(set(example)) == example
            assert all(k * x > 0 for k, x in zip(q["codes"], example, strict=True))
            mapping = dict(zip(q["codes"], example, strict=True))
            recoded = {k: mapping[x] for k, x in w.items()}
            assert trace_codes.compare(recoded)["numeric"] == (1 if label == "increase" else -1)
    with pytest.raises(ValueError):
        trace_codes.compare({33: 0})
