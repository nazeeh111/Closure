"""Standalone field lab. Draw the experiment from public measurements without a server."""

from __future__ import annotations

import argparse
import base64
import html
import json
from pathlib import Path

from closure.aliases import joint_design
from closure.geometry import BEACONS, Site
from closure.recovery import normalized

from . import clip_lab
from .data import EVIDENCE, HERE, ROOT
from .radar_lab import dataset
from .skycheck import ROUTES, sun

ASSETS = HERE / "labview"


def read(name):
    return json.loads((EVIDENCE / f"{name}.json").read_text())


def point(s):
    return [round(s.lat, 6), round(s.lon, 6)]


def routes():
    issued = read("neighbor-forecast")["cases"]
    targets = read("neighbor-scores")
    checks = read("skycheck")
    result = {}
    for key in ("netherlands", "ohio"):
        src = issued[key]
        scored = targets[key]
        name, a, b = ROUTES[key]
        meta = checks[key]
        row = {
            "tx": name,
            "sites": [src["source"], src["query"]],
            "coordinates": [point(BEACONS[name]), point(Site.grid(a)), point(Site.grid(b))],
            "km": round(meta["route"]["ray_km"], 1),
            "baseline": round(meta["route"]["grid_km"], 1),
            "grids": [a, b],
            "angles": meta["angular_margins"],
            "light": meta["illumination"],
            "common": scored["common_hits"],
            "supported": scored["common_n"],
            "future": {k: v for k, v in scored["future"].items() if k != "rows"},
            "alert_rows": [],
        }
        for y in sorted(scored["future"]["rows"], key=lambda x: x["issued_min"]):
            t = y["issued_min"]
            r = src["future"][str(t)]
            row["alert_rows"].append(
                [
                    t,
                    y["alert"],
                    r["offset_min"] if r else None,
                    y["observed"]["offset_min"] if y["observed"] else None,
                    y["event"],
                    y["hit"],
                    y["midpoint_hit"],
                ]
            )
        for feature in ("doppler", "level"):
            d = scored["comparisons"][feature]
            cases = [k for hour in d["rows"] for k in hour["independent"]]

            def traces(blocks, feat=feature):
                raw = blocks[feat]
                z = [normalized(v) for v in raw]
                return {
                    "traces": [
                        [None if y is None else round(y, 6) for y in x] if x is not None else None
                        for x in z
                    ],
                    "observed": raw,
                }

            row[feature] = {
                "ref": traces(src["reference"]),
                "target": traces(scored["target"]),
                "scores": [v["scores"] for v in cases],
                "choices": [v["choice"] for v in cases],
                "assignment": [v["joint"]["assignment"] if v["joint"] else None for v in d["rows"]],
                "result": d["independent"],
                "joint": d["joint"],
            }
        result[key] = row
    return result


def network():
    d = read("design")
    spec = d["input"]
    tx = BEACONS[spec["beacon"]]
    all_sites = joint_design(spec, all_sets=True)
    c = {}
    for r in all_sites:
        ids = "+".join(sorted(r["sites"]))
        c[ids] = [round(r["worst_alias_sigma"], 6), r["binding_pair"]]
    sites = {g: point(Site.grid(g)) for g in spec["candidates"]}
    used = {r["grid"]: point(Site.grid(r["grid"])) for r in spec["observations"]}
    alternatives = d["result"]["worlds"]
    return {
        "tx": point(tx),
        "stations": used,
        "options": sites,
        "predicted": {
            q["grid"]: [[round(r["delay_s"], 3), round(r["sigma_s"], 3)] for r in q["by_world"]]
            for q in d["result"]["ranking"]
        },
        "period": spec["period_s"],
        "measured_s": [v["delay_s"] for v in spec["observations"]],
        "worlds": [
            {k: v for k, v in r.items() if k not in ("error_s", "slowness_s_km")}
            for r in alternatives
        ],
        "sets": c,
        "best": ["+".join(sorted(r["sites"])) for r in d["bundles"]],
    }


def acknowledgment():
    lines = (ROOT / "NOTICE.md").read_text(encoding="utf-8").splitlines()
    body = " ".join(row[2:].strip() for row in lines if row.startswith("> "))
    if not body.startswith("The authors acknowledge") or not body.endswith("AGS-2426201."):
        raise ValueError("check radar acknowledgment")
    return body


def package():
    geo = json.loads((HERE / "coastlines.json").read_text())
    return {
        "map": geo,
        "route": routes(),
        "sun": [point(sun(i * 15 + 7.5)) for i in range(96)],
        "network": network(),
        "clock": read("spectra"),
        "radar": dataset(),
        "clips": clip_lab.package(),
        "credit": acknowledgment(),
    }


def render():
    record = json.dumps(package(), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    font = ROOT / "src/closure/view"
    js = "\n".join(
        (ASSETS / k).read_text()
        for k in (
            "base.js",
            "planet.js",
            "match.js",
            "clock.js",
            "network.js",
            "loss.js",
            "radar.js",
            "clips.js",
            "scores.js",
            "boot.js",
        )
    )
    return (
        (ASSETS / "page.html")
        .read_text()
        .replace("__CSS__", (ASSETS / "lab.css").read_text())
        .replace("__FONT__", base64.b64encode((font / "Geist.ttf").read_bytes()).decode())
        .replace("__OFL__", html.escape((font / "OFL.txt").read_text()).replace(" \n", "&#32;\n"))
        .replace("__SCRIPT__", js)
        .replace("__RECORD__", record)
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    text = render()
    if a.check:
        if text != a.out.read_text():
            raise ValueError("published lab is stale")
        print("PASS lab")
    else:
        with a.out.open("x", encoding="utf-8") as out:
            out.write(text)
        print(a.out, len(text.encode()))
