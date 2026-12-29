"""An offline case study built from the issued and revealed October records."""

from __future__ import annotations

import argparse
import base64
import html
import json
from pathlib import Path

from closure.geometry import Site
from closure.ring_plan import TX

from .data import EVIDENCE, HERE, ROOT
from .flash_inputs import CARRIERS, DEV, REGION, catalog, grid

ASSETS = HERE / "pulseview"


def load(name):
    return json.loads((EVIDENCE / (name + ".json")).read_bytes())


def dataset():
    data = load("flash-scores")
    raw = (EVIDENCE / "flash-measurements.csv").read_text()
    names = catalog()
    sites = {}
    for key in sorted((*DEV, *REGION, 13, 35)):
        s = Site.grid(grid(key))
        sites[str(key)] = {
            "grid": grid(key),
            "position": [s.lat, s.lon],
            "frequency": CARRIERS[Path(names[key]).stem.split("_")[-1]] / 1e6,
        }
    windows = {}
    for k in data["triggered"]:
        windows[k] = {"summary": data["triggered"][k], "labels": data["labels"][k]}
    spec = load("circles")["survey"]["assumptions"]
    return {
        "csv": raw,
        "stations": sites,
        "windows": windows,
        "sets": {
            "source": list(DEV),
            "region": list(REGION),
            "extras": [13, 35],
            "all": list(map(int, sites)),
        },
        "satellite": data["satellite"]["xrsb"],
        "map": json.loads((HERE / "coastlines.json").read_bytes()),
        "tx": {k: [v.lat, v.lon] for k, v in TX.items()},
        "order": [int(row["node"]) for row in spec["paths"]],
        "geometry": load("circle-views"),
    }


def render():
    planet = (HERE / "labview/planet.js").read_text().split("function drawPath()")[0]
    base = (HERE / "labview/base.js").read_text()
    plot = base[base.index("function canvas(") : base.index("let audioCtx")]
    js = "\n".join(
        [(ASSETS / "data.js").read_text(), plot, planet, (ASSETS / "view.js").read_text()]
    )
    font = ROOT / "src/closure/view"
    payload = json.dumps(dataset(), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    return (
        (ASSETS / "page.html")
        .read_text()
        .replace("__CSS__", (ASSETS / "event.css").read_text())
        .replace("__FONT__", base64.b64encode((font / "Geist.ttf").read_bytes()).decode())
        .replace("__OFL__", html.escape((font / "OFL.txt").read_text()).replace(" \n", "&#32;\n"))
        .replace("__CODE__", js)
        .replace("__PAYLOAD__", payload)
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    page = render()
    if args.check:
        if args.out.read_text() != page:
            raise ValueError("pulse replay is stale")
        print("PASS pulse replay")
    else:
        with args.out.open("x") as f:
            f.write(page)
        print(args.out, len(page.encode()))
