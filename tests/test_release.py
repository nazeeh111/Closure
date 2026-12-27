import json
from html.parser import HTMLParser
from pathlib import Path

import pytest

from closure.report import page
from experiments.view import study

ROOT = Path(__file__).resolve().parents[1]


class Check(HTMLParser):
    def handle_starttag(self, tag, attrs):
        assert tag not in ("iframe", "object", "embed")
        assert "src" not in dict(attrs)
        if tag == "link":
            assert "href" not in dict(attrs)


def test_offline_study_from_real_outputs():
    archive = study()
    txt = page(archive)
    Check().feed(txt)
    assert "__VIEWER__" not in txt
    assert "data:font/ttf" in txt
    assert "SIL OPEN FONT LICENSE" in txt
    assert len(archive["forecasts"]) == 4
    assert len(archive["spacing"]) == 8
    for path in archive["spacing"]:
        for mode in ("same", "later"):
            series = path[mode]
            assert len(series["points"]) == series["summary"]["paired"]
            assert sum(abs(x - y) <= 0.0375 + 1e-12 for _, x, y in series["points"]) == series[
                "summary"
            ].get("hits", 0)
            assert all(0.115 < x < 4.4 and 0.115 < y < 4.4 for _, x, y in series["points"])
    assert len(archive["days"]) == 3
    assert len(archive["design"]["result"]["worlds"]) == 16
    for t in archive["days"].values():
        assert len(t["lag_s"]) == 48
        assert sum(i is not None for i in t["lag_s"]) == t["envelope_blocks"]
        assert sum(i is not None for i in t["minute_beat_hz"][120:]) == t["confirmed"]
    assert all(f["tests"]["blocks"] == 44 for f in archive["forecasts"])
    assert not any(f["positive_lead_hit"] for f in archive["forecasts"])


def test_script_end_is_not_interpreted():
    assert "</script><script>injection" not in page({"test": "</script><script>injection"})
    with pytest.raises(ValueError):
        page({"test": float("nan")})


def test_registers_unchanged():
    from experiments.data import digest
    from experiments.replication import register
    from experiments.score import verify

    (a, _), (b, _) = [
        line.split() for line in (ROOT / "evidence/commitment.sha256").read_text().splitlines()
    ]
    verify(ROOT / "evidence/forecast.json", a)
    secondary = ROOT / "evidence/pulses.json"
    assert digest(secondary) == b
    assert json.loads(secondary.read_text())["method"] == digest(ROOT / "experiments/pulses.py")
    for prefix in ("external", "band", "power"):
        x = ROOT / f"evidence/{prefix}-forecast.json"
        assert digest(x) == (ROOT / f"evidence/{prefix}.sha256").read_text().split()[0]
        for key, sha in json.loads(x.read_text())["methods"].items():
            assert digest(ROOT / key) == sha
    future = ROOT / "evidence/future.json"
    assert digest(future) == (ROOT / "evidence/future.sha256").read_text().split()[0]
    assert json.loads(future.read_text()) == register()
