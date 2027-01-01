import csv
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pytest

from closure.inputs import sigmf_frames, utc
from experiments.prepare_pair import export
from experiments.tables import archive
from paper.timing import chart


def test_tables_with_real_counts(tmp_path):
    out = tmp_path / "tables.zip"
    archive(out)
    with ZipFile(out) as z:
        assert z.testzip() is None

        def get(key):
            return list(csv.DictReader(z.read(key + ".csv").decode().splitlines()))

        assert sum(name.endswith(".csv") for name in z.namelist()) == 35
        signs = get("sweep-issued")
        observations = get("sweep-observed")
        assert len(signs) == len(observations) == 855
        assert all(
            (a["station"], a["utc"]) == (b["station"], b["utc"]) and "delta_km" not in a
            for a, b in zip(signs, observations, strict=True)
        )
        for site, n, h, v in (("MHJ45", 341, 241, 204), ("TR169", 89, 58, 51)):
            valid = [r for r in observations if r["station"] == site and r["paired"] == "1"]
            assert len(valid) == n and sum(int(r["hit"]) for r in valid) == h
            assert sum(float(r["vote_points"]) for r in valid) == v
        assert observations[107]["delta_km"] == "-10"
        arrival = get("sweep-arrivals")
        assert len(arrival) == 48 and sum(int(r["timing_hit"] or 0) for r in arrival) == 11
        assert sum(int(r["timing_and_sign_hit"] or 0) for r in arrival) == 5
        recovery = get("sweep-recovery")
        assert len(recovery) == 43 and sum(bool(r["guaranteed_direction"]) for r in recovery) == 13
        assert [r["slot"] for r in recovery if r["required_for_pass"] == "1"] == ["150", "408"]
        assert all(r["hypothetical_only"] == "1" for r in recovery)
        attempts = get("carrier-test")
        assert len(attempts) == 18
        (center,) = [r for r in attempts if r["primary"] == "1"]
        assert (center["receiver"], center["offset_khz"], center["primary_pass"]) == (
            "W2NAF",
            "0",
            "0",
        )
        assert center["observed_change_mdb"] == "19356"
        assert all(not r["primary_pass"] for r in attempts if r["primary"] == "0")
        bounds = get("omitted-tones")
        assert len(bounds) == 22
        for unit in ("percent", "guards"):
            rows = [r for r in bounds if r["units"] == unit]
            assert len(rows) == 11
            assert [r["omit_first_khz"] for r in rows if r["comparison_result"] == "fits"] == ["0"]
        assert len(get("clock-schedules")) == 139
        assert len(get("clock-replays")) == 6
        assert len(get("spectral-matches")) == 8
        assert len(get("tone-lines")) == 360
        assert len(get("tone-error")) == 44
        assert len(get("tone-alignment")) == 2178
        tones = get("tone-results")
        assert len(tones) == 120
        primary = [
            r for r in tones if (r["source"], r["early"], r["guards"]) == ("W2NAF", "1", "1")
        ]
        assert len(primary) == 5
        assert sum(int(r["gain_hit"] or 0) for r in primary) == 1
        assert sum(int(r["phase_hit"] or 0) for r in primary) == 1
        bands = [r for r in get("band-support") if r["record"] == "held"]
        assert len(bands) == 76 and sum(int(r["in_example"]) for r in bands) == 25
        assert sum(r["membership"] == "exchangeable" for r in bands) == 2
        assert len(get("flash-measurements")) == 1440
        issues = get("ion-issued")
        assert len(issues) == 880
        assert sum(bool(r["MHJ45_hF2_km"]) for r in issues) == 583
        assert sum(bool(r["AL945_foF2_MHz"]) for r in issues if r["band"] == "low") == 226
        assert not any(r["source_height_km"] for r in issues if r["day"] == "2026-02-26")
        assert len(get("echo-issued")) == 146
        assert len(get("echo-lines")) == 1580
        assert len(get("echo-early")) == len(get("echo-delays")) == 159
        held = [r for r in get("echo-delays") if r["development"] == "0"]
        assert len(held) == 110
        assert sum(r["pair_status"] == "paired" for r in held) == 64
        assert sum(r["within_125_us"] == "1" for r in held) == 46
        epochs = get("echo-heights")
        assert len(epochs) == 36 and epochs[-1]["source_utc"] == ""
        pairs = [r for r in epochs if r["sounder_utc"]]
        assert len(pairs) == 35 and pairs[0]["sounder_utc"] == "2024-04-08T14:20:05Z"
        for k, result in (("two_minus_one_km", 12.045201), ("static_km", 11.465579)):
            mae = sum(abs(float(r[k]) - float(r["hmF2_km"])) for r in pairs) / len(pairs)
            assert mae == pytest.approx(result, abs=1e-6)
        assert len(get("directions")) == 16
        choices, labels = get("tokyo-choices"), get("tokyo-labels")
        assert len(choices) == len(labels) == 11512
        assert (
            sum(c["selected"] == y["winner"] for c, y in zip(choices, labels, strict=True)) == 4831
        )
        for part in ("issued", "observed"):
            assert len(get("radar-" + part)) == 14504
            assert len(get("oregon-" + part)) == 7252
        assert len(get("timing")) == 144
        assert sum(bool(r["lag_s"]) for r in get("timing")) == 48 + 41 + 15
        assert sum(int(r["positive_lead_hit"]) for r in get("crests")) == 0
        windows = get("windows")
        assert len(windows) == 176
        assert [sum(int(y[k]) for y in windows) for k in ("alert", "hit", "midpoint_hit")] == [
            81,
            28,
            31,
        ]
        intensity = get("spacing")
        assert len(intensity) == 11520
        assert sum(r["same_hit"] != "" for r in intensity) == 1170
        assert sum(r["final_hit"] != "" for r in intensity) == 1139
    with pytest.raises(FileExistsError):
        archive(out)
    assert chart() == (Path(__file__).resolve().parents[1] / "docs/timing.svg").read_text()


def test_sigmf_export_keeps_real_gaps(tmp_path):
    # A non-contiguous day with a different gap on each receiver.
    day = "2024-05-10"
    raw = np.full((1440, 10, 600), complex(np.nan, np.nan), dtype=np.complex64)
    raw[[0, 1, 10], 4] = 0.01 + 0.02j
    raw[[1, 3], 9] = 0.03 - 0.01j
    export(raw, day, tmp_path / "pair")
    start = utc(day + "T00:00:00Z")
    for name, idx, minutes in (("multiband", 4, [0, 1, 10]), ("single", 9, [1, 3])):
        frames = list(sigmf_frames(tmp_path / "pair" / name, 60))
        assert [(row[0] - start) // 60 for row in frames] == minutes
        assert np.allclose(np.stack([row[-1] for row in frames]), raw[minutes, idx])
