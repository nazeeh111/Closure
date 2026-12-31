"""Portable paths workflow, alternative clocks and held frequency access."""

import copy
import math
from fractions import Fraction as F

import numpy as np
import pytest

from closure import path_cover, path_design, path_model, path_record, path_search, ray_model
from closure.cli import main
from experiments import path_study, ray_study

EXAMPLES = ("w2naf", "n6gn")


@pytest.mark.parametrize("key,site", tuple(zip(EXAMPLES, ("target", "pilot"), strict=True)))
def test_packaged_examples_match_original_receiver_files(key, site):
    sample = path_record.example(key)
    assert path_record.read_tones(sample) == path_study.measurements(site)
    trace = ray_study.record(site)
    assert sample["rate"] == trace["rate"]
    assert sample["carrier_eighths"] == trace["carrier_eighths"]
    assert sample["samples"] == [s["samples"] for s in trace["steps"][0]["sections"]]
    assert path_record.measure(None, example_key=key)["channels"] == sample["channels"]


@pytest.mark.parametrize("span", [4, 5])
def test_every_compressed_split_is_conservative(span):
    d = 4 * span - 2
    rng = np.random.default_rng(996 + span)
    a = rng.integers(-(2**60), 2**60, (2, 4, d + 1, 2 * d + 1), dtype=np.int64)
    a[0, 0] = -(2**60)
    a[1, 1] = 2**60
    for axis in (-2, -1):
        n = a.shape[axis] - 1
        for side, x in enumerate(path_cover._split(a, axis)):
            sr = a.swapaxes(axis, -1)
            s = x.swapaxes(axis, -1)
            if side:
                sr, s = sr[..., ::-1], s[..., ::-1]
            for j in range(n + 1):
                # Direct binomial sum, including negative values near the signed limit.
                for t in (0, 3):
                    row = sr[t % 2, t, 0]
                    upper = sum(math.comb(j, i) * int(v) for i, v in enumerate(row[: j + 1])) // (
                        2**j
                    )
                    assert upper - j <= int(s[t % 2, t, 0, j]) <= upper


def test_published_first_level_certificate_can_be_checked_at_other_percentages():
    r = path_record.measure(None, training=True)
    rows = path_record.read_tones(r)
    item = path_record.report(r, 750, predict=True)
    assert path_record.verify(item)
    answer = item["design"]
    assert answer["selected_khz"] == 0
    assert [v["status"] for v in answer["choices"]] == [
        "unchanged_possible",
        "bounded",
        "unchanged_possible",
    ]
    assert len(rows) == 6
    lo, hi = path_design.interval(answer["choices"][1], F(3, 40))
    assert 1.70 < float(lo) < 1.78 and 5.60 < float(hi) < 5.80
    assert (
        path_record.reveal(item, None, path_record.digest(path_record.canonical(item)))["status"]
        == "miss"
    )
    for mutation in ("score", "missing", "threshold", "example", "duplicate"):
        edit = copy.deepcopy(item)
        choices = edit["design"]["choices"]
        if mutation == "score":
            edit["design"]["selected_khz"] = 5
        elif mutation == "missing":
            choices.pop()
        elif mutation == "threshold":
            choices[1]["lower"]["ratio"] = [9, 1]
        elif mutation == "example":
            choices[0]["example"]["mix"] = [[0, 0]] * 4
        elif mutation == "duplicate":
            choices[0] = choices[2]
        with pytest.raises(ValueError):
            path_record.verify(edit)


def test_published_example_at_nine_percent_and_one_omission():
    m = path_record.example("w2naf")
    comparison = path_record.report(m, 900)
    result = comparison["comparison"]
    assert path_search.interpretation(result) == "unique"
    assert [q["omit_khz"] for q in result["omissions"] if q["status"] == "possible"] == [0]
    assert path_record.verify(comparison)
    invalid = copy.deepcopy(comparison)
    invalid["comparison"]["together"]["proof"]["cover"] = [0, 0]
    with pytest.raises(ValueError, match="certificate"):
        path_record.verify(invalid)
    invalid = copy.deepcopy(comparison)
    invalid["measurement"]["channels"][0]["first"]["amplitude"] += 1
    with pytest.raises(ValueError, match="measurement"):
        path_record.verify(invalid)


def test_no_schedule_and_no_input_overwrite(tmp_path, capsys):
    p = tmp_path / "before.json"
    assert main(["paths", "--example", "n6gn", "--predict", str(p)]) == 0
    entry, sha = path_record.load(p)
    assert entry["design"]["selected_khz"] is None
    assert "No channel selected" in capsys.readouterr().out
    assert main(["paths", "--verify", str(p), "--sha256", sha]) == 0
    for args in (
        ["--predict", str(p)],
        ["--verify", str(p), "--sha256", "1" * 64],
        ["--reveal", str(p)],
        ["--reveal", str(p), "--sha256", sha],
        ["--predict", str(tmp_path / "b.json"), "--guards", "1"],
        ["--percent", "nan"],
        ["--guards", "-1"],
        ["--percent", "100"],
    ):
        with pytest.raises(SystemExit) as x:
            main(["paths", *args])
        assert x.value.code == 2
        assert path_record.digest(p.read_bytes()) == sha
    assert len(list(tmp_path.iterdir())) == 1


def test_gate_and_nonoverlap():
    x = path_record.measure(None, training=True)
    x["channels"][0]["first"]["amplitude"] = 0
    report = path_record.report(x, 750, predict=True)
    assert report["design"]["training"]["reason"] == "coverage"
    assert report["design"]["selected_khz"] is None
    with pytest.raises(ValueError, match="unexpected"):
        path_record.report(path_record.example("w2naf"), 750, predict=True)
    with pytest.raises(ValueError):
        path_record.report(x, 22000, guards=True)
    with pytest.raises(ValueError):
        path_record.report(x, 0, predict=True)


def test_design_known_bound_and_strict_endpoints():
    q = {"khz": 0, "lower": {"ratio": [2, 1]}, "upper": {"ratio": [3, 1]}}
    assert path_design.interval(q, F(1, 5)) == (F(4, 3), F(9, 2))
    for x, y, state in [(3, 4, "miss"), (2, 9, "miss"), (3, 5, "inside")]:
        assert path_design.score(q, (0, x, y), F(1, 5))["status"] == state
    assert path_design.score(q, None, F(1, 5))["status"] == "unusable"


def test_synthetic_unknown_static_response_and_tone_loss():
    rng = np.random.default_rng(571)
    x, y = rng.normal(size=(2, 9))
    for d, b in ((0.25, -0.97), (0.667, 0.92), (1.71, -2.08)):
        rows = []
        for k, g in zip(path_model.FREQUENCIES, x + 1j * y, strict=True):
            u = np.exp(1j * d * k)
            a = g * (1 - 0.31j * u)
            t = g * (0.75 + 0.67j * u) * np.exp(1j * b * k)
            rows.append(
                (
                    k,
                    round(abs(a) * 1e8),
                    round(abs(t) * 1e8),
                    0,
                    0,
                    round(np.angle(t / a) * 180000000 / np.pi),
                )
            )
        for seen in (rows, rows[:2] + rows[3:]):
            status = path_search.check(seen, F(1, 20))
            assert status["status"] == "possible"
            assert ray_model.fits(status["fit"], seen, F(1, 20))


def test_projection_reveal_order_on_unfamiliar_sample_rate(monkeypatch, tmp_path):
    import io
    import wave

    rate = 22371
    frame = 831
    line = 3.875
    q = np.arange(rate) / rate
    w = np.exp(2j * np.pi * line * q)
    y = w * sum(1400 * np.exp(2j * np.pi * 1000 * k * q) for k in path_model.FREQUENCIES)
    data = io.BytesIO()
    with wave.open(data, "wb") as f:
        f.setparams((2, 2, rate, 0, "NONE", "raw"))
        f.writeframes(np.column_stack([y.real, y.imag]).round().astype("<i2").tobytes())
    raw = data.getvalue()
    seen = []
    apply = path_record._channels

    def counter(rx, samples, carrier, keys):
        seen.extend(keys)
        return apply(rx, samples, carrier, keys)

    monkeypatch.setattr(path_record, "_channels", counter)
    m = path_record.measure(raw, training=True, frame=frame, carrier=31)
    assert tuple(seen) == path_record.TRAINING
    assert m["samples"][1][0] - m["samples"][0][0] == rate // 2
    assert len(path_record.read_tones(m)) == 6
    issued = path_record.report(m, 750, predict=True)
    p = tmp_path / "issued.json"
    sha = path_record.save(p, issued)
    assert path_record.verify(issued, raw)
    assert set(seen).isdisjoint(path_design.RESERVED)
    with pytest.raises(ValueError):
        path_record.reveal(issued, raw[:-1], sha)
    with pytest.raises(ValueError):
        path_record.reveal(issued, raw, "de" * 32)
    assert set(seen).isdisjoint(path_design.RESERVED)
    assert p.read_bytes() == path_record.canonical(issued)


def test_unreadable_receipts(tmp_path):
    p = tmp_path / "bad.json"
    for b in (b'{"a":7,"a":5}', b"[]", b"x", b"{}", b"a" * (path_record.MAX_REPORT + 1)):
        p.write_bytes(b)
        with pytest.raises(ValueError):
            path_record.load(p)
    with pytest.raises(ValueError):
        path_record.verify({"schema": "closure-path-plan/1"})
