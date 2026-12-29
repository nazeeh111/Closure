"""Inputs and strict role separation for the April 2024 eclipse sounder replay."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from . import data

MANIFEST = data.HERE / "echo.json"
CAT = json.loads(MANIFEST.read_bytes())
COMMIT = "9466da06373a72e7c431eecc7589f47f90f875a8"
SOURCE = "AB5YO-40m"
RESERVED = ("AB5YO-60m", "N5DUP-40m", "N6RFM-40m")
GRIDS = {"AB5YO": "EL09mn", "N5DUP": "EM02ch", "N6RFM": "EM12jw"}
AUSTIN = "2024-04-08_AU930_AustinTX_Ionosonde_ManualScaled.csv"
TX_REF = "voicetx1_2024_eclipse_transmit_file.wav"
SWEEP = "N6RFM_10Hz_per_ms_template.wav"
REFS = {TX_REF: "fig_04/wav", SWEEP: "data/templates", AUSTIN: "data/CSVs"}
COUNTS = dict(
    zip(("reference", SOURCE, *RESERVED, "ionosonde"), (2, 49, 39, 32, 39, 1), strict=True)
)


def catalog():
    counts = Counter()
    seen = set()
    series = {role: {} for role in [SOURCE, *RESERVED]}
    for name, r in CAT.items():
        if name in REFS:
            phase = "ionosonde" if name == AUSTIN else "reference"
            folder = REFS[name]
        else:
            m = re.fullmatch(
                r"20240408\.([01]\d|2[0-3])([0-5]\d)UTC-(TX_WA5FRF_EL09nn-RX_(AB5YO|N5DUP|N6RFM)_([A-Za-z0-9]{6})-(40m|60m))\.wav",
                name,
            )
            if not m or GRIDS[m[4]] != m[5]:
                raise ValueError("unexpected sounder recording")
            phase = m[4] + "-" + m[6]
            key = m[1] + m[2]
            folder = "data/" + m[3]
            if phase not in series or key in series[phase]:
                raise ValueError("duplicate or unknown receiver epoch")
            series[phase][key] = name
        if (
            Path(name).name != name
            or r["path"] != folder + "/" + name
            or r["phase"] != phase
            or r["repo"] != "HamSCI/HF-TDOA-Frontiers-2025"
            or r["ref"] != COMMIT
            or not re.fullmatch("[a-f0-9]{40}", r["blob"])
            or r["blob"] in seen
            or not 1 <= r["bytes"] <= 16_000_000
        ):
            raise ValueError("sounder manifest conflict")
        counts[phase] += 1
        seen.add(r["blob"])
    if counts != COUNTS:
        raise ValueError("incomplete sounder partition")
    return {k: dict(sorted(files.items())) for k, files in series.items()}


def file(name, role):
    if name not in CAT or CAT[name]["phase"] != role:
        raise ValueError("wrong sounder role")
    path = data.RAW / name
    data.check(path, CAT[name])
    return path


def prepare(roles, *, offline=False, gh=False):
    catalog()
    if not roles or not set(roles) <= set(COUNTS):
        raise ValueError("unexpected roles")
    backup = data.CAT
    try:
        data.CAT = CAT
        for phase in roles:
            if offline:
                for key, r in CAT.items():
                    if r["phase"] == phase:
                        file(key, phase)
            else:
                data.download(phase, gh)
    finally:
        data.CAT = backup


def absent(roles):
    if any((data.RAW / k).exists() for k, v in CAT.items() if v["phase"] in roles):
        raise ValueError("reserved files already present")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Retrieve the public reference and development data only"
    )
    parser.add_argument("--gh", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--reference-only", action="store_true")
    args = parser.parse_args()
    prepare(
        ["reference"] if args.reference_only else ["reference", SOURCE],
        offline=args.offline,
        gh=args.gh,
    )
