import numpy as np
import pytest
from quartzlab.recording import write_bundle

from experiments.data import digest, write
from experiments.replication import issue, redact, register, score

T0 = "2027-02-13T00:00:00Z"


def file(root, carrier, time=T0, phase=0.0):
    t = np.arange(600) / 10
    x = 0.1 * np.exp(2j * np.pi * t * 0.18) + 0.17 * np.exp(-2j * np.pi * t * 0.22)
    return write_bundle(
        root,
        x * np.exp(1j * phase),
        10,
        [{"core:sample_start": 0, "core:datetime": time, "core:frequency": carrier}],
        {},
    )


def test_redaction_and_publication_order(tmp_path):
    first = file(tmp_path / "first", 3330000)
    r = redact("ohio", first)
    assert not set(r) - {"power", "source", "reference", "trial"}
    assert len(r["power"][0]) == 200 and all(v is None for v in r["power"][1:])
    redacted = tmp_path / "redacted.json"
    write(redacted, r)
    forecast = tmp_path / "forecast.json"
    f = issue(redacted)
    write(forecast, f)
    assert f["predictions"][0]["difference_hz"] == pytest.approx(0.4, abs=0.001)
    with pytest.raises(ValueError, match="not opened"):
        score(forecast, "0" * 64, tmp_path / "missing")
    changed = file(tmp_path / "different", 3330000, phase=0.3)
    with pytest.raises(ValueError, match="reference differs"):
        score(forecast, digest(forecast), changed)
    scores = score(forecast, digest(forecast), first)
    assert scores["same"]["outcome"] == scores["later"]["outcome"] == "untested"
    assert scores["later"]["paired"] == scores["same"]["hits"] == 1
    assert set(register()["predictions"]) == {"ohio", "england", "pair"}


def test_pair_and_schedule(tmp_path):
    x = file(tmp_path / "x", 10000000)
    y = file(tmp_path / "y", 10000000, phase=-0.1)
    with pytest.raises(ValueError, match="separate"):
        redact("pair", x, x)
    with pytest.raises(ValueError, match="wrong day"):
        redact("ohio", x)
    with pytest.raises(ValueError, match="wrong day"):
        redact("pair", file(tmp_path / "off", 10000000, "2027-02-14T00:00:00Z"), y)
    r = redact("pair", x, y)
    assert r["source"] != r["reference"]
    bad = tmp_path / "bad.json"
    r["power"][0] = [0.0] * 199
    write(bad, r)
    with pytest.raises(ValueError, match="expected 200"):
        issue(bad)
