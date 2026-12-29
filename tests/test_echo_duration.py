
import numpy as np
import pytest

from experiments import echo_duration as d


def test_cap_only_applies_to_one_frozen_identifier(monkeypatch):
    # No access to archive samples. Check exclusion and error handling.
    groups = {role: {"1413": "simulated"} for role in d.inputs.RESERVED}
    groups[d.ROLE][d.STAMP] = "long"
    calls = []
    monkeypatch.setattr(d.inputs, "catalog", lambda: groups)
    monkeypatch.setattr(d.inputs, "file", lambda k, r: k)
    monkeypatch.setattr(d.observe, "preflight", lambda *a, **kw: calls.append("preflight"))
    monkeypatch.setattr(d, "exception", lambda: calls.append("duration"))

    def measure(name):
        if name != "simulated":
            raise ValueError("unexpected measure call")
        calls.append(name)
        return {"support": True}

    monkeypatch.setattr(d.sweeps, "measure", measure)
    results = d.measure({}, replaying=False)
    assert results[d.ROLE][d.STAMP]["unavailable"] == "over_duration"
    assert results[d.ROLE][d.STAMP]["spacing_us"] is None
    assert (
        calls[0] == "preflight" and calls.count("simulated") == 3 and calls.count("duration") == 1
    )
    groups[d.ROLE]["1442"] = "another-long"
    with pytest.raises(ValueError, match="unexpected measure"):
        d.measure({}, replaying=False)


def test_offsets_on_exact_limits(monkeypatch, tmp_path):
    import wave

    file = tmp_path / "probe.wav"
    monkeypatch.setattr(d, "RATE", 8000)
    monkeypatch.setattr(d, "COUNT", 16960)
    monkeypatch.setattr(d, "LIMIT_S", 2)
    with wave.open(str(file), "wb") as stream:
        stream.setparams((1, 2, d.RATE, 0, "NONE", ""))
        stream.writeframes(np.arange(d.COUNT, dtype="<i2").tobytes())
    monkeypatch.setattr(d, "exception", lambda: file)

    def label(x):
        assert len(x) == 16000 and x[-1] == pytest.approx(x[0] + 15999 / 32768)
        return {"train_start_s": 0.125, "sweeps": [{"start_s": 0.19}], "sample": float(x[0])}

    monkeypatch.setattr(d.sweeps, "label", label)
    first, last = d.window(0), d.window(960)
    assert first["sample"] == 0 and last["sample"] == pytest.approx(960 / 32768)
    assert first["train_start_s"] == 0.125 and last["train_start_s"] == 0.245
    assert last["sweeps"][0]["start_s"] == 0.31
    with pytest.raises(ValueError):
        d.window(959)


def test_original_reader_stops_on_this_exact_header_when_present():
    path = d.inputs.data.RAW / d.inputs.catalog()[d.ROLE][d.STAMP]
    if not path.is_file():
        pytest.skip("optional archive header absent")
    assert d.exception() == path
    with pytest.raises(ValueError, match="at most two minutes"):
        d.sounder.audio(path)


def test_wrong_duration_receipt_fails_before_opening_data(monkeypatch):
    monkeypatch.setattr(d.inputs, "prepare", lambda *_a, **_k: pytest.fail("opened archive"))
    with pytest.raises(ValueError, match="receipt"):
        d.run(None, offline=True, gh=False, replaying=False)
