"""Recount register 012 from the two CSV types with Python's standard library alone.

Reads the local archive only after verifying a completed score report and both
public records. No target observations leave the checker. Run from anywhere
with python -I -S experiments/ion_audit.py after the ordinary replay.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal as D
from functools import cache
from itertools import combinations
from math import comb
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
Q = 10**9
DAY = tuple(str(date(2026, 2, 6) + timedelta(i)) for i in range(29))
TEST = DAY[9:]
STATIONS = ("MHJ45", "AL945")
FIELDS = ("hF2", "hmF2", "foF2")
LOW = tuple(range(2, 25))  # half-hours since midnight
HIGH = tuple(range(26, 47))
SHA = {
    "method": "1ba38d7769ecf63f86ec10e5ba440aa4ab8fcb67bc96f96e21cfa915c165cf3c",
    "forecast": "9cdd45f9a252c07dfd29bc4047aea9ace5c31746cf83f16655e250172cfa23a6",
}


def equal(a, b, where):
    if a != b:
        raise ValueError(f"012 mismatch at {where}")


def rounded(n):
    """Round a number to integer billionths, with no rounding of input decimals."""
    return round(D(str(n)) * Q) if n is not None else None


def key(t):
    return f"{t // 2:02}{30 * (t % 2):02}"


def inputs():
    report = json.loads((EVIDENCE / "ion-scores.json").read_bytes())
    equal(report["schema"], "closure-ion-scores/1", "report")
    equal(set(report["results"]), set(STATIONS), "station list")
    docs = {}
    names = set()
    for name, digest in SHA.items():
        path = EVIDENCE / f"ion-{name}.json"
        payload = path.read_bytes()
        equal(hashlib.sha256(payload).hexdigest(), digest, name)
        equal(report[name + "_sha256"], digest, "completed report")
        equal(path.with_suffix(".sha256").read_text(), f"{digest}  evidence/{path.name}\n", name)
        docs[name] = json.loads(payload, parse_float=D)
        proof = json.loads((EVIDENCE / f"ion-{name}-readback.json").read_bytes())
        published = name == "forecast"
        equal(proof["tag"], "predictions-012" if published else "methods-012", name)
        equal(proof["held_source_present"], published, name)
        equal(proof["held_target_present"], False, name)
        names.update([path.name, path.with_suffix(".sha256").name])
        if published:
            names.update(["ion-issued.csv", "ion-method-readback.json"])
        equal(
            proof["fetched_sha256"],
            {
                "evidence/" + k: hashlib.sha256((EVIDENCE / k).read_bytes()).hexdigest()
                for k in names
            },
            name,
        )
    equal(docs["forecast"]["method_sha256"], SHA["method"], "forecast parent")
    for file, digest in docs["method"]["methods"].items():
        equal(hashlib.sha256((ROOT / file).read_bytes()).hexdigest(), digest, file)
    equal(docs["method"]["held_dates"], list(TEST), "test dates")
    manifest = json.loads((ROOT / "experiments/ion.json").read_bytes())
    equal(
        set(manifest),
        {f"{src}-{d}.csv" for src in ("Scranton", "GIRO") for d in DAY},
        "archive membership",
    )
    equal(set(docs["forecast"]["records"]), set(TEST), "issued dates")
    equal(set(docs["method"]["predictions"]), set(DAY[:9]), "fitted dates")
    return docs["method"], docs["forecast"], report, manifest


def table(files, station, day):
    name = f"{station}-{day}.csv"
    src = (ROOT / "work/data" / name).read_bytes()
    spec = files[name]
    equal(len(src), spec["bytes"], name)
    equal(hashlib.sha1(f"blob {len(src)}\0".encode() + src).hexdigest(), spec["blob"], name)
    return csv.DictReader(io.StringIO(src.decode("utf-8-sig")))


def seconds(iso, day):
    stamp = datetime.fromisoformat(iso)
    if stamp.tzinfo is not None:
        stamp = stamp.astimezone(UTC).replace(tzinfo=None)
    diff = stamp - datetime.fromisoformat(day)
    equal(diff.microseconds, 0, "time resolution")
    return diff.seconds if not diff.days else None


def chirps(files, day, quality):
    unique = {}
    diag = Counter()
    for row in table(files, "Scranton", day):
        diag["raw"] += 1
        time = seconds(row["utc_times"], day)
        if time is None:
            diag["other_date"] += 1
            continue
        hz = int(row["frequencies_Hz"])
        echo = row["virtual_heights_km"]
        equal(row["echo_detected"], str(bool(echo)), "detection flag")
        tick = None
        if echo:
            ticks = D(echo) * 390624 / D("299792.458")
            tick = round(ticks)
            equal(300 <= tick <= 585 and abs(ticks - tick) <= D("0.000001"), True, "delay ticks")
        if (time, hz) in unique:
            diag["repeated"] += 1
            equal(unique[time, hz], tick, "duplicate detection")
        unique[time, hz] = tick
    diag["unique"] = len(unique)
    for value in unique.values():
        if value is not None:
            diag["detections"] += 1
            if value == 300:
                diag["floor"] += 1
    equal(dict(diag), quality, day + " detection counts")
    return sorted((time, hz, k) for (time, hz), k in unique.items())


def archive(files, days, quality):
    readings = defaultdict(set)
    count = Counter()
    for day in days:
        for row in table(files, "GIRO", day):
            count["rows"] += 1
            station = row["station_id"]
            time = seconds(row["time"], day)
            equal(
                station in STATIONS and time is not None and time % 450 == 0,
                True,
                "reference clock",
            )
            address = day, station, time // 450
            if address in readings:
                count["repeated"] += 1
            cols = [row[k] for k in ("cs", "hF2", "hmF2", "fof2")]
            entry = None
            if all(cols):
                c, v, h, f = map(D, cols)
                if 0 <= c <= 100 and 100 <= v <= 650 and 100 <= h <= 650 and 1 <= f <= 25:
                    entry = c, v, h, f
            readings[address].add(entry)
    present = {}
    for addr, values in readings.items():
        equal(len(values), 1, "conflicting reference values")
        if None not in values:
            present[addr] = values.pop()
    count["physical"] = len(present)
    equal(dict(count), quality, "reference quality")

    @cache
    def aggregate(day, s, t, cs=60):
        # Index the 7.5 minute slots themselves. Half-hour t ends just before 4t+1.
        block = [present.get((day, s, u)) for u in range(4 * t + 1, 4 * t + 4)]
        good = [r for r in block if r and r[0] >= cs]
        if len(good) > 1:
            return tuple(rounded(median(r[k] for r in good)) for k in (1, 2, 3))
        return None

    return aggregate


def observation(data, t):
    last, latest, first = None, None, None
    lower = 3_500_000 if t in LOW else 7_000_000
    detections = []
    attempts = 0
    for sec, hz, tick in data:
        if sec >= 1800 * t:
            break  # Every later key is physically outside the read prefix.
        if sec < 1800 * (t - 2) or not lower <= hz <= lower + 100_000:
            continue
        last = sec
        attempts += 1
        if tick is not None:
            if first is None:
                first = sec
            latest = sec
            detections.append(D(tick))
    height = None
    if latest is not None and latest - first >= 150:
        height = median(detections) * D("299792.458") / 390624
    freq = D(len(detections)) / attempts if attempts else None
    return attempts, len(detections), last, latest, freq, height


def template(x, y):
    # Use a separate vote per date even in the three-slot fallback.
    practice = {(d, t): observation(x[d], t) for d in DAY[:9] for t in LOW + HIGH}
    result = {}
    for t in LOW + HIGH:
        near = [u for u in LOW + HIGH if abs(t - u) <= 1]

        def center(get, tick=t, nearby=near):
            raw = [get(d, tick) for d in DAY[:9]]
            seen = [v for v in raw if v is not None]
            if len(seen) < 3:
                seen = []
                for d in DAY[:9]:
                    valid = [v for u in nearby if (v := get(d, u)) is not None]
                    if valid:
                        seen.append(median(valid))
            return rounded(median(seen)) if seen else None

        base = {
            name: center(lambda d, u, j=j: practice[d, u][j])
            for j, name in [(4, "echo_fraction"), (5, "height_km")]
        }
        for s in STATIONS:
            base[s] = {
                field: center(
                    lambda d, u, i=i, station=s: D(z[i]) / Q if (z := y(d, station, u)) else None
                )
                for i, field in enumerate(FIELDS)
            }
        result[key(t)] = base
    return result


def decode_clock(raw):
    if isinstance(raw, dict):
        return {k: decode_clock(v) for k, v in raw.items()}
    return rounded(raw)


def forecast(x, d, t, clock):
    n, count, last, latest, frac, h = observation(x[d], t)
    base = clock[key(t)]
    offset = None
    if h is not None and base["height_km"] is not None:
        offset = min(max(h - D(base["height_km"]) / Q, -60), 60)
    row = {
        "attempts": n,
        "detections": count,
        "last_utc_s": last,
        "last_echo_utc_s": latest,
        "echo_fraction": rounded(frac),
        "height_km": rounded(h),
        "anomaly_km": rounded(offset),
    }
    for station in STATIONS:
        b = base[station]
        row[station] = None
        if offset is None or None in b.values():
            continue
        estimate = {
            k: round(b[k] + D(v) * Q * offset)
            for k, v in zip(FIELDS, ("0.30", "0.40", "-0.0075"), strict=True)
        }
        if t <= 22:
            future = [clock[key(t + j)][station]["hF2"] for j in range(3)]
            if None not in future:
                heights = [round(v + D("0.3") * Q * offset / (2**i)) for i, v in enumerate(future)]
                estimate["peak"] = heights.index(max(heights))
                estimate["clock_peak"] = future.index(max(future))
        row[station] = estimate
    return row


def audit_source(files, model, message):
    x = {d: chirps(files, d, (model if d in DAY[:9] else message)["source_counts"][d]) for d in DAY}
    y = archive(files, DAY[:9], model["reference_qc"])
    clock = template(x, y)
    equal(clock, decode_clock(model["reference"]), "9-day clock")
    expected = Counter()
    for entry in message["source_counts"].values():
        expected.update(entry)
    equal(
        message["detector"],
        {
            "unique_detections": expected["detections"],
            "outside": 0,
            "floor": expected["floor"],
            "inconsistent_flags": 0,
            "ambiguous": 0,
            "passes": expected["detections"] >= 500 and expected["floor"] > 0,
        },
        "grid result",
    )
    with (EVIDENCE / "ion-issued.csv").open(newline="") as f:
        readable = list(csv.reader(f))
    equal(len(readable), 881, "CSV length")
    records = {}
    rows = iter(readable[1:])
    for d in DAY:
        bundle = model["predictions"] if d in DAY[:9] else message["records"]
        equal(set(bundle[d]), {key(t) for t in LOW + HIGH}, d + " issued slots")
        for t in LOW + HIGH:
            raw = bundle[d][key(t)]
            p = forecast(x, d, t, clock)
            vals = []
            for k, v in p.items():
                if k not in STATIONS or v is None:
                    value = (
                        raw[k]
                        if k in ("attempts", "detections", "last_utc_s", "last_echo_utc_s")
                        else rounded(raw[k])
                    )
                    equal(v, value, f"{d} {key(t)} {k}")
                    vals.extend([v] if k not in STATIONS else [None] * 5)
                else:
                    equal(set(v), set(raw[k]), "forecast variables")
                    for item, amount in v.items():
                        real = raw[k][item] if "peak" in item else rounded(raw[k][item])
                        equal(amount, real, f"{d} {key(t)} {k} {item}")
                    vals.extend([v.get(item) for item in (*FIELDS, "peak", "clock_peak")])
            if d in TEST:
                label = key(t)
                row = next(rows)
                equal(
                    row[:3],
                    [d, label[:2] + ":" + label[2:] + ":00", "low" if t in LOW else "high"],
                    "CSV labels",
                )
                ints = {0, 1, 2, 3, 10, 11, 15, 16}
                found = [
                    None if a == "" else int(a) if j in ints else rounded(a)
                    for j, a in enumerate(row[3:])
                ]
                equal(vals, found, "CSV numbers")
                records[d, t] = p
    return records, clock, expected


def sgn(v):
    return (v > 0) - (v < 0)


def limits(x, y):
    """Attainable endpoints via independent steps across *measured* tie blocks.

    The upper gap optimizers can be ordered by x because the increase at each
    step is a sum of signs nondecreasing in x. The lower optimizers go in
    reverse. Any ties within one gap can be broken in that same order.
    """
    known = sorted((b, a) for a, b in zip(x, y, strict=True) if b is not None)
    hidden = [a for a, b in zip(x, y, strict=True) if b is None]
    counts = Counter(sgn((a - b) * (c - d)) for (a, c), (b, d) in combinations(known, 2))
    correct, ties, wrong = (counts[k] for k in (1, 0, -1))
    score2 = 2 * correct + ties
    n = len(known)
    low = high = score2 + comb(len(x), 2) - comb(n, 2)
    distinct = sum(a != b for a, b in combinations(hidden, 2))
    low -= distinct
    high += distinct
    for f in hidden:
        deltas = Counter()
        for h, g in known:
            deltas[h] += sgn(f - g)
        curve = [-sum(deltas.values())]
        for t in sorted(deltas):
            curve.append(curve[-1] + 2 * deltas[t])
        low += min(curve)
        high += max(curve)
    return {
        "right": correct,
        "ties": ties,
        "reversed": wrong,
        "score2": score2,
        "min2": low,
        "max2": high,
        "pairs": comb(n, 2),
        "seen": n,
        "total_pairs": comb(len(x), 2),
        "predictions": len(x),
    }


def guaranteed(x, y, i):
    before = limits(x, y)
    marks = sorted({t for t in y if t is not None})
    ranks = [None if t is None else 2 * marks.index(t) + 1 for t in y]
    spans = []
    for rank in range(2 * len(marks) + 1):
        ranks[i] = rank
        outcome = limits(x, ranks)
        spans.append(outcome["max2"] - outcome["min2"])
    return before["max2"] - before["min2"] - max(spans)


def ratio(n, d):
    return round(n / d, 9) if d else None


def tally(sets, expected, design=False):
    bucket = Counter()
    actions = []
    for t, items in sets.items():
        if not items:
            continue
        dates, x, y = zip(*items, strict=True)
        z = limits(x, y)
        bucket.update(z)
        if design and z["pairs"] != z["total_pairs"]:
            for i, value in enumerate(y):
                if value is None:
                    actions.append((-guaranteed(x, y, i), dates[i], t))
    for k, v in bucket.items():
        equal(v, expected[k], "rank " + k)
    equal(ratio(bucket["score2"], 2 * bucket["pairs"]), expected["accuracy"], "score ratio")
    den = 2 * bucket["total_pairs"]
    if den:
        equal(
            [ratio(bucket[k], den) for k in ("min2", "max2")],
            expected["completion_limits"],
            "rank limits",
        )
    if design:
        equal(len(actions), expected["candidate_recoveries"], "recovery count")
        if actions:
            neg, d, t = min(actions)
            equal(
                {
                    "date": d,
                    "issue": key(t),
                    "guaranteed_reduction2": -neg,
                    "width_reduction": ratio(-neg, den),
                },
                expected["recover"],
                "recovery action",
            )
    return bucket


def points(group):
    return sum(1 + sgn((v - w) * (x - y)) for (_, v, x), (_, w, y) in combinations(group, 2))


def rank(x, y, s, times, field, expected, dates=TEST, cs=60, design=False):
    j = FIELDS.index(field)
    records = defaultdict(list)
    det = defaultdict(list)
    full = defaultdict(list)
    n = Counter()
    for d in dates:
        for t in times:
            p = x[d, t]
            if p[s] is None:
                continue
            actual = y(d, s, t, cs)
            truth = actual[j] if actual else None
            records[t].append((d, p[s][field], truth))
            if actual:
                n[d] += 1
                h = 1 if field == "foF2" else -1
                det[t].append((d, h * p["echo_fraction"], truth))
                full[t].append((d, -h * p["height_km"], truth))
    scores = tally(records, expected, design)
    equal(sum(v >= 4 for v in n.values()), expected["days_with_four"], "number of supported dates")
    equal(
        sum(len(v) > 1 for v in det.values()),
        expected["times_with_pairs"],
        "number of supported UTCs",
    )
    occurrences = sum(map(points, det.values()))
    equal(occurrences, expected["occurrence_score2"], "detected fraction comparison")
    equal(ratio(occurrences, 2 * scores["pairs"]), expected["occurrence"], "occurrence score")
    equal(
        ratio(sum(map(points, full.values())), 2 * scores["pairs"]),
        expected["unclipped_accuracy"],
        "raw height",
    )
    return scores, occurrences, n


def errors(x, y, s, times, field, clock, expected):
    groups = defaultdict(list)
    leads = []
    i = FIELDS.index(field)
    for t in times:
        baseline = clock[key(t)][s][field]
        for d in TEST:
            target = y(d, s, t)
            if not target or baseline is None:
                continue
            seen = target[i]
            r = x[d, t]
            b = baseline - seen
            if r[s]:
                a = r[s][field] - seen
                groups["paired"].append((a, b))
                leads.append(1800 * t + 450 - r["last_echo_utc_s"])
                prev = y(d, s, t - 1)
                if prev:
                    groups["past_target_subset"].append((a, prev[i] - seen, b))
            else:
                a = b
            groups["clock_fallback"].append((a, b))
    equal(min(leads, default=None), expected["minimum_nominal_lead_seconds"], "nominal lead")
    totals = {}
    for k in ("paired", "past_target_subset", "clock_fallback"):
        rows = groups[k]
        n = len(rows)
        equal(n, expected[k]["n"], "MAE denominator")
        sums = [sum(map(abs, group)) for group in zip(*rows, strict=True)]
        totals[k] = sums
        if n:
            equal(sums, expected[k]["sum_absolute_billionths"], "absolute error sum")
            equal([ratio(v, n * Q) for v in sums], expected[k]["mae"], "absolute errors")
            equal(ratio(sum(v[0] for v in rows), n * Q), expected[k]["bias"], "bias")
    return totals["paired"]


def changes(x, y, s, expected):
    groups = defaultdict(list)
    good = set()
    for d in TEST:
        for t in LOW[3:]:
            a = x[d, t]
            b = x[d, t - 3]
            if not a[s] or not b[s]:
                continue
            u = y(d, s, t)
            v = y(d, s, t - 3)
            dh = round(D(a["height_km"] - b["height_km"]) / 1000)
            ref = None
            if u and v:
                good.add(d)
                ref = round(D(u[0] - v[0]) / 1000)
            groups[t].append((d, dh, ref))
    stats = tally(groups, expected)
    equal(len(good), expected["eligible_days"], "change days")
    verdict = (
        10 * stats["score2"] > 11 * stats["pairs"]
        if stats["pairs"] >= 100 and len(good) >= 10
        else None
    )
    equal(verdict, expected["passes"], "change test")
    return verdict


def rotations(x, y, s, expected):
    wins = eligible = 0
    outputs = []
    for lag in range(1, len(TEST)):
        original = alternate = n = 0
        shifted = TEST[lag:] + TEST[:lag]
        for t in LOW:
            same = []
            rotated = []
            for a, b in zip(TEST, shifted, strict=True):
                p, q = x[a, t][s], x[b, t][s]
                z = y(a, s, t)
                if z and p and q:
                    same.append((a, p["hF2"], z[0]))
                    rotated.append((a, q["hF2"], z[0]))
            n += comb(len(same), 2)
            original += points(same)
            alternate += points(rotated)
        if n >= 100:
            eligible += 1
            wins += 10**10 * (original - alternate) > 2 * n
        outputs.append(
            {
                "offset": lag,
                "pairs": n,
                "true": ratio(original, 2 * n),
                "shifted": ratio(alternate, 2 * n),
            }
        )
    equal(
        {"common_support": outputs, "eligible": eligible, "strict_wins": wins},
        expected,
        "rotations",
    )
    return eligible, wins


def timing(x, y, s, expected):
    counts = Counter()
    fixed = Counter()
    for t in LOW[:-2]:
        for d in TEST:
            counts["scheduled"] += 1
            p = x[d, t][s]
            if not p or "peak" not in p:
                continue
            counts["issued"] += 1
            values = [y(d, s, u) for u in range(t, t + 3)]
            if not all(values):
                continue
            order = sorted((v[0], i) for i, v in enumerate(values))
            if order[-1][0] == order[-2][0] or order[-1][0] - order[0][0] < 15 * Q:
                continue
            win = order[-1][1]
            fixed[win] += 1
            counts["paired"] += 1
            counts["peak"] += win == p["peak"]
            counts["clock"] += win == p["clock_peak"]
            counts["centre"] += win == 1
    counts["oracle_fixed"] = max(fixed.values(), default=0)
    best = max(counts["clock"], counts["centre"], counts["oracle_fixed"])
    passed = None if counts["paired"] < 70 else counts["peak"] * 20 >= best * 20 + counts["paired"]
    equal({**counts, "passes": passed}, expected, "timing")
    return passed


def deletions(x, y, s, expected):
    # Build the retained subgraphs afresh, without subtracting any daily totals.
    rows = {
        t: [(d, x[d, t][s]["hF2"], y(d, s, t)[0]) for d in TEST if x[d, t][s] and y(d, s, t)]
        for t in LOW
    }
    for k in (1, 2):
        results = []
        for skip in combinations(TEST, k):
            subsets = [[item for item in v if item[0] not in skip] for v in rows.values()]
            count = sum(comb(len(items), 2) for items in subsets)
            if count:
                results.append((sum(map(points, subsets)) / (2 * count), skip))
        equal(
            {
                "min": round(min(results)[0], 9),
                "max": round(max(results)[0], 9),
                "worst": list(min(results)[1]),
            },
            expected[str(k)],
            "omitting dates",
        )


def audit_station(x, y, s, clock, report):
    main, occ, days = rank(x, y, s, LOW, "hF2", report["low"]["hF2"]["order"], design=True)
    for label, interval in [("low", LOW), ("high", HIGH)]:
        for field in FIELDS:
            expected = report[label][field]
            if label != "low" or field != "hF2":
                rank(x, y, s, interval, field, expected["order"])
            mae = errors(x, y, s, interval, field, clock, expected["amplitude"])
            if label == "low" and field == "hF2":
                rivals = {}
                if main["seen"] >= 110 and main["pairs"] >= 300:
                    rivals = {
                        "height_beats_clock": mae[0] * 100 < 95 * mae[1],
                        "height_beats_occurrence": (main["score2"] - occ) * 100 > 4 * main["pairs"],
                    }
                equal(rivals, report["rivals"], "other predictors")
    for q, cs in zip(report["confidence"], [0, 80], strict=True):
        equal(q["minimum"], cs, "confidence")
        rank(x, y, s, LOW, "hF2", q["order"], cs=cs)
    halves = [
        rank(x, y, s, LOW, "hF2", target, dates=part)[0]
        for target, part in zip(report["halves"], (TEST[:10], TEST[10:]), strict=True)
    ]
    eligible, wins = rotations(x, y, s, report["rotations"])
    decision = None
    if (
        main["seen"] >= 110
        and main["pairs"] >= 300
        and sum(v >= 4 for v in days.values()) >= 12
        and min(h["pairs"] for h in halves) >= 40
        and eligible >= 12
    ):
        decision = (
            main["score2"] * 100 >= 116 * main["pairs"]
            and all(h["score2"] > h["pairs"] for h in halves)
            and wins * 5 >= 4 * eligible
        )
    equal(decision, report["passes"], "whole rule")
    deletions(x, y, s, report["remove_dates"])
    return {
        "primary": decision,
        "changes": changes(x, y, s, report["ninety_minutes"]),
        "peak": timing(x, y, s, report["timing"]),
        "order_score2": main["score2"],
        "order_pairs": main["pairs"],
        "limits2": [main["min2"], main["max2"]],
        "complete_pairs": main["total_pairs"],
        "common_rotations": eligible,
        "removed_date_sets": len(TEST) + comb(len(TEST), 2),
    }


def verify():
    model, forecasts, report, manifest = inputs()
    x, clock, counts = audit_source(manifest, model, forecasts)
    y = archive(manifest, TEST, report["target_qc"])
    return {
        "schema": "closure-ion-audit/1",
        "files": len(manifest),
        "held_source": dict(counts),
        "training_slots": len(DAY[:9]) * len(clock),
        "test_slots": len(x),
        "results": {s: audit_station(x, y, s, clock, report["results"][s]) for s in STATIONS},
    }


if __name__ == "__main__":
    result = verify()
    target = EVIDENCE / "ion-audit.json"
    if target.exists():
        equal(result, json.loads(target.read_bytes()), "published check")
    print(json.dumps(result, indent=2, sort_keys=True))
