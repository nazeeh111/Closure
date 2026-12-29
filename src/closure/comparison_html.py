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
    page = (ROOT / "page.html").read_text()
    pieces = {
        "FONT FACES": "\n".join(fonts),
        "STYLES": (ROOT / "styles.css").read_text(),
        "ENGINE": (ROOT / "engine.js").read_text(),
        "CLIENT": (ROOT / "client.js").read_text(),
        "LICENSES": jsdata({"font": (ROOT / "OFL.txt").read_text(), "notice": notice}),
        "EXAMPLES": jsdata(cases),
    }
    for name, body in pieces.items():
        token = "/* " + name + " */"
        if page.count(token) != 1:
            raise ValueError("bad template slot")
        page = page.replace(token, body)
    return page
