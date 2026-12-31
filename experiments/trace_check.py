"""Independent standard-library recount of register 017, with optional fresh XML reduction.

Run python -I -S experiments/trace_check.py [--raw]. No Closure imports.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction as F
from itertools import accumulate, pairwise
from pathlib import Path
from statistics import median
from xml.parsers import expat

ROOT = Path(__file__).resolve().parents[1]
FIRST = datetime(2025, 9, 2, tzinfo=UTC)


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(key):
    return json.loads((ROOT / "evidence" / (key + ".json")).read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def direction(v):
    return 0 if not v else (1 if v > 0 else -1)


def utc(k, start=FIRST):
    return (start + timedelta(minutes=15 * k)).isoformat().replace("+00:00", "Z")


def signed_word(word):
    """Compare means of the two groups, without covariance until checking compression."""
    if len(word) < 20 or max(word) - min(word) < 800000:
        return None
    positive = [x for x, y in word.items() if y == 1]
    negative = [x for x, y in word.items() if y == -1]
    rise = direction(sum(negative) * len(positive) - sum(positive) * len(negative))
    vote = direction(len(negative) - len(positive))
    label = rise or vote
    report = {
        "direction": label,
        "slope": rise,
        "vote": vote,
        "changes": 0,
        "keep": None,
        "keep_one_error": None,
    }
    if not label:
        return report
    n = len(word)
    center = F(sum(word), n) - F(1, n * (n + 1))
    votes = sorted((label * y * (center - x) for x, y in word.items()), reverse=True)
    strength = [x for x in votes if x > 0]
    total = sum(votes)
    need(total > 0, "mean contrast and sign weights disagree")
    # Test enough damage to reach a tie. A tie suppresses an alert.
    report["changes"] = next(i for i, s in enumerate(accumulate(strength), 1) if 2 * s >= total)
    # The optimal retained positives must cover more than half of the available weight.
    for losses, key in [(0, "keep"), (1, "keep_one_error")]:
        target = sum(map(abs, votes)) / 2 + sum(strength[:losses])
        report[key] = next((i for i, s in enumerate(accumulate(strength), 1) if s > target), None)
    return report


def _decode(t):
    fields = t.split()
    need(len(fields) == 3 and fields[1].startswith("-"), "station time format")
    value = datetime.fromisoformat(fields[0] + "T" + fields[-1]).replace(tzinfo=UTC)
    need(value.strftime("%j") == fields[1][1:], "day of year")
    return value


def decode(site, manifest, sha, *, numeric=False):
    """Expat event stream from one pinned file. Keep only the three measured columns."""
    spec = manifest[site]
    raw = (ROOT / "work" / "data" / Path(spec["path"]).name).read_bytes()
    need(len(raw) == spec["bytes"] and hashlib.sha256(raw).hexdigest() == sha, "input digest")
    need(
        hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == spec["blob"], "input blob"
    )
    out = {}
    block = None
    column = None
    record = []
    stamp = None
    pars = expat.ParserCreate()

    def begin(name, attr):
        nonlocal block, column, record, stamp
        if name == "SAORecord":
            need(attr["URSICode"] == site and attr["Source"] == "Ionosonde", "site")
            stamp = _decode(attr["StartTimeUTC"])
            record = []
        elif name == "Trace":
            if (
                all(
                    attr.get(k) == v
                    for k, v in (("Type", "standard"), ("Layer", "F2"), ("Polarization", "O"))
                )
                and attr.get("Multiple", "1") == "1"
            ):
                block = {}
                record.append(block)
        elif block is not None and name in ("FrequencyList", "RangeList", "TraceValueList"):
            column = attr.get("Name", name)
            if column not in ("FrequencyList", "RangeList", "Amplitude", "DopplerShift"):
                column = None
            else:
                block[column] = []

    def text(chunk):
        if column is not None:
            block[column].append(chunk)

    def end(name):
        nonlocal block, column
        column = None
        if name == "Trace":
            block = None
        if name != "SAORecord":
            return
        signs, ranges = {}, {}
        if len(record) == 1:
            z = record[0]

            def numbers(key):
                return [Decimal(x) for x in "".join(z.get(key, [])).split()]

            f, a, d, h = map(numbers, ("FrequencyList", "Amplitude", "DopplerShift", "RangeList"))
            for i, value in enumerate(f):
                if not a or a[i] <= 0:
                    continue
                hz = int(value * 1000000)
                if d and d[i] not in (0, 99):
                    signs[hz] = d[i] if numeric else direction(d[i])
                if h and 100 <= h[i] <= 900:
                    ranges[hz] = int(h[i] * 1000000)
        need(stamp not in out, "duplicate time")
        out[stamp] = (signs, ranges)

    pars.StartElementHandler = begin
    pars.CharacterDataHandler = text
    pars.EndElementHandler = end
    pars.Parse(raw, True)
    grid = []
    for j in range(384):
        t = FIRST + timedelta(minutes=15 * j)
        a = min(out, key=lambda u: (abs(t - u), u))
        if abs(t - a) <= timedelta(minutes=3):
            grid.append((a.isoformat().replace("+00:00", "Z"), *out[a]))
        else:
            grid.append((None, {}, {}))
    return grid, len(out)


def differences(g):
    result = []
    for (_, _, a), (_, _, b) in pairwise(g):
        key = a.keys() & b.keys()
        if len(key) < 16 or max(key) - min(key) < 500000:
            result.append(None)
        else:
            result.append(int(median([2 * (b[k] - a[k]) for k in key])))
    return result + [None]


def fresh(grid, deltas, start=FIRST):
    out = []
    for j, (time, word, _) in enumerate(grid):
        first = j % 96 == 0
        last = j % 96 == 95
        v = None if last else deltas[j]
        z = None if last else signed_word(word)
        out.append(
            {
                "slot": j,
                "utc": utc(j, start),
                "read_utc": time,
                "sign": z,
                "support": len(word),
                "delta": v,
                "previous": None if first else deltas[j - 1],
                "truth": None if v is None else direction(v),
                "paired": bool(v and z and z["direction"]),
            }
        )
    return out


def subset(rows):
    hits = [r["sign"]["direction"] == r["truth"] for r in rows]
    proxy = [r["sign"]["vote"] * r["truth"] for r in rows]
    return {
        "n": len(rows),
        "hits": sum(hits),
        "vote_half": len(rows) + sum(proxy),
        "positive": sum(r["truth"] == 1 for r in rows),
    }


def local(rows, start=FIRST, days=4):
    need(len(rows) == 96 * days, "local schedule length")
    for i, r in enumerate(rows):
        delta = r["delta"]
        need((r["slot"], r["utc"]) == (i, utc(i, start)), "slot identity")
        need(r["previous"] == (rows[i - 1]["delta"] if i % 96 else None), "history")
        need(r["truth"] == (direction(delta) if delta is not None else None), "range sign")
        need(r["paired"] == bool(delta and r["sign"] and r["sign"]["direction"]), "local gate")
        if i % 96 == 95:
            need(delta is None and r["sign"] is None, "boundary")
    use = [r for r in rows if r["paired"]]
    daily = [[r for r in use if r["slot"] // 96 == j] for j in range(days)]
    counts = subset(use)
    n = counts["n"]
    shifted = []
    for shift in (-12, -8, -4, 4, 8, 12):
        total = 0
        for day in daily:
            if not day:
                continue
            j = shift % len(day)
            total += sum(
                a["truth"] == b["sign"]["direction"]
                for a, b in zip(day, day[j:] + day[:j], strict=True)
            )
        shifted.append(total)
    past = [r for r in use if r["previous"]]
    correct = sum(direction(r["previous"]) == r["truth"] for r in past)
    history = n - len(past) + 2 * max(correct, len(past) - correct)
    constant = max(Counter(r["truth"] for r in use).values(), default=0)
    control = max(2 * constant, history, counts["vote_half"], int(2 * median(shifted)))
    ok = n >= 100 and sum(len(day) >= 24 for day in daily) >= 2
    return {
        "available": sum(r["support"] for r in use),
        "kept": sum(r["sign"]["keep"] for r in use),
        "days": [subset(d) for d in daily],
        "issued": sum(bool(r["sign"] and r["sign"]["direction"]) for r in rows),
        "scheduled": days * 95,
        "paired": counts,
        "pass": ok
        and F(counts["hits"], n) >= F(3, 5)
        and F(2 * counts["hits"] - control, 2 * n) >= F(1, 20),
        "supported": ok,
        "strongest_control_half": control,
        "history_half": history,
        "last_half": n - len(past) + 2 * correct,
        "shift_hits": shifted,
        "one_error": subset([r for r in use if r["sign"]["changes"] > 1]),
        "slope_only": subset([r for r in use if r["sign"]["slope"]]),
        "persistence": {**subset(past), "previous_hits": correct},
    }


def peak(x):
    if any(a is None for a in x):
        return None
    v = sorted((abs(a), j) for j, a in enumerate(x))
    return v[-1][1] if v[-1][0] > v[-2][0] else None


def remote(issued, rows, local_rows, alpena=None):
    need(len(issued) == len(rows) == 48, "remote schedule")
    fixed = [0] * 3
    hits = both = 0
    by_day = [0] * 4
    spacings = []
    zero = {"zero": 0, "one_hour": 0, "paired": 0}
    for j, (p, r) in enumerate(zip(issued, rows, strict=True)):
        n = j * 8
        need(p["slot"] == n and p["block"] == utc(n), "block time")
        need(all(p[k] == r[k] for k in p), "remote issue changed")
        if alpena is not None:
            need(p["earlier_delta"] == alpena[n : n + 3], "source changes")
        a = peak(p["earlier_delta"])
        need(a == p["choice"], "remote prediction")
        need(p["target_start"] == (utc(n + 4 + a) if a is not None else None), "target time")
        need(
            p["direction"] == (direction(p["earlier_delta"][a]) if a is not None else None),
            "source direction",
        )
        values = [x["delta"] for x in local_rows[n + 4 : n + 7]]
        b = peak(values)
        c = peak([x["delta"] for x in local_rows[n : n + 3]])
        need(
            r["target_delta"] == values and r["peak"] == b and r["same_window_peak"] == c,
            "target comparison",
        )
        need(
            r["peak_direction"] == (direction(values[b]) if b is not None else None),
            "peak direction",
        )
        good = a is not None and b is not None
        need(good == r["paired"], "remote coverage")
        if not good:
            continue
        later = datetime.fromisoformat(local_rows[n + 4]["read_utc"])
        wait = (later - datetime.fromisoformat(p["last_read"])).total_seconds()
        need(int(wait) == r["guard_s"] and wait >= 540, "station chronology")
        spacings.append(int(wait))
        fixed[b] += 1
        by_day[j // 12] += 1
        hits += a == b
        both += a == b and r["peak_direction"] == p["direction"]
        if c is not None:
            zero["paired"] += 1
            zero["one_hour"] += int(a == b)
            zero["zero"] += int(a == c)
    m = sum(fixed)
    support = m >= 16 and sum(n >= 3 for n in by_day) >= 2
    return {
        "scheduled": 48,
        "issued": sum(t["choice"] is not None for t in issued),
        "paired": m,
        "hits": hits,
        "timing_and_sign": both,
        "paired_by_day": by_day,
        "fixed_bins": fixed,
        "minimum_guard_s": min(spacings, default=None),
        "supported": support,
        "same_panel": zero,
        "pass": support and F(hits - max(fixed), m) >= F(1, 10),
    }


def audit(*, raw=False):
    p = load("trace-prediction")
    a = load("trace-local")
    r = load("trace-outcome")
    for key, value in p["inputs"].items():
        need(digest(ROOT / key) == value, "pinned input")
    for extra, tag in [(False, "predictions-017"), (True, "predictions-017a")]:
        z = load("trace-local-readback" if extra else "trace-readback")
        need(z["tag"] == tag and re.fullmatch("[a-f0-9]{40}", z["commit"]), "tag receipt")
        need(
            z["absent"]
            == (["trace-outcome.json"] if extra else ["trace-local.json", "trace-outcome.json"]),
            "order",
        )
        names = ["trace-prediction"] + (["trace-readback", "trace-local"] if extra else [])
        need(
            z["files"]
            == {f"evidence/{q}.json": digest(ROOT / "evidence" / (q + ".json")) for q in names},
            "commitments",
        )
    need(
        r["local_issue"] == digest(ROOT / "evidence/trace-local.json")
        and a["registration"]
        == r["remote_issue"]
        == digest(ROOT / "evidence/trace-prediction.json"),
        "receipts",
    )
    one, two = r["remote"], r["local"]
    scored = two["rows"]
    for q, m in zip(a["decisions"], scored, strict=True):
        need(all(m[k] == v for k, v in q.items()), "local decision")
    pilot_changes = None
    if raw:
        manifest = json.loads((ROOT / "experiments/trace.json").read_bytes())
        al, count = decode("AL945", manifest, p["pilot_sha256"])
        mh, count2 = decode("MHJ45", manifest, a["target_sha256"])
        need(count == p["pilot_records"] and count2 == a["records"], "scan counts")
        pilot_changes = differences(al)
        need(local(fresh(al, pilot_changes)) == p["pilot_local"], "pilot")
        need(fresh(mh, differences(mh)) == scored, "held frequency and sign checks")
        for b in p["arrivals"]:
            start = b["slot"]
            stamps = [s for s, *_ in al[start : start + 4] if s]
            need(max(stamps, default=None) == b["last_read"], "source timestamp")
    station = remote(p["arrivals"], one["rows"], scored, pilot_changes)
    receiver = local(scored)
    for record, check in ((one, station), (two, receiver)):
        need(check == {k: v for k, v in record.items() if k != "rows"}, "decision recount")
    return {"schema": "closure-trace-audit/1", "remote": station, "local": receiver}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", action="store_true")
    args = parser.parse_args()
    checked = audit(raw=args.raw)
    need(checked == load("trace-check"), "published audit changed")
    print(json.dumps(checked, sort_keys=True))
