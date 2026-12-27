"""Small, offline-only, inspectable measurement reports."""

from __future__ import annotations

import base64
import html
import json
from importlib.resources import files

from .inputs import utc


def page(data):
    root = files("closure").joinpath("view")

    def template(name):
        return root.joinpath(name).read_text(encoding="utf-8")

    font = base64.b64encode(root.joinpath("Geist.ttf").read_bytes()).decode()
    src = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    return (
        template("report.html")
        .replace("__FONT__", font)
        .replace("__OFL__", html.escape(template("OFL.txt")).replace(" \n", "&#32;\n"))
        .replace("__VIEWER__", template("viewer.js"))
        .replace("__OBSERVATIONS__", src)
    )


def render(plan, rows, report):
    grid = {k: [None] * plan.epochs for k in plan.paths}
    flags = {k: ["missing"] * plan.epochs for k in plan.paths}
    for row in rows:
        j = (utc(row["utc"]) - plan.start) // plan.seconds
        grid[row["path"]][j] = row["hz"]
        flags[row["path"]][j] = row["status"]
    return page(
        {"kind": "array", "plan": plan.obj, "result": report, "channels": grid, "quality": flags}
    )
