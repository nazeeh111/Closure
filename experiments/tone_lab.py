"""Package measured tones, fit thresholds and the alignment grid into an offline file."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from closure import comparison_html

from . import compare_lab, data


def load(name):
    return json.loads((data.EVIDENCE / f"{name}.json").read_bytes())


def path_example():
    forecast = load("ray-prediction")["primary"]["strict_interval"]
    raw = load("ray-outcome")
    auto = load("path-automatic")
    values = [
        {k: r[k] for k in ("khz", "predicted_mdb", "observed_mdb", "phase_error_mdeg")}
        for r in raw["outcomes"]
        if r["site"] == "target" and r["level"] == 1
    ]
    if len(values) != 3 or not all(x is not None for r in values for x in r.values()):
        raise ValueError("missing frequency test")
    a, b = auto["score"]["amplitude_ratio"]
    lo, hi = forecast
    return {
        "min": lo[0] / lo[1],
        "max": hi[0] / hi[1],
        "channels": values,
        "autoRatio": a / b,
        "brackets": [
            {k: r[k] for k in ("basis", "omit_khz", "possible", "excluded")}
            for r in load("path-study")["cases"]
            if len(r["omit_khz"]) <= 1
        ],
    }


def samples():
    prediction = load("comb-prediction")
    shift = load("tone-shift")["records"]
    scan = load("tone-scan")["records"]
    fits = load("phasor-check")["minimum_by_subset_size"]
    for key, label, name, hz, packet, tag in [
        ("w2naf", "W2NAF", "iq-b", 10, load("comb-outcome")["target"], "target"),
        ("n6gn", "N6GN", "iq-open", 15, prediction["pilot"], "pilot"),
    ]:
        limits = {}
        for field, val in fits.items():
            if field.startswith(tag + "/"):
                limits[field.split("/", 1)[1]] = val
        yield {
            "key": key,
            "label": label,
            "note": f"{hz} MHz · " + ("Prediction test" if tag == "target" else "Pilot"),
            "subtitle": f"WWV · {hz} MHz · 15 November 2021 · 19:08 UTC",
            "measurement": packet["measurement"],
            "limits": limits,
            "shift": shift[name],
            "automatic": scan[name],
            **({"copies": path_example()} if key == "w2naf" else {}),
        }
    yield {
        "key": "reference",
        "label": "Reference",
        "note": "Original test waveform",
        "subtitle": "WWV and WWVH · 48 kHz reference · No radio path",
        "measurement": prediction["source"]["measurement"],
    }


def render():
    return comparison_html.pack(
        comparison_html.ROOT.parent / "toneview",
        list(samples()),
        (data.ROOT / "NOTICE.md").read_text(),
    )


def run(*, check=False, page=None):
    out = page or data.ROOT / "docs" / "tones.html"
    compare_lab.write(out, render().encode(), check)
    print(out, data.digest(out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    p.add_argument("--page", type=Path)
    args = p.parse_args()
    run(check=args.check, page=args.page)
