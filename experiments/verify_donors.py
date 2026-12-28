"""Check hypothetical outcomes independently using the registered date matcher.

Takes an explicit list of replacements. Does not import the search or bound code.
The two illustrative datasets are kept entirely separate from recorded radar data.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from closure.exchange import combine, evaluate

from . import oregon, radars
from .data import EVIDENCE, write

PAIR = {"wal": "bks", "fhw": "fhe", "cvw": "cve"}


def accept(cases, t, donor):
    if t in cases:
        raise ValueError("duplicate donor entry")
    if donor is None or t.hour != donor.start.hour:
        raise ValueError("donor must be a supported measurement from that UTC hour")
    # Its wave structure is never used as a substitute.
    cases[t] = replace(donor, start=t, period=None, azimuth=None)


def validate():
    original = json.loads((EVIDENCE / "radar-scores.json").read_text())
    scores = json.loads((EVIDENCE / "oregon-scores.json").read_text())
    bounds = json.loads((EVIDENCE / "selection.json").read_text())
    claim = json.loads((EVIDENCE / "completion-check.json").read_text())
    src = radars.read_table((EVIDENCE / "radar-issued.csv").read_text(), radars.SOURCE)
    dst = radars.read_table((EVIDENCE / "radar-observed.csv").read_text(), radars.TARGET)
    for station, table, endpoint in [("cve", "issued", src), ("cvw", "observed", dst)]:
        groups, _, _ = oregon.decode((EVIDENCE / f"oregon-{table}.csv").read_text(), station)
        endpoint.update({(y, station): v for y, v in groups.items()})
    full = {
        site: {t: v for (yr, name), d in dst.items() if name == site for t, v in d.items()}
        for site in PAIR
    }
    codes = {}
    for name in ("oregon", "radar"):
        with (EVIDENCE / f"{name}-observed.csv").open() as f:
            for row in csv.DictReader(f):
                codes[row["site"], row["utc"]] = row["state"]
    donors = defaultdict(dict)
    flags = defaultdict(Counter)
    with (EVIDENCE / "hypothetical-donors.csv").open() as f:
        for row in csv.DictReader(f):
            site = row["radar"]
            ts = row["missing_utc"]
            t = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
            y = t.year - (t.month < 5)
            if t in full[site] or t not in src[y, PAIR[site]]:
                raise ValueError("must preserve all readings and all source exclusions")
            state = codes[site, ts]
            if state == "0" or state != row["original_status"]:
                raise ValueError("mismatched gap")
            flags[site][state] += 1
            for arm in ("low", "high"):
                d = datetime.strptime(row[f"{arm}_gain_donor_utc"], "%Y-%m-%dT%H:%M:%SZ")
                accept(donors[site, y, arm], t, full[site].get(d))
    report = {}
    for site, a in PAIR.items():
        pair = a + "-" + site
        base = scores["0"] if site == "cvw" else original["scores"][pair + "/0/0.10"]
        years = {
            int(y)
            for y, r in base["seasons"].items()
            if r["pairs"] >= 100 and r["paired_days"] >= 30
        }
        if {y for k, y, _ in donors if k == site} - years:
            raise ValueError("surprise winter outside the admitted sample")
        summary = {"original_counts": dict(flags[site])}
        for arm in ("low", "high"):
            runs = []
            for year in sorted(years):
                x = src[year, a]
                y = dst[year, site]
                add = donors[site, year, arm]
                if set(add) != set(x) - set(y):
                    raise ValueError("incomplete witness")
                z = evaluate(x, {**y, **add})
                ref = claim[pair]["seasons"][str(year)][arm]
                if (
                    z["pairs"] != ref["comparisons"]
                    or abs(z["concordance"] - ref["activity"]) > 1e-9
                    or abs(z["strength"] - ref["mean_echo"]) > 1e-9
                ):
                    raise ValueError("completed comparison mismatch")
                runs.append(z)
            s = combine(runs)
            if s["winters"] != len(years):
                raise ValueError("winter eligibility changed")
            margin = round(s["concordance"] - s["control"], 9)
            if margin < bounds[pair]["shared_floor_ppm"] / 1e6 - 2e-9:
                raise ValueError("completion contradicts the lower bound")
            summary[arm] = {
                "winters": len(years),
                "activity": s["concordance"],
                "best_rival": s["control"],
                "gain": margin,
                "completed_pairs": s["eligible_pairs"],
            }
        report[pair] = summary
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", type=Path)
    write(p.parse_args().path, validate())
