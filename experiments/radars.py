"""Window transfer on unseen SuperDARN winters. Only the scorer reads target measurements."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from datetime import datetime, timedelta
from hashlib import sha256

from closure.exchange import Window, combine, evaluate

from . import data
from .data import EVIDENCE, HERE, RAW, ROOT, digest

CAT = json.loads((HERE / "radar_windows.json").read_text())
WINTERS = range(2010, 2020)
SOURCE = ("bks", "fhe")
TARGET = ("wal", "fhw")
TIMES = (14, 16, 18, 20)
OUTPUT = EVIDENCE / "radar-forecast.json"
FILES = (
    "src/closure/exchange.py",
    "experiments/RADARS.md",
    "experiments/data.py",
    "experiments/radar_windows.json",
    "experiments/radars.py",
)
COLUMNS = [
    "winter",
    "site",
    "utc",
    "state",
    "fraction",
    "mean_strength",
    "spectrum_per_cell",
    "period_min",
    "bearing_deg",
]


def name(year, site):
    return f"sdMSTIDindex_{year}1101_{year + 1}0501_{site}.csv"


def manifest():
    expected = {name(y, r) for y in WINTERS for r in SOURCE + TARGET}
    if set(CAT) != expected:
        raise ValueError("unexpected radar manifest")
    for site in SOURCE + TARGET:
        for year in WINTERS:
            p = name(year, site)
            d = CAT[p]
            if d["phase"] != ("emitters" if site in SOURCE else "reserved"):
                raise ValueError("reserved radar in the wrong phase")
            if not d["path"].endswith("/" + p):
                raise ValueError("mismatched path")


def fetch(phase, gh=False):
    manifest()
    if phase not in ("emitters", "reserved"):
        raise ValueError("unknown role")
    old = data.CAT
    try:
        data.CAT = CAT
        data.download(phase, gh)
    finally:
        data.CAT = old


def timeline(year):
    d = datetime(year, 11, 1)
    while d < datetime(year + 1, 5, 1):
        for hour in TIMES:
            yield d.replace(hour=hour)
        d += timedelta(days=1)


def mode(row):
    try:
        t, a = (float(row[k]) for k in ("sig_001_period_min", "sig_001_azm_deg"))
    except ValueError:
        return "", ""
    if not (15 <= t <= 60 and math.isfinite(a)):
        return "", ""
    return f"{t:.6f}", f"{round(a % 360, 6) % 360:.6f}"


def file_rows(year, site, role):
    if site not in (SOURCE if role == "emitters" else TARGET) or year not in WINTERS:
        raise ValueError("mismatched acquisition stage")
    k = name(year, site)
    spec = CAT[k]
    if spec["phase"] != role:
        raise ValueError("wrong radar role")
    path = RAW / k
    data.check(path, spec)
    rows = {}
    with path.open(encoding="utf-8-sig") as stream:
        for r in csv.DictReader(x for x in stream if not x.startswith("#")):
            t = datetime.fromisoformat(r["datetime_ut"])
            if t.hour not in TIMES:
                continue
            if t in rows:
                raise ValueError("duplicate window")
            state = r["reject_code"]
            if state == "0" and r["good_period"] == "True":
                fraction, strength, power = (
                    float(r[k])
                    for k in ("orig_rti_fraction", "orig_rti_mean", "intSpect_by_rtiCnt")
                )
                values = [f"{fraction:.8f}", f"{strength:.8f}", f"{power:.10f}", *mode(r)]
            elif state in {"1", "2", "3", "4"} and r["good_period"] == "False":
                values = [""] * 5
            else:
                raise ValueError("unexpected radar quality field")
            rows[t] = [state, *values]
    calendar = list(timeline(year))
    if set(rows) != set(calendar):
        raise ValueError("unexpected sequence of radar windows")
    for t in calendar:
        yield [str(year), site, t.strftime("%Y-%m-%dT%H:%M:%SZ"), *rows[t]]


def table(role):
    manifest()
    if role not in ("emitters", "reserved"):
        raise ValueError("unknown role")
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for year in WINTERS:
        for site in SOURCE if role == "emitters" else TARGET:
            writer.writerows(file_rows(year, site, role))
    return out.getvalue()


def read_table(text, sites):
    reader = csv.reader(io.StringIO(text))
    if next(reader) != COLUMNS:
        raise ValueError("wrong table format")
    result = {}
    for y in WINTERS:
        for site in sites:
            series = result[y, site] = {}
            for expected in timeline(y):
                row = next(reader, [])
                if len(row) != len(COLUMNS) or row[:3] != [
                    str(y),
                    site,
                    expected.strftime("%Y-%m-%dT%H:%M:%SZ"),
                ]:
                    raise ValueError("wrong slot or missing row")
                state, fraction, strength, power, period, azm = row[3:]
                if state == "0":
                    series[expected] = Window(
                        expected,
                        float(fraction),
                        float(strength),
                        float(power),
                        float(period) if period else None,
                        float(azm) if azm else None,
                    )
                elif state not in ("1", "2", "3", "4") or any(row[4:]):
                    raise ValueError("values for rejected windows")
    if next(reader, None) is not None:
        raise ValueError("unexpected trailing rows")
    return result


def rules():
    return {k: digest(ROOT / k) for k in FILES}


def receipt(text):
    data_rows = read_table(text, SOURCE)
    return {
        "methods": rules(),
        "site_order": list(SOURCE),
        "primary": dict(zip(SOURCE, TARGET, strict=True)),
        "power_order": "Higher source spectrum per observed cell predicts higher target value",
        "offsets_hours": [0, 4],
        "source_table_sha256": sha256(text.encode()).hexdigest(),
        "scheduled": text.count("\n") - 1,
        "source_usable": sum(len(group) for group in data_rows.values()),
        "source_modes": sum(
            v.period is not None for group in data_rows.values() for v in group.values()
        ),
    }


def exclusive(path, text):
    if path.exists():
        if path.read_bytes() != text.encode():
            raise ValueError("output changed: " + path.name)
        return
    with path.open("xb") as f:
        f.write(text.encode())


def issue():
    raw = table("emitters")
    r = receipt(raw)
    exclusive(EVIDENCE / "radar-issued.csv", raw)
    data.write(OUTPUT, r)
    return r


def verified(sha):
    if not sha or digest(OUTPUT) != sha:
        raise ValueError("unexpected receipt before opening targets")
    r = json.loads(OUTPUT.read_bytes())
    raw = (EVIDENCE / "radar-issued.csv").read_bytes().decode()
    if r != receipt(raw):
        raise ValueError("rules or issued rows changed")
    return raw


def results(left, right):
    out = {}
    for a in SOURCE:
        for b in TARGET:
            for lead, tol in [(0, 0.10), (4, 0.10), (0, 0.05), (0, 1.0)]:
                runs = {
                    str(y): evaluate(left[y, a], right[y, b], lead=lead, tolerance=tol)
                    for y in WINTERS
                }
                out[f"{a}-{b}/{lead}/{tol:.2f}"] = {
                    "seasons": runs,
                    "summary": combine(list(runs.values())),
                }
    decisions = [
        out[f"{a}-{b}/0/0.10"]["summary"]["criterion"] for a, b in zip(SOURCE, TARGET, strict=True)
    ]
    return {
        "primary_decision": False if False in decisions else True if all(decisions) else None,
        "support": {
            site: {
                str(y): {
                    "scheduled": len(list(timeline(y))),
                    "accepted": len(groups[y, site]),
                    "rejected": len(list(timeline(y))) - len(groups[y, site]),
                    "mode": sum(v.period is not None for v in groups[y, site].values()),
                }
                for y in WINTERS
            }
            for groups, sites in ((left, SOURCE), (right, TARGET))
            for site in sites
        },
        "scores": out,
    }


def score(sha):
    raw = verified(sha)
    observed = table("reserved")
    a = read_table(raw, SOURCE)
    b = read_table(observed, TARGET)
    report = results(a, b)
    report.update(
        receipt_sha256=sha,
        held_table_sha256=sha256(observed.encode()).hexdigest(),
        target_usable=sum(len(v) for v in b.values()),
        target_modes=sum(r.period is not None for v in b.values() for r in v.values()),
    )
    exclusive(EVIDENCE / "radar-observed.csv", observed)
    data.write(EVIDENCE / "radar-scores.json", report)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["sources", "issue", "targets", "score", "check"])
    p.add_argument("--sha256", help="previously published receipt digest")
    p.add_argument("--gh", action="store_true")
    args = p.parse_args()
    if args.action == "sources":
        fetch("emitters", args.gh)
    elif args.action == "issue":
        print(issue())
    elif args.action == "targets":
        verified(args.sha256)
        fetch("reserved", args.gh)
    elif args.action == "score":
        score(args.sha256)
    else:
        sha = (EVIDENCE / "radar.sha256").read_text().split()[0]
        verified(sha)
        issue()
        score(sha)
        print("PASS radar window replay")
