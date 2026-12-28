import json

import numpy as np
import pytest
from quartzlab import recording

from closure.cli import main
from closure.inputs import sigmf_frames, stamp, utc
from closure.retention import retain

START = utc("2024-01-02T15:00:00Z")


def signal(tmp_path, omit=1):
    a = (np.arange(1200) / 1200 + 0.7j) * 0.38
    a[270:280] *= 0.02
    a[850:860] *= 0.03
    caps = [
        {
            "core:datetime": stamp(START + 60 * omit * i + 60 * i),
            "core:global_index": 300 + 600 * omit * i + 600 * i,
            "core:sample_start": 600 * i,
            "core:frequency": 10e6,
        }
        for i in (0, 1)
    ]
    return recording.write_bundle(tmp_path / "receiver", a, 10, caps, {})


def test_round_trip_utc_and_raw_samples(tmp_path):
    p = signal(tmp_path)
    original = recording.load(p)
    saved = tmp_path / "picked"
    assert main(["retain", str(p), str(saved)]) == 0
    assert main(["retain", str(p), str(saved), "--verify"]) == 0
    got = recording.load(saved)
    assert len(got.samples) == 240
    clips = list(sigmf_frames(saved, 12))
    assert [t - START for t, _r, _c, _s in clips] == [24, 144]
    assert [s.clock for s in got.segments] == [540, 1740]
    for i, (_, _, hz, x) in enumerate(clips):
        assert hz == 10e6
        assert np.array_equal(x, original.read(600 * i + 240, 600 * i + 360))
    before = (saved / "signal.sigmf-data").read_bytes()
    with pytest.raises(FileExistsError):
        retain(p, saved)
    assert (saved / "signal.sigmf-data").read_bytes() == before
    (saved / "signal.sigmf-data").write_bytes(before[:-1] + bytes([before[-1] ^ 1]))
    with pytest.raises(ValueError, match="differ"):
        retain(p, saved, verify=True)


def test_keep_preserves_integer_encoding_and_skips_partial(tmp_path):
    raw = tmp_path / "input.sigmf-data"
    meta = raw.with_suffix(".sigmf-meta")
    a = np.empty((680, 2), dtype=">i2")
    a[:] = [948, -321]
    a[130:140] = [9, 1]
    a.tofile(raw)
    meta.write_text(
        json.dumps(
            {
                "global": {"core:datatype": "ci16_be", "core:sample_rate": 10},
                "captures": [
                    {
                        "core:datetime": stamp(START - 4),
                        "core:global_index": 0,
                        "core:sample_start": 0,
                        "core:frequency": 10e6,
                    }
                ],
            }
        )
    )
    to = tmp_path / "clips"
    r = retain(meta, to)
    assert r["partial_samples"] == 80
    assert r["retained_samples"] == 120
    assert recording.load(to).encoding == "ci16_be"
    assert (to / "signal.sigmf-data").read_bytes() == raw.read_bytes()[40 * 4 : 160 * 4]
    profile = to / "retention.json"
    profile.write_text("{}")
    with pytest.raises(ValueError, match="unexpected"):
        retain(meta, to, verify=True)


def test_keep_refuses_unusable_buffers_without_outputs(tmp_path):
    x = tmp_path / "samples"
    cap = {
        "core:datetime": stamp(START),
        "core:global_index": 0,
        "core:sample_start": 0,
        "core:frequency": 10e6,
    }
    p = recording.write_bundle(x, np.ones(600, complex), 10, [cap], {})
    output = tmp_path / "saved"
    with pytest.raises(ValueError, match="no complete UTC minute"):
        retain(p, output)
    assert not output.exists()
    doc = json.loads(p.read_text())
    del doc["captures"][0]["core:datetime"]
    p.write_text(json.dumps(doc))
    with pytest.raises(ValueError, match="UTC"):
        retain(p, output)
    assert not output.exists()


@pytest.mark.parametrize(
    ("key", "value", "error"),
    [
        ("core:datetime", "2024-01-02T15:00:00.000000001Z", "whole UTC"),
        ("core:global_index", 2**63 - 1, "range"),
    ],
)
def test_preflight_rejects_clock_truncation_and_overflow(tmp_path, key, value, error):
    p = signal(tmp_path)
    meta = json.loads(p.read_text())
    meta["captures"] = meta["captures"][:1]
    meta["captures"][0][key] = value
    p.write_text(json.dumps(meta))
    out = tmp_path / "picked"
    with pytest.raises(ValueError, match=error):
        retain(p, out)
    assert not out.exists()


def test_retain_tracks_skipped_whole_minutes(tmp_path):
    x = np.ones(2400, dtype=complex)
    x[31] = 0.001
    x[600:1200] = 0
    x[1220] = complex(np.nan, 1)
    cap = {
        "core:datetime": stamp(START),
        "core:frequency": 1e7,
        "core:sample_start": 0,
    }
    p = recording.write_bundle(tmp_path / "raw", x, 10, [cap], {})
    out = tmp_path / "kept"
    assert retain(p, out) == retain(p, out, verify=True)
    doc = json.loads((out / "retention.json").read_text())
    assert [f["status"] for f in doc["frames"]] == ["ok", "zero", "nonfinite", "tie"]
    assert doc["stored_samples"] == 120
    assert doc["partial_samples"] == 0
