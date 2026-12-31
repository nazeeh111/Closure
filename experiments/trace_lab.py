"""Build the self-contained Sweep lab from two public issue records and derived results."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from closure import trace_web

from . import compare_lab, data


def load(stem):
    return json.loads((data.EVIDENCE / (stem + ".json")).read_bytes())


def examples():
    metrics = load("trace-panels")["sites"]
    sites = []
    for key, label, stem, selection in (
        ("MHJ45", "Millstone Hill", "trace", 108),
        ("TR169", "Tromsø", "arctic", 112),
    ):
        result = load(stem + "-outcome")
        item = trace_web.station(
            result["local"],
            metrics[key]["rows"],
            code=key,
            name=label,
            selected=selection,
            registered=True,
        )
        item["digest"] = result["local_issue"]
        item["timing"] = {
            k: v
            for k, v in result["remote" if key == "MHJ45" else "orientation"].items()
            if k != "rows"
        }
        sites.append(item)
    design = load("arctic-design")
    recovery = {
        "choices": [r for r in design["candidates"] if r["direction"]],
        "cheapest": design["plans"]["misses"]["slots"],
        "swap": design["plans"]["meets"]["slots"],
    }
    return sites, recovery


def render():
    sites, recovery = examples()
    return trace_web.render(sites, recovery=recovery, notice=(data.ROOT / "NOTICE.md").read_text())


def run(*, check=False, page=None):
    out = page or data.ROOT / "docs" / "trace.html"
    compare_lab.write(out, render().encode(), check)
    print(out, data.digest(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    p.add_argument("--page", type=Path)
    a = p.parse_args()
    run(check=a.check, page=a.page)
