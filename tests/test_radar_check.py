import csv
import itertools
import json

import pytest

from experiments import radars
from experiments.data import EVIDENCE, digest
from experiments.radar_check import worst_average


def test_missing_comparison_relaxation_is_exact_for_small_independent_labels():
    # All possible selections and pair labels, including tied target orders.
    for current in [-3, -0.5, 0, 2.5, 3]:
        for diff in itertools.product([0, 1, -1, 2, -2], repeat=3):
            slow = min(
                (current + sum(x * (y or 0) / 2 for x, y in zip(diff, state, strict=True)))
                / (3 + sum(y is not None for y in state))
                for state in itertools.product([None, 0, 1, -1], repeat=3)
            )
            assert worst_average(current, 3, [-abs(x) / 2 for x in diff]) == pytest.approx(slow)
    with pytest.raises(ValueError):
        worst_average(0, 0, [])


def test_registered_radar_identity_and_observed_windows():
    sha = (EVIDENCE / "radar.sha256").read_text().split()[0]
    raw = radars.verified(sha)
    forecast = json.loads((EVIDENCE / "radar-forecast.json").read_text())
    result = json.loads((EVIDENCE / "radar-scores.json").read_text())
    assert sha == result["receipt_sha256"] and len(raw.splitlines()) == 14505
    assert result["held_table_sha256"] == digest(EVIDENCE / "radar-observed.csv")
    assert forecast["source_usable"] == 11229 and result["target_usable"] == 8049
    assert result["primary_decision"] is True
    for name, radar in [("issued", radars.SOURCE), ("observed", radars.TARGET)]:
        with (EVIDENCE / f"radar-{name}.csv").open() as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 14504
        assert {r["site"] for r in rows} == set(radar)
        assert not any(r["spectrum_per_cell"] for r in rows if r["state"] != "0")
    for score in result["scores"].values():
        for season in score["seasons"].values():
            assert (
                season["pairs"] + season["unknown_pairs"] + season["observed_coverage_mismatch"]
                == season["source_pairs"]
            )
            if season["pairs"]:
                assert season["lower"] <= season["concordance"] <= season["upper"]


def test_matched_mode_subset_counts_and_disjoint_dates():
    a = json.loads((EVIDENCE / "radar-check.json").read_text())
    b = json.loads((EVIDENCE / "radar-scores.json").read_text())
    for key, cases in a.items():
        assert len(cases["winters"]) == 10
        for year, check in cases["winters"].items():
            original = b["scores"][key]["seasons"][year]
            for k in (
                "power_ties",
                "mode_pairs",
                "paired_days",
                "concordance",
                "coverage",
                "echo_model",
                "unknown_pairs",
            ):
                if k in check:
                    assert check[k] == original[k]
            assert check["disjoint_date_pairs"] * 2 <= check["paired_days"]
    kansas = a["fhe-fhw/0/0.10"]["summary"]
    assert kansas["mode_pairs"] == 3104 and kansas["minimum_gain_floor"] > 0.116
    assert a["bks-wal/0/0.10"]["summary"]["minimum_gain_floor"] < 0
