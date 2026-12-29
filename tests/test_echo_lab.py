import html.parser
import json
import re

from experiments import echo_lab
from experiments.data import ROOT


class Elements(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.labels = set()

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if "id" in props:
            assert props["id"] not in self.ids
            self.ids.add(props["id"])
        if tag == "label" and "for" in props:
            self.labels.add(props["for"])
        assert not (
            tag in ("img", "script", "iframe", "audio", "video", "link")
            and ("src" in props or "href" in props)
        )


def test_offline_document_and_complete_waveform_replay():
    page = echo_lab.render()
    assert page == (ROOT / "docs/echo.html").read_text()
    assert "default-src 'none'" in page and "fetch(" not in page
    assert "SIL OPEN FONT LICENSE" in page
    fields = Elements()
    fields.feed(page)
    for name in ("by", "listen", "text", "number", "options", "description", "canvas"):
        assert (
            set(re.findall(r"\b" + name + r'\("([\w-]+)"', page.split("<script>")[-1]))
            <= fields.ids
        )
    assert fields.labels <= fields.ids
    meta = json.loads(page.split('id="echo-data">')[1].split("</script>")[0])
    assert len(meta["heights"]) == 36 and meta["heights"][-1]["observed"] is None
    rows = [q for role in meta["series"].values() for q in role["rows"]]
    assert len(rows) == 159
    assert sum(len(r["slots"]) for r in rows) == 1580
    held = [r for k, g in meta["series"].items() if not g["source"] for r in g["rows"]]
    assert len(held) == 110 and sum(r["pair"] == "paired" for r in held) == 64
    assert [r["key"] for r in held if r["missing"]] == ["1642"]
