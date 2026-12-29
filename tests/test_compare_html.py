import json
import re
from pathlib import Path

from closure import comparison_html, comparison_io
from closure.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_downloadable_report_escapes_all_user_strings(tmp_path):
    original = (ROOT / "examples/compare/storm-10.csv").read_bytes()
    doc, _ = comparison_io.parse(original, mode="error", unit="s")
    hostile = "</script><span>&</span><script>"
    doc["title"] = hostile
    doc["rows"][0][1] = hostile
    template = comparison_html.render(
        [{"table": doc, "label": hostile, "source": hostile}], notice=hostile
    )
    assert template.count("</script>") == 4
    assert hostile not in template
    body = re.search(
        r'<script id="seed" type="application/json">(.*?)</script>', template, re.DOTALL
    )[1]
    assert json.loads(body)[0]["table"] == doc
    assert "connect-src 'none'" in template
    assert "font/woff2;base64" in template
    assert "<script src=" not in template and "<iframe" not in template
    path = tmp_path / "report.html"
    main(
        [
            "compare",
            str(ROOT / "examples/compare/storm-10.csv"),
            "--mode",
            "error",
            "--html",
            str(path),
        ]
    )
    assert path.is_file() and "2024-05-10" in path.read_text()


def test_all_interactive_examples_generated_from_observations():
    from experiments import compare_lab

    compare_lab.run(check=True, page=ROOT / "docs/compare.html")
