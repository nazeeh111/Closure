"""Visible amendment to 010 after node 15 failed the monotonic timestamp check.

Re-use both issued methods and all thresholds. Add the originally specified
duplicate mask by sorting the one affected UTC stream in memory. Also score
without using a single measurement from that stream.
"""

from __future__ import annotations

import argparse
import csv
import json

import numpy as np

from closure.flash import Track

from . import flash_inputs as files
from . import flashes as test
from .data import EVIDENCE, ROOT, digest, write

ORIGINAL = "fe3e4cd8b42fc8426c8afa3d5d9d679ce3209fdc415ab386a195844521d51914"
AMENDED = EVIDENCE / "flash-order.json"
ORDER = EVIDENCE / "flash-order.sha256"
DROP = EVIDENCE / "flash-without-15.json"
START = 13 * 3600 + 17 * 60 + 16
STOP = 13 * 3600 + 19 * 60 + 30
KEYS = ("experiments/flash_order.py", "experiments/ORDER.md", "evidence/flash-clock.json")


def declaration():
    test.verify(ORIGINAL)
    return {
        "original": ORIGINAL,
        "rule_sha256": {k: digest(ROOT / k) for k in KEYS},
        "failed_check": "Node 15 reversed its timestamp. No score was produced.",
        "scope": "Ordered reduction at original UTC with conflicting duplicate seconds masked, plus whole-node omission on the identical six-station denominator.",
    }


def verify(sha):
    if not sha or digest(AMENDED) != sha or json.loads(AMENDED.read_bytes()) != declaration():
        raise ValueError("order amendment changed")
    return test.verify(ORIGINAL)


def unique_seconds(rows):
    by_time = {}
    conflicts = set()
    backward = []
    previous = None
    extra = 0
    for second, reading in rows:
        if previous is not None and second < previous:
            backward.append([previous, second])
        previous = second
        if second in by_time:
            extra += 1
            if reading != by_time[second]:
                conflicts.add(second)
        else:
            by_time[second] = reading
    return by_time, conflicts, backward, extra


def civil_time(label):
    if len(label) != 20 or not label.startswith("2021-10-28T") or not label.endswith("Z"):
        raise ValueError("unexpected node 15 date")
    hh, mm, ss = map(int, label[11:19].split(":"))
    if not (0 <= hh < 24 and 0 <= mm < 60 and 0 <= ss < 60):
        raise ValueError("invalid clock")
    return 3600 * hh + 60 * mm + ss


def corrected():
    try:
        files.radio(15, "radio")
    except ValueError as e:
        if str(e) != "reversed clock":
            raise
    else:
        raise ValueError("registered reader did not encounter expected failure")
    path = files.source(15, "radio")
    with path.open(encoding="utf-8-sig", newline="") as h:
        header = next(csv.reader([next(h)]))
        if not files.header_matches(header, 15, files.grid(15), "WWV10"):
            raise ValueError("node 15 identity mismatch")
        rows = csv.reader(row for row in h if row.strip() and not row.startswith("#"))
        if [s.strip() for s in next(rows)[:3]] != ["UTC", "Freq", "Vpk"]:
            raise ValueError("unexpected Grape columns")
        indexed, bad, steps, extra = unique_seconds(
            (civil_time(r[0].strip()), (float(r[1]), float(r[2]))) for r in rows
        )
    if steps != [[STOP, START]] or extra != 129 or len(indexed) != 79821:
        raise ValueError("unexpected time history")
    f = np.full(86400, np.nan)
    v = np.full(86400, np.nan)
    for t in sorted(indexed):
        if t in bad:
            continue
        frequency, voltage = indexed[t]
        if 0 < voltage < float("inf"):
            v[t] = voltage
            if abs(frequency - 10e6) < 5:
                f[t] = frequency - 10e6
    hz = np.round(files.collapse(f), 7)
    db = np.round(20 * np.log10(files.collapse(v)), 7)
    return Track(hz, db), {
        "grid": files.grid(15),
        "nominal": "WWV10",
        "repeated_rows": extra,
        "conflict_seconds": sorted(bad),
        "wrong_day": 0,
        "frequency_minutes": int(np.isfinite(hz).sum()),
        "level_minutes": int(np.isfinite(db).sum()),
    }


def run(sha, *, offline=True, gh=False):
    r = verify(sha)
    if not offline:
        for phase in ("training", "layout"):
            files.fetch(phase, gh)
    source = test.issue()
    if not offline:
        for phase in ("radio", "satellite"):
            files.fetch(phase, gh)
    trials, coverage = test.collect([k for k in files.RESERVED if k != 15], "radio")
    sat = files.satellite("satellite")
    y = {**source, **trials}
    empty = np.full(1440, np.nan)
    omitted = test.compare({**y, 15: Track(empty, empty)}, sat, r)
    y[15], coverage["15"] = corrected()
    full = test.compare(y, sat, r)
    full["held_coverage"] = coverage
    raw = test.traces(y, sat).encode()
    if test.TABLE.exists():
        if test.TABLE.read_bytes() != raw:
            raise ValueError("minute table changed")
    else:
        with test.TABLE.open("xb") as output:
            output.write(raw)
    full["traces_sha256"] = digest(test.TABLE)
    full["order_amendment"] = sha
    omitted["order_amendment"] = sha
    write(DROP, omitted)
    write(test.OUT, full)
    print("Full UTC order", full["decisions"])
    print("Without node 15", omitted["decisions"])


def check(offline=True, gh=False):
    run(ORDER.read_text().split()[0], offline=offline, gh=gh)
    print("PASS radio and satellite with published time amendment")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["declare", "score", "check"])
    p.add_argument("--sha256")
    a = p.parse_args()
    if a.stage == "declare":
        write(AMENDED, declaration())
    elif a.stage == "score":
        run(a.sha256)
    else:
        check()
