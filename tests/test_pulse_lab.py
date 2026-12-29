import json

from experiments import pulse_lab
from experiments.data import ROOT


def test_public_pulse_file_embeds_complete_case_without_remote_calls():
    source = pulse_lab.render()
    assert source == (ROOT / "docs/pulse.html").read_text()
    assert "default-src 'none'" in source and "fetch(" not in source
    assert "<script src" not in source and "SIL OPEN FONT LICENSE" in source
    record = json.loads(source.split('id="pulse-data">')[1].split("</script>")[0])
    assert len(record["stations"]) == 15
    assert len(record["csv"].splitlines()) == 1441
    assert {k: len(v) for k, v in record["geometry"].items()} == {"0": 64, "10": 64, "25": 64}
    assert record["windows"]["925"]["summary"]["joint"] == {"hits": 4, "n": 6, "unknown": 1}
