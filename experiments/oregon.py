"""Calendar amendment to register 008. Keep every requested slot and mark absent rows."""

from __future__ import annotations

import argparse
import csv
import io
import json
from datetime import datetime
from hashlib import sha256

from . import data, radars, twins
from .data import EVIDENCE, RAW, ROOT, digest

AMEND = EVIDENCE / "oregon-amendment.json"
PREFLIGHT = "4f746821ccc39e457de8394701e523a5d474b5b9fa7e60af056d753e842af78c"


def amendment():
    twins.check_plan(PREFLIGHT)
    return {
        "base_sha256": PREFLIGHT,
        "reason": "Missing 14 UTC records in the source archive prevented the original issue",
        "decision": "Exclude missing slots from scoring and never substitute other hours",
        "methods": {
            key: digest(ROOT / key) for key in ("experiments/oregon.py", "experiments/CALENDAR.md")
        },
    }


def check_amendment(h):
    if not h or digest(AMEND) != h or json.loads(AMEND.read_text()) != amendment():
        raise ValueError("unknown calendar adapter")


def calendar_rows(year, site, rows):
    """No interpolation, nearest-time search, substitute window or imputation."""
    rec = {}
    for v in rows:
        t = datetime.fromisoformat(v["datetime_ut"])
        if t.hour not in radars.TIMES:
            continue
        if t in rec:
            raise ValueError("duplicate slot")
        q = v["reject_code"]
        if q == "0" and v["good_period"] == "True":
            numeric = [
                format(float(v[key]), fmt)
                for key, fmt in (
                    ("orig_rti_fraction", ".8f"),
                    ("orig_rti_mean", ".8f"),
                    ("intSpect_by_rtiCnt", ".10f"),
                )
            ]
            sigma = float(v["orig_rti_std"] or "nan")
            if not -float("inf") < sigma < float("inf"):
                std = ""
            else:
                std = f"{sigma:.8f}"
            values = [*numeric, *radars.mode(v), std]
        elif q in {"1", "2", "3", "4"} and v["good_period"] == "False":
            values = [""] * 6
        else:
            raise ValueError("unknown quality state")
        rec[t] = [q, *values]
    calendar = list(radars.timeline(year))
    if not set(rec).issubset(calendar):
        raise ValueError("slot outside calendar")
    for t in calendar:
        row = rec[t] if t in rec else ["absent"] + [""] * 6
        yield [year, site, t.strftime("%Y-%m-%dT%H:%M:%SZ"), *row]


def table(site):
    buf = io.StringIO(newline="")
    out = csv.writer(buf, lineterminator="\n")
    out.writerow([*radars.COLUMNS, "echo_std"])
    for year in radars.WINTERS:
        key = radars.name(year, site)
        if twins.CAT[key]["phase"] != twins.ROLES[site]:
            raise ValueError("incorrect role")
        data.check(RAW / key, twins.CAT[key])
        with (RAW / key).open(encoding="utf-8-sig") as stream:
            rows = csv.DictReader(line for line in stream if not line.startswith("#"))
            out.writerows(calendar_rows(year, site, rows))
    return buf.getvalue()


def decode(text, site):
    """Normalize only the unavailable marker to the base reader's no-data token in memory."""
    clean = io.StringIO(newline="")
    out = csv.writer(clean, lineterminator="\n")
    counts = {str(y): 0 for y in radars.WINTERS}
    for row in csv.reader(io.StringIO(text)):
        if len(row) == 10 and row[3] == "absent":
            if any(row[4:]):
                raise ValueError("absent cannot carry data")
            counts[row[0]] += 1
            row[3] = "2"
        out.writerow(row)
    groups, sigma = twins.decode(clean.getvalue(), site)
    return groups, sigma, counts


def receipt(raw):
    groups, _, counts = decode(raw, twins.EAST)
    return {
        "plan_sha256": PREFLIGHT,
        "calendar_sha256": digest(AMEND),
        "source_sha256": sha256(raw.encode()).hexdigest(),
        "unavailable_by_winter": counts,
        "usable": sum(len(v) for v in groups.values()),
        "modes": sum(r.period is not None for v in groups.values() for r in v.values()),
        "forecast": "Larger source activity predicts larger held activity in each matched date pair",
    }


def issue(h):
    check_amendment(h)
    raw = table(twins.EAST)
    r = receipt(raw)
    radars.exclusive(twins.published_input(twins.EAST), raw)
    data.write(twins.PRED, r)
    return r


def frozen(h, sha):
    check_amendment(h)
    if not sha or digest(twins.PRED) != sha:
        raise ValueError("wrong forecast hash")
    raw = twins.published_input(twins.EAST).read_bytes().decode()
    if json.loads(twins.PRED.read_text()) != receipt(raw):
        raise ValueError("source predictions changed")
    return raw


def score(h, sha):
    raw = frozen(h, sha)
    a, sigma, east = decode(raw, twins.EAST)
    far = radars.read_table((EVIDENCE / "radar-issued.csv").read_text(), radars.SOURCE)
    observed = table(twins.WEST)
    b, _, west = decode(observed, twins.WEST)
    result = twins.results(a, b, sigma, far)
    result.update(
        issued_sha256=sha,
        target_sha256=sha256(observed.encode()).hexdigest(),
        absent_slots={twins.EAST: east, twins.WEST: west},
    )
    radars.exclusive(twins.published_input(twins.WEST), observed)
    data.write(EVIDENCE / "oregon-scores.json", result)
    return result


def check(gh=False, offline=True):
    h = (EVIDENCE / "oregon-amendment.sha256").read_text().split()[0]
    sha = (EVIDENCE / "oregon.sha256").read_text().split()[0]
    frozen(h, sha)
    if not offline:
        twins.fetch(twins.EAST, gh)
    issue(h)
    if not offline:
        twins.fetch(twins.WEST, gh)
    score(h, sha)
    print("PASS Oregon calendar and scores")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["amend", "sources", "issue", "targets", "score", "check"])
    p.add_argument("--calendar-sha")
    p.add_argument("--sha256")
    p.add_argument("--gh", action="store_true")
    a = p.parse_args()
    if a.phase == "amend":
        data.write(AMEND, amendment())
    elif a.phase == "sources":
        check_amendment(a.calendar_sha)
        twins.fetch(twins.EAST, a.gh)
    elif a.phase == "issue":
        print(issue(a.calendar_sha))
    elif a.phase == "targets":
        frozen(a.calendar_sha, a.sha256)
        twins.fetch(twins.WEST, a.gh)
    elif a.phase == "score":
        score(a.calendar_sha, a.sha256)
    else:
        check()
