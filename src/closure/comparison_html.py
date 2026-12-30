"""Pack the local comparison UI, measurements, arithmetic and font notices offline."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from .comparison_io import validate

ROOT = Path(__file__).with_name("compareview")


def jsdata(obj):
    return (
        json.dumps(obj, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def render(cases, notice=""):
    if not cases:
        raise ValueError("expected at least one table")
    for case in cases:
        validate(case["table"])
    return pack(ROOT, cases, notice)


def pack(folder, cases, notice):
    """Assemble a local instrument with shared fonts, icons and licensing."""
    fonts = []
    for face, weight, suffix in [
        ("Sans", 400, "Regular"),
        ("Sans", 500, "Medium"),
        ("Sans", 600, "SemiBold"),
        ("Mono", 400, "Regular"),
    ]:
        raw = (ROOT / f"IBMPlex{face}-{suffix}.woff2").read_bytes()
        src = base64.b64encode(raw).decode()
        fonts.append(
            f"@font-face{{font-family:'IBM Plex {face}';font-style:normal;font-weight:{weight};font-display:swap;src:url(data:font/woff2;base64,{src}) format('woff2')}}"
        )
    page = (folder / "page.html").read_text()
    styles = (ROOT / "styles.css").read_text()
    if folder != ROOT:
        shared = (ROOT / "page.html").read_text()
        part = shared[shared.index('    <svg width="0"') : shared.index('    <a href="#workspace"')]
        page = page.replace("    <!-- INSTRUMENT ICONS -->", part.rstrip())
        styles += "\n" + (folder / "styles.css").read_text()
    pieces = {
        "FONT FACES": "\n".join(fonts),
        "STYLES": styles,
        "ENGINE": (folder / "engine.js").read_text(),
        "CLIENT": (folder / "client.js").read_text(),
        "LICENSES": jsdata({"font": (ROOT / "OFL.txt").read_text(), "notice": notice}),
        "EXAMPLES": jsdata(cases),
    }
    for name, body in pieces.items():
        token = "/* " + name + " */"
        if page.count(token) != 1:
            raise ValueError("bad template slot")
        page = page.replace(token, body)
    return page
