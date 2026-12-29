"""Single-file replay of the April eclipse radio and Austin ionosonde measurements."""

from __future__ import annotations

import argparse
import base64
import html
import json
from pathlib import Path

from closure.sweeps import compare

from .data import EVIDENCE, HERE, ROOT, digest
from .echo_files import GRIDS, RESERVED, SOURCE, catalog
from .echo_models import MODES

ASSETS = HERE / "echoview"


def load(name):
    return json.loads((EVIDENCE / (name + ".json")).read_bytes())


def dataset():
    train = load("echo-training")
    forecast = load("echo-forecast")["forecast"]
    pred = {SOURCE: train["prefix"], **load("echo-prefix")["records"]}
    labels = {SOURCE: train["labels"], **load("echo-labels")}
    scores = load("echo-scores")
    curves = load("echo-curves")["series"]
    gain = load("gain")
    native = load("envelope")
    phase = load("echo-side-check")
    series = {}
    files = catalog()
    for role in [*RESERVED, SOURCE]:
        remote = role != SOURCE
        spatial = forecast["radios"].get(role)
        sign = phase["groups"][role]["summary"] if remote else load("echo-side")["development"]
        cases = gain["series"][role]["cases"]
        checks = native["series"][role]
        rows = []
        for stamp, name in sorted(files[role].items()):
            y = labels[role][stamp]
            r = pred[role][stamp]
            first = r["prefix"]
            test = compare(r, y)
            c = curves[role][stamp]
            meta = sign["files"].get(stamp)
            slots = []
            for w in y["sweeps"]:
                key = stamp + "/" + str(w["slot"])
                q = w["tones"]
                rec = cases.get(key)
                v = checks["rows"].get(key)
                if bool(rec) != bool(v):
                    raise ValueError("two selections disagree")
                limits = None
                if v:
                    limits = [v["limit"] / native["unit"], v["frequency"], v["frequency_rate"]]
                else:
                    limits = checks["other_strong_pairs"].get(key)
                if (q is not None and q["ratio"] >= 0.18) != (limits is not None):
                    raise ValueError("missing two-tone calculation")
                fit = None
                if rec:
                    fit = [
                        rec[k] / gain["relative_residual_denominator"] for k in ("lower", "upper")
                    ]
                slots.append(
                    {
                        "i": w["slot"],
                        "start": w["start_s"],
                        "match": w["score"],
                        "spectrum": c["spectra"][str(w["slot"])],
                        "peaks": [q["first_hz"], q["second_hz"]] if q else None,
                        "ratio": q["ratio"] if q else None,
                        "us": q["spacing_us"] if q else None,
                        "bound": limits,
                        "fit": fit,
                        "phase": v["phases"] if v else None,
                    }
                )
            rows.append(
                {
                    "key": stamp,
                    "name": name,
                    "status": r["status"],
                    "end": first["issue_s"],
                    "samples": first["read_frames"],
                    "hz": first["rate_hz"],
                    "hash": first["pcm_sha256"],
                    "early": c["early"],
                    "curves": [r.get(k) for k in ("delay_us", "folded_us", "autocorrelation_us")],
                    "observed": y["spacing_us"],
                    "usable": y["usable"],
                    "mad": y["mad_us"],
                    "missing": y.get("unavailable"),
                    "guard": test["guard_s"],
                    "pair": test["status"],
                    "outer": meta["hi"] if meta else None,
                    "spatial": spatial["files"][stamp] if spatial else None,
                    "slots": slots,
                }
            )
        series[role] = {
            "source": not remote,
            "rows": rows,
            "grid": GRIDS[role.split("-")[0]],
            "fixed": spatial["fixed_us"] if spatial else None,
            "km": spatial["distance_km"] if spatial else forecast["source_distance_km"],
        }
    heights = []
    for k, r in sorted(forecast["austin"].items()):
        match = scores["austin"]["matched"].get(k)
        heights.append(
            {
                "key": k,
                "source": r["source"] if r else None,
                "observed": match["hmF2_km"] if match else None,
                "seconds": match["utc_s"] if match else None,
                "models": [r["heights_km"][mode] for mode in MODES] if r else None,
                "delay": r["same_us"] if r else None,
            }
        )
    return {
        "series": series,
        "heights": heights,
        "static": forecast["fixed_km"],
        "calibration": load("phase-certificate"),
        "signs": load("phase-selection")["sensitivity"],
        "sha": {
            s: digest(EVIDENCE / (s + ".json"))
            for s in ["echo-forecast", "echo-prefix", "echo-side", "echo-duration"]
        },
        "files": {
            s: (EVIDENCE / ("echo-" + s + ".csv")).read_text() for s in ("delays", "heights")
        },
    }


def render():
    base = (HERE / "labview/base.js").read_text()
    plot = base[base.index("function canvas(") : base.index("let audioCtx")]
    js = "\n".join([(ASSETS / "data.js").read_text(), plot, (ASSETS / "view.js").read_text()])
    font = ROOT / "src/closure/view"
    payload = json.dumps(dataset(), separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    return (
        (ASSETS / "page.html")
        .read_text()
        .replace("__CSS__", (ASSETS / "echo.css").read_text())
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
    doc = render()
    if args.check:
        if args.out.read_bytes() != doc.encode():
            raise ValueError("stale echo lab")
        print("PASS echo lab")
    else:
        with args.out.open("x") as f:
            f.write(doc)
        print(args.out, len(doc.encode()))
