import itertools
import json
from pathlib import Path

import numpy as np
import pytest
from quartzlab import recording

from closure.cli import main
from closure.retention import retain
from closure.survey import estimate, lottery, measure_clip, rates


def sample(path):
    # Two ordinary buffers, an exact tie, zero and non-finite minutes.
    x = np.ones(5 * 600, complex)
    for start in (0, 600):
        x[start + 40 : start + 50] = 0.02 * np.exp(0.5j * np.arange(10))
    x[1800:2400] = 0
    x[2500] = complex(np.nan, 1)
    cap = {
        "core:datetime": "2025-01-01T00:00:00Z",
        "core:frequency": 1e7,
        "core:sample_start": 0,
    }
    return recording.write_bundle(path / "input", x, 10, [cap], {})


def test_all_populations_and_all_tickets_avoid_selection_bias():
    for preferred in (None, 0, 1, 2, 3, 4):
        draws = [lottery(preferred, k) for k in range(10)]
        for i, c in draws:
            assert c == sum(j == i for j, _ in draws)
        for population in itertools.product((0.2, 0.6, None), repeat=5):
            # Expectations over every possible ticket. Missing labels remain unknown.
            result = estimate([population[i] for i, _ in draws], [p for _, p in draws], 0.5)
            assert result["estimated_over_fraction"] == pytest.approx(population.count(0.6) / 5)
            assert result["estimated_over_or_unresolved_fraction"] == pytest.approx(
                1 - population.count(0.2) / 5
            )
    for preferred, t in ((False, 0), (5, 1), (1, None), (None, -1), (3, 10)):
        with pytest.raises(ValueError):
            lottery(preferred, t)


def test_phase_boundary_zero_shift_and_exact_threshold():
    x = np.exp(0.4j * np.arange(120))
    assert measure_clip(x, 10) < 2e-14
    x = np.ones(120, complex)
    x[0] = -1
    assert measure_clip(x, 10) is None
    x[0] = 0
    assert measure_clip(x, 10) is None
    x[0] = 1
    x[40:50] *= np.exp(0.2j * np.pi * np.arange(10))
    assert measure_clip(x, 10) == pytest.approx(0.5)
    assert estimate([0.5], [2], 0.5)["saved_over_threshold"] == 0
    assert estimate([None], [2], 0.5)["outer_95"] == [0, 1]
    with pytest.raises(ValueError):
        estimate([0.5], [1], float("nan"))


def test_survey_verifies_without_new_draws(tmp_path, monkeypatch):
    raw = sample(tmp_path)
    kept = tmp_path / "kept"
    tickets = iter([8, 3, 4, 0])
    monkeypatch.setattr("closure.retention.secrets.randbelow", lambda _: next(tickets))
    out = retain(raw, kept, survey=True)
    assert out["clips"] == 4
    assert retain(raw, kept, survey=True, verify=True) == out
    result = rates(kept, 0.2, receipt=out["inventory_sha256"])
    assert result["skipped_nonfinite_minutes"] == 1
    assert result["saved_unresolved"] == 1
    assert result["saved_over_threshold"] == 1
    assert result["population_clips"] == 20
    assert result["bounds_without_randomization"] == [0.05, 0.9]
    assert main(["rates", str(kept), "--threshold-hz", "0.2"]) == 0
    log = kept / "retention.json"
    d = json.loads(log.read_text())
    assert [r.get("probability_tenths") for r in d["frames"]] == [6, 1, 2, 2, None]
    d["frames"][1]["probability_tenths"] = 6
    log.write_text(json.dumps(d))
    with pytest.raises(ValueError, match="schedule"):
        rates(kept, 0.2)
    with pytest.raises(ValueError, match="receipt"):
        rates(kept, 0.2, receipt=out["inventory_sha256"])
    with pytest.raises(ValueError):
        retain(raw, kept, survey=True, verify=True)


def test_refuse_wrong_ledger_and_priority_only_bundle(tmp_path):
    raw = sample(tmp_path)
    kept = Path(tmp_path / "out")
    for tickets in ([], [1, 2, 3], [1, 2, 3, 0, 0], [1, 2, -3, 0]):
        with pytest.raises(ValueError):
            retain(raw, kept, survey=True, tickets=tickets)
        assert not kept.exists()
    retain(raw, kept)
    with pytest.raises(ValueError, match="survey"):
        rates(kept, 0.5)


def test_preflight_large_inventory(tmp_path, monkeypatch):
    raw = sample(tmp_path)
    kept = tmp_path / "too-big"
    real = recording.dump
    monkeypatch.setattr(recording, "dump", lambda x: " " * 4_000_001 if "frames" in x else real(x))
    with pytest.raises(ValueError, match="4 MB"):
        retain(raw, kept, survey=True)
    assert not kept.exists()


def test_inventory_binds_sample_interpretation(tmp_path):
    x = np.zeros((120, 2), dtype=">i2")
    x[:, 0] = 1
    for i in range(4, 8):
        x[10 * i + 1 : 10 * i + 10] = [128, 1]
    np.tile(x, (5, 1)).tofile(tmp_path / "input.sigmf-data")
    p = tmp_path / "input.sigmf-meta"
    p.write_text(
        json.dumps(
            {
                "global": {"core:sample_rate": 10, "core:datatype": "ci16_be"},
                "captures": [
                    {
                        "core:datetime": "2025-02-01T00:00:00Z",
                        "core:frequency": 10000000,
                        "core:sample_start": 0,
                    }
                ],
            }
        )
    )
    out = tmp_path / "kept"
    r = retain(p, out, survey=True, tickets=[0])
    assert retain(p, out, survey=True, verify=True) == r
    assert rates(out, 0.5, receipt=r["inventory_sha256"])["saved_over_threshold"] == 0
    before = measure_clip(recording.load(out).read(0, 120), 10)
    meta = out / "signal.sigmf-meta"
    m = json.loads(meta.read_text())
    m["global"]["core:datatype"] = "ci16_le"
    meta.write_text(recording.dump(m))
    after = measure_clip(recording.load(out).read(0, 120), 10)
    assert before < 0.5 < after
    with pytest.raises(ValueError, match="metadata"):
        rates(out, 0.5, receipt=r["inventory_sha256"])


@pytest.mark.parametrize("ticket", range(10))
@pytest.mark.parametrize("key", ["frames", "captures"])
def test_size_cutoff_does_not_condition_on_random_ticket(tmp_path, monkeypatch, ticket, key):
    raw = sample(tmp_path)
    kept = tmp_path / "at-limit"
    real = recording.dump

    def near_limit(obj):
        if key not in obj:
            return real(obj)
        # A naive preflight would accept ticket zero, reject ticket four.
        last = obj[key][0]
        longest = last["offset_s"] == 48 if key == "frames" else last["core:global_index"] == 480
        return " " * (4_000_000 + int(longest))

    monkeypatch.setattr(recording, "dump", near_limit)
    with pytest.raises(ValueError, match="4 MB"):
        retain(raw, kept, survey=True, tickets=[ticket] * 4)
    assert not kept.exists()
