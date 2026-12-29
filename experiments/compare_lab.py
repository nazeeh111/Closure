"""Construct portable, re-analyzable examples from existing public results only."""

from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path

from closure import comparison, comparison_io

from . import data, tables

FOLDER = data.ROOT / "examples" / "compare"


def clock(date):
    for d, fitted, y, a, b in list(tables.timing())[1:]:
        if d.startswith(date) and not fitted:
            yield d[11:16] + " UTC", date, d, a, b, y


def source(name):
    with (data.EVIDENCE / f"{name}.csv").open(newline="") as f:
        return list(csv.DictReader(f))


def eclipse():
    for r in source("echo-heights"):
        d = r["scheduled_utc"]
        yield d[11:16] + " UTC", "Austin", d, r["two_minus_one_km"], r["static_km"], r["hmF2_km"]


def radar():
    for a, b in zip(source("oregon-issued"), source("oregon-observed"), strict=True):
        date = a["utc"]
        if date != b["utc"] or a["site"] != "cve" or b["site"] != "cvw":
            raise ValueError("radar calendar mismatch")
        if any((p["state"] == "0") != bool(p["spectrum_per_cell"]) for p in (a, b)):
            raise ValueError("missing radar value")
        yield (
            date[:10],
            date[:7] + " " + date[11:16] + " UTC",
            date,
            a["spectrum_per_cell"],
            a["mean_strength"],
            b["spectrum_per_cell"],
        )


def cases():
    for day in (11, 10):
        date = f"2024-05-{day}"
        yield (
            f"storm-{day}",
            f"May {day} · Storm",
            f"W2NAF · May {day}, 2024",
            "HamSCI 10 MHz receiver lags after the first two hours. Compare the transferred drift model with a fixed lag. The original control uses a later availability mask. This measures relative timing retrospectively.",
            ["Drift correction", "Fixed delay", "Measured lag"],
            "s",
            "error",
            clock(date),
        )
    yield (
        "eclipse",
        "Eclipse · Austin",
        "Austin · April 8, 2024",
        "HamSCI eclipse observations. An inferred virtual height and a fixed height compete against the Austin peak-density height. These are different physical quantities. The optional calibration changes are hypothetical.",
        ["Two hops minus one", "Fixed height", "Austin hmF2"],
        "km",
        "error",
        eclipse(),
    )
    yield (
        "oregon",
        "Oregon · Radar",
        "Christmas Valley · Ten winters",
        "SuperDARN, Frissell, CC BY 4.0. Compare East spectral activity and echo intensity against West spectral activity. Pool pairs within calendar month and UTC. This sensitivity check uses all forecast pairs in each block, without the original coverage matching or equal winter weighting.",
        ["East activity", "East intensity", "West activity"],
        "",
        "rank",
        radar(),
    )


def example(key, raw, title, labels, unit, mode):
    table, _ = comparison_io.parse(raw, title=title, mode=mode, unit=unit)
    table["names"] = labels
    result = comparison.solve(table)
    if not result["scheduled"] or result["seen"] < 2:
        raise ValueError(f"unusable example {key}")
    return table, result


def build():
    for key, label, title, source_text, labels, unit, mode, rows in cases():
        buf = io.StringIO(newline="")
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(["id", "group", "utc", "forecast", "baseline", "observed"])
        writer.writerows(rows)
        raw = buf.getvalue().encode()
        table, stats = example(key, raw, title, labels, unit, mode)
        case = {"key": key, "table": table, "label": label, "source": source_text}
        yield case, stats, raw


def write(path, raw, check):
    if check:
        if path.read_bytes() != raw:
            raise ValueError(f"stale comparison file {path.name}")
    elif not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as f:
            f.write(raw)
    elif path.read_bytes() != raw:
        raise ValueError(f"choose an unused destination for changed {path.name}")


def run(*, check=False, page=None):
    examples = []
    for case, q, body in build():
        key = case["key"]
        write(FOLDER / (key + ".csv"), body, check)
        print(
            key,
            q["rows"],
            q["eligible"],
            q["seen"],
            q["scored"],
            q["scheduled"],
            q["decision"],
            flush=True,
        )
        examples.append(case)
    if page is not None:
        from closure.comparison_html import render

        write(page, render(examples, notice=(data.ROOT / "NOTICE.md").read_text()).encode(), check)
        print(page, data.digest(page))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--page", type=Path)
    args = cli.parse_args()
    run(check=args.check, page=args.page)
