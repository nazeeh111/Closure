"""After-reveal experiment. Full-calendar plans if missing selected fits could be recovered."""

from __future__ import annotations

import csv
import io

from closure import recover_cli

from . import data, season_check


def sheet():
    predictions = season_check.load("prediction")["pairs"]
    outcome = season_check.load("outcome")
    observed = {r["index"]: r["observed"] for r in outcome["measured"]}
    missing = set(outcome["missing_days"])
    label = {-1: "first", 1: "second", 0: "tie", None: "?"}
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(recover_cli.HEADER)
    for i, p in enumerate(predictions):
        cost = sum(p[key] in missing for key in ("first", "second"))
        if (i in observed) == bool(cost):
            raise ValueError("inconsistent availability")
        w.writerow(
            [
                p["first"] + "_" + p["second"],
                label[p["radar"]],
                label[p["coverage"]],
                label[observed.get(i)],
                max(1, cost),
            ]
        )
    return out.getvalue().encode()


def study():
    raw = sheet()
    if raw != recover_cli.EXAMPLE.read_bytes():
        raise ValueError("changed comparison table")
    out = recover_cli.calculate(raw)
    cert = season_check.load("check")["recovery"]["best_case"]
    for tag, row in out["design"]["certificates"].items():
        if row["cost"] != cert[tag]["days"]:
            raise ValueError("different recovery costs")
    return out


if __name__ == "__main__":
    if not recover_cli.EXAMPLE.exists():
        with recover_cli.EXAMPLE.open("xb") as f:
            f.write(sheet())
    report = study()
    data.write(data.EVIDENCE / "season-design.json", report)
    print(report["design"]["first"], report["design"]["expected"])
