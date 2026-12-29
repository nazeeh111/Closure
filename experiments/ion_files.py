"""Pinned 2026 chirp sounder and GIRO measurements with a chronological holdout."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import date, timedelta

from . import data

SOURCE = "Scranton"
TARGET = "GIRO"
COMMIT = "f522da801f468718447d0d2e17d73c7445779013"
REPO = "HamSCI/hamsci_ionosonde"
DATES = tuple((date(2026, 2, 6) + timedelta(days=i)).isoformat() for i in range(29))
FIT = DATES[:9]
HELD = DATES[9:]
MANIFEST = data.HERE / "ion.json"
CAT = json.loads(MANIFEST.read_bytes())


def validate():
    if len(CAT) != 2 * len(DATES):
        raise ValueError("incomplete chirp or reference manifest")
    for station in (SOURCE, TARGET):
        for day in DATES:
            record = CAT.get(f"{station}-{day}.csv", {})
            role = "fit" if day in FIT else "source" if station == SOURCE else "target"
            if (
                record.get("ref") != COMMIT
                or record.get("repo") != REPO
                or record.get("path") != f"{station}_data/{day}.csv"
                or record.get("phase") != role
                or not 1 <= record.get("bytes", 0) < 500_000
                or not re.fullmatch("[0-9a-f]{40}", record.get("blob", ""))
            ):
                raise ValueError("unknown sounding input")
    return dict(Counter(v["phase"] for v in CAT.values()))


def file(station, day, allowed):
    key = f"{station}-{day}.csv"
    if key not in CAT or CAT[key]["phase"] != allowed:
        raise ValueError("source outside allowed role")
    path = data.RAW / key
    data.check(path, CAT[key])
    return path


def absent(role):
    validate()
    if any((data.RAW / k).exists() for k, v in CAT.items() if v["phase"] == role):
        raise ValueError("reserved measurement already present")


def prepare(role, *, offline, gh):
    if role not in validate():
        raise ValueError("unknown stage")
    if not offline:
        original = data.CAT
        try:
            data.CAT = CAT
            data.download(role, gh)
        finally:
            data.CAT = original
    for k, rec in CAT.items():
        if rec["phase"] == role:
            data.check(data.RAW / k, rec)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Retrieve only the nine development days")
    cli.add_argument("--gh", action="store_true")
    cli.add_argument("--offline", action="store_true")
    a = cli.parse_args()
    prepare("fit", offline=a.offline, gh=a.gh)
