"""Audit the public 011 record with Python's standard library.

No signal-processing routines or model inversions are imported from the instrument.
The starting point is the reported per-sweep frequencies and complex coefficients.
"""

from __future__ import annotations

import argparse
import cmath
import csv
import hashlib
import json
import math
from collections import Counter
from decimal import Decimal
from itertools import permutations
from pathlib import Path
from statistics import mean, median

BASE = Path(__file__).resolve().parents[1]
DIR = BASE / "evidence"
TRAIN = "AB5YO-40m"
TEST = ("AB5YO-60m", "N5DUP-40m", "N6RFM-40m")
LINKS = (TRAIN, *TEST)
NFILES = dict(zip(LINKS, (49, 39, 32, 39), strict=True))
MODE = ("two_minus_one", "F_minus_E", "three_minus_one")
TIMERS = ("delay_us", "folded_us", "autocorrelation_us", "best_constant_us")


def expect(ok, reason):
    if not ok:
        raise ValueError(reason)


def same(a, b, tol=1e-6):
    if isinstance(a, (int, float)) and type(a) is not bool:
        expect(type(b) in (int, float) and abs(a - b) <= tol, f"numeric disagreement {a} vs {b}")
    else:
        expect(a == b, f"disagreement {a!r} vs {b!r}")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(stem):
    return json.loads((DIR / ("echo-" + stem + ".json")).read_text())


def seconds(hhmm):
    return int(hhmm[:2]) * 3600 + int(hhmm[2:]) * 60


def plan():
    """Recalculate model times via the chord law in metres, at the published heights."""
    r = 6371008.8

    # Coordinates derived directly from the 6-character public grids.
    def grid(code):
        lon = 20 * (ord(code[0]) - 65) - 180 + 2 * int(code[2]) + (ord(code[4]) - 96.5) / 12
        lat = 10 * (ord(code[1]) - 65) - 90 + int(code[3]) + (ord(code[5]) - 96.5) / 24
        return math.radians(lat), math.radians(lon)

    def angle(code):
        a, b = grid("EL09nn")
        x, y = grid(code)
        return 2 * math.asin(
            math.hypot(
                math.sin((x - a) / 2), math.sqrt(math.cos(x) * math.cos(a)) * math.sin((y - b) / 2)
            )
        )

    def one(model, h, theta):
        def leg(n, h_km):
            radius = r + 1000 * h_km
            return (
                2
                * n
                * math.hypot(
                    radius * math.cos(theta / (2 * n)) - r, radius * math.sin(theta / (2 * n))
                )
            )

        if model == "F_minus_E":
            delta = leg(1, h) - leg(1, 105)
        else:
            delta = leg(2 if model == "two_minus_one" else 3, h) - leg(1, h)
        return delta / 299.792458

    def hhmm(t):
        return f"{t // 60:02d}{t % 60:02d}"

    path = DIR / "echo-forecast.json"
    same(path.with_suffix(".sha256").read_text(), f"{sha(path)}  evidence/{path.name}\n")
    doc = load("forecast")
    for key, expected in doc["methods"].items():
        p = (BASE / key).resolve()
        expect(p.is_relative_to(BASE) and p.is_file(), "unavailable method source")
        same(sha(p), expected)
    same(sha(DIR / "echo-training.json"), doc["development_sha256"])
    source = load("training")["labels"]
    forecast = doc["forecast"]
    same(set(forecast["radios"]), set(TEST))
    same(sorted(forecast["austin"]), [hhmm(t) for t in range(860, 1211, 10)])
    a = angle("EL09mn")
    fixed = median(q["spacing_us"] for q in source.values() if q["spacing_us"] is not None)
    same(one(MODE[0], forecast["fixed_km"], a), fixed, 1e-5)
    checked = 0
    complete = 0
    book = []
    for role, cell in zip((*TEST, "AU930"), ("EL09mn", "EM02ch", "EM12jw", None), strict=True):
        if cell:
            g = forecast["radios"][role]
            rows = g["files"]
            same(g["distance_km"], angle(cell) * r / 1000)
            same(one(MODE[0], forecast["fixed_km"], angle(cell)), g["fixed_us"], 1e-5)
        else:
            rows = forecast["austin"]
        for k, v in rows.items():
            book.append((role, k))
            want = max(
                [
                    s
                    for s in source
                    if 180 <= seconds(k) - seconds(s) <= 900 and source[s]["spacing_us"] is not None
                ],
                default=None,
            )
            if want is None:
                same(v, None)
                continue
            same(v["source"], want)
            same(v["minutes"], (seconds(k) - seconds(want)) / 60)
            same(v["same_us"], source[want]["spacing_us"])
            for model in MODE:
                h = v["heights_km"][model]
                same(one(model, h, a), v["same_us"], 1e-5)
                if cell:
                    same(one(model, h, angle(cell)), v["delays_us"][model], 1e-5)
                checked += 1
            complete += 1
    with (DIR / "echo-issued.csv").open() as f:
        actual = [
            (d["receiver_band"], d["scheduled_utc"][11:16].replace(":", ""))
            for d in csv.DictReader(f)
        ]
    same(sorted(actual), sorted(book))
    same((len(book), complete, checked), (146, 142, 426))
    return {"schedules": len(book), "forecasts": complete, "inversions": checked}


def target(row):
    """Derive the published label and phase scores from Fourier coefficients."""
    ticks = []
    phases = []
    values = []
    slots = set()
    for item in row["sweeps"]:
        j = item["slot"]
        expect(j not in slots and 0 <= j < 10, "inconsistent slot")
        slots.add(j)
        tick = Decimal(str(item["start_s"])) * 8000
        expect(tick == int(tick), "off-grid template")
        ticks.append(int(tick) - (j % 5) * 6000 - (j // 5) * 32888)
        q = item["tones"]
        if q is None:
            continue
        lag = abs(q["first_hz"] - q["second_hz"]) * 100
        same(lag, q["spacing_us"])
        expect(1100 - 1e-6 <= lag <= 2800 + 1e-6, "invalid spacing")
        if q["ratio"] < 0.18:
            continue
        values.append(q["spacing_us"])
        a, b, c, d = [complex(*pair) for pair in q["relative"]]
        expect(abs(1 - b) < 1e-7, "missing normalization")
        if min(abs(a), abs(d)) >= 0.03:
            phases.append((cmath.phase(a), cmath.phase(c), cmath.phase(d)))
    expect(not ticks or max(ticks) - min(ticks) <= 400, "no feasible train anchor")
    same(len(ticks), row["matched"])
    same(len(values), row["usable"])
    start = min(ticks) - 520 if ticks else None
    same(None if start is None else start / 8000, row["train_start_s"])
    centre = median(values) if values else None
    scatter = median(abs(x - centre) for x in values) if values else None
    same(scatter, row["mad_us"])
    picked = centre if len(values) >= 4 and scatter <= 150 else None
    same(picked, row["spacing_us"])
    return picked, start, phases


def phase_score(a, c, d):
    return -0.5 * (math.cos(a + c) + math.cos(d - 2 * c))


def couplings(triples):
    correct = mean(phase_score(*v) for v in triples)
    wrong = mean(phase_score(a, c, d) for (a, _, d), (_, c, _) in permutations(triples, 2))
    return correct, wrong


def errors(values, pred, counts, threshold):
    if not values:
        same(counts, {})
        return
    same(set(pred), set(counts))
    for name, sequence in pred.items():
        signed = [x - y for x, y in zip(sequence, values, strict=True)]
        ad = list(map(abs, signed))
        expected = counts[name]
        same(mean(ad), expected["mae"])
        same(sum(e <= threshold for e in ad), expected["hits"])
        if "bias" in expected:
            same(mean(signed), expected["bias"])
            same(median(ad), expected["median_ae"])


def supported(coverage, expected, condition):
    return bool(condition) if 2 * coverage >= expected else None


def station(prefix, records, metrics, coupled):
    same(sorted(prefix), sorted(records))
    labels = {}
    shapes = []
    corr = []
    pairs = []
    status = []
    guard = []
    triple_count = 0
    for k, rec in sorted(records.items()):
        event, start, phasors = target(rec)
        labels[k] = event
        if len(phasors) >= 4:
            corr.append(couplings(phasors))
            triple_count += len(phasors)
        p = prefix[k]
        token = p["prefix"]
        rate = token["rate_hz"]
        frames = token["read_frames"]
        same(frames / rate, token["issue_s"], 1e-8)
        if "shape" in p:
            shapes.append(complex(*p["shape"]))
        if "phase_residual_fraction" in p:
            lo, hi = p["phase_residual_fraction"]
            expect(0 <= lo <= hi <= 0.5, "impossible phase fraction")
            same(p["status"] == "issued", p["mirror_height"] >= 0.05 and lo >= 0.0025)
        if p["status"] != "issued":
            status.append("not_issued")
        elif event is None:
            status.append("no_label")
        elif start * rate - frames * 8000 < 16000 * rate:
            status.append("late")
        else:
            status.append("paired")
            pairs.append(k)
            guard.append(start / 8000 - frames / rate)
    same(dict(Counter(status)), metrics["status_counts"])
    same(metrics["paired_keys"], pairs)
    same(len(pairs), metrics["paired"])
    same(min(guard, default=None), metrics["earliest_guard_s"])
    y = [labels[k] for k in pairs]
    estimates = {name: [prefix[k][name] for k in pairs] for name in TIMERS[:-1]}
    estimates[TIMERS[-1]] = [median(y)] * len(y) if y else []
    errors(y, estimates, metrics["comparisons"], 125)
    same(len(corr), coupled["files"])
    same(triple_count, coupled["sweeps"])
    if corr:
        direct, null = map(mean, zip(*corr, strict=True))
        same(direct, coupled["aligned"], 2e-7)
        same(null, coupled["unmatched"], 2e-7)
        same(
            supported(len(corr), len(labels), direct > 0.25 and direct - null > 0.20),
            coupled["passes"],
        )
    else:
        same(coupled["passes"], None)
    return labels, shapes, y, estimates


def physical(model, labels, stated):
    common = [k for k in model["files"] if labels[k] is not None and model["files"][k]]
    same(len(common), stated["paired"])
    chosen = [model["files"][k] for k in common]
    y = [labels[k] for k in common]
    pred = {m: [row["delays_us"][m] for row in chosen] for m in MODE}
    pred["copy"] = [row["same_us"] for row in chosen]
    pred["fixed_geometry"] = [model["fixed_us"]] * len(common)
    errors(y, pred, stated["comparisons"], 125)
    loss = (
        {k: mean(abs(a - b) for a, b in zip(v, y, strict=True)) for k, v in pred.items()}
        if y
        else {}
    )
    ok = loss and loss[MODE[0]] + 1e-6 < loss["fixed_geometry"]
    same(supported(len(common), len(labels), ok), stated["improves_on_static_geometry"])
    return supported(
        len(common),
        len(labels),
        loss and loss[MODE[0]] + 1e-6 < min(v for k, v in loss.items() if k != MODE[0]),
    )


def height_check(model, observations, reported):
    slots = model["austin"]
    available = {int(k): v for k, v in observations.items()}
    pairs = {}
    y = []
    for t in sorted(slots):
        row = slots[t]
        if not row:
            continue
        options = sorted(
            (abs(seconds(t) - s), s) for s in available if s >= seconds(row["source"]) + 120
        )
        if options and options[0][0] <= 300:
            h = options[0][1]
            height = available.pop(h)
            expect(100 <= height <= 650, "invalid Austin height")
            pairs[t] = {"utc_s": h, "hmF2_km": height}
            y.append(height)
    same(pairs, reported["matched"])
    same(len(pairs), reported["n"])
    methods = {m: [slots[k]["heights_km"][m] for k in pairs] for m in MODE}
    methods["fixed_km"] = [model["fixed_km"]] * len(y)
    errors(y, methods, reported["comparisons"], 40)
    loss = (
        [mean(abs(u - v) for u, v in zip(methods[m], y, strict=True)) for m in methods] if y else []
    )
    same(
        None if len(y) < 12 else loss[0] <= 40 and loss[0] + 1e-6 < min(loss[1:]),
        reported["passes"],
    )
    return len(y)


def ordered_phases(doc):
    """Compute explicit second differences of unwrapped component arguments."""
    groups = {}
    for stamp, record in doc.items():
        good = []
        for item in record["sweeps"]:
            t = item["tones"]
            if not t or t["ratio"] < 0.18:
                continue
            amps = [math.hypot(x, y) for x, y in t["relative"]]
            angles = [math.atan2(y, x) for x, y in t["relative"]]
            if min(amps[0], amps[3]) < 0.03 or amps[2] < 1e-10:
                continue
            if t["first_hz"] > t["second_hz"]:
                amps.reverse()
                angles.reverse()
            a, b, c, d = angles
            good.append(
                (math.pi + a - 2 * b + c, math.pi + d - 2 * c + b, math.pi + d - c, b - c, amps)
            )
        if len(good) >= 4:
            groups[stamp] = good
    return groups


def phase_experiment(series, stored):
    def avg(z):
        return sum(z) / len(z)

    def upper(q, x):
        _, u, _, _, amps = q
        _, b, c, d = amps
        if x >= min(b, c, d):
            return 1.0
        turn = sum(math.atan2(x, math.sqrt(m * m - x * x)) for m in (b, c, c, d))
        delta = abs(math.remainder(u - math.pi / 2, math.tau))
        return math.cos(max(0, delta - turn))

    signals = ordered_phases(series)
    same(len(signals), stored["accepted"])
    same(len(series), stored["scheduled"])
    same(set(signals), set(stored["files"]))
    if not signals:
        return None
    vectors = {}
    strict = [0, 0, 0]
    for k, good in signals.items():
        measured = stored["files"][k]
        same(len(good), measured["count"])
        low = avg([cmath.rect(1, z[0]) for z in good])
        high = avg([cmath.rect(1, z[1]) for z in good])
        offset = avg([cmath.rect(1, x[2] + y[3]) for x, y in permutations(good, 2)])
        vectors[k] = (low, high, offset)
        for n, z in zip(("lo", "hi", "unmatched"), vectors[k], strict=True):
            same(z.real, measured[n][0])
            same(z.imag, measured[n][1])
        for j, t in enumerate((0.0, 0.01, 0.03)):
            value = mean(upper(u, t) for u in good)
            same(value, measured["upper"][j])
            strict[j] += int(value < 0)
        radius = measured["sign_radius"]
        if radius > 1e-8:
            expect(mean(upper(v, radius - 1e-8) for v in good) < 0, "invalid lower arc test")
        expect(mean(upper(v, radius + 1e-8) for v in good) >= 0, "invalid upper arc test")
    same(strict, stored["negative"])
    low, high, wrong = [avg(z) for z in zip(*vectors.values(), strict=True)]
    for name, vec in (("lo", low), ("hi", high), ("unmatched", wrong)):
        for key, value in (
            ("real", vec.real),
            ("imag", vec.imag),
            ("length", abs(vec)),
            ("angle", cmath.phase(vec)),
        ):
            same(value, stored[name][key])
    return low, high, wrong, strict


def check_signed(train, labels):
    proof = load("side")
    same(sha(DIR / "echo-side.json"), (DIR / "echo-side.sha256").read_text().split()[0])
    for key, expected in proof["methods"].items():
        path = (BASE / key).resolve()
        expect(path.is_relative_to(BASE) and path.is_file(), "missing supplement method")
        same(sha(path), expected)
    _, ref, _, _ = phase_experiment(train, proof["development"])
    results = load("side-check")
    diff = []
    for k in TEST:
        check = results["groups"][k]
        summary = check["summary"]
        n = summary["accepted"]
        stats = phase_experiment(labels[k], summary)
        if 2 * n < len(labels[k]):
            same(check["passes"], None)
            same(check["checks"], None)
            continue
        low, high, wrong, strict = stats
        gap = abs(cmath.phase(high * ref.conjugate()))
        diff.append(gap)
        tests = {
            "negative": strict[0] * 5 >= 4 * n,
            "matched": abs(high) >= max(0.65, 0.25 + abs(wrong)),
            "angle": gap <= 0.20,
            "robust": strict[1] * 2 >= n,
            "direction": high.real - low.real >= 0.15,
        }
        same(all(tests.values()), check["passes"])
        same(gap, check["checks"]["angular_error_rad"])
        for name, value in tests.items():
            same(value, check["checks"][name])
    same(results["same_site"], results["groups"][TEST[0]]["passes"])
    same(results["specific"], None if len(diff) < 3 else diff[0] + 0.10 <= min(diff[1:]))
    return results["same_site"]


def verify():
    memo = plan()
    train = load("training")
    raw = load("prefix")
    named = DIR / "echo-prefix.json"
    same(named.with_suffix(".sha256").read_text(), f"{sha(named)}  evidence/{named.name}\n")
    same(raw["forecast_sha256"], sha(DIR / "echo-forecast.json"))
    duration = load("duration")
    for name, expected in duration["rules"].items():
        file = (BASE / name).resolve()
        expect(file.is_relative_to(BASE) and file.is_file(), "unavailable amendment source")
        same(sha(file), expected)
    same(duration["prefix_sha256"], sha(named))
    same(duration["frames"], 5825808)
    same(duration["rate_hz"], 48000)
    labels = load("labels")
    rejected = labels[TEST[-1]]["1642"]
    same(rejected["unavailable"], "over_duration")
    same(rejected["sweeps"], [])
    same(raw["records"][TEST[-1]]["1642"]["status"], "no_pilot")
    doc = load("scores")
    same(raw["forecast_sha256"], doc["forecast_sha256"])
    same(sha(named), doc["prefix_sha256"])
    same(set(labels), set(TEST))
    forecast = load("forecast")["forecast"]
    dev = doc["development"]
    _, base, _, _ = station(train["prefix"], train["labels"], dev["timing"], dev["coherence"])
    centre = sum(base) / len(base)
    for x, v in zip([centre.real, centre.imag], doc["shape"]["calibration"], strict=True):
        same(x, v)
    all_y = []
    all_pred = {k: [] for k in TIMERS}
    wins = 0
    coverage = True
    mode = []
    shape = {}
    shape_ok = True
    for name in TEST:
        rows = labels[name]
        same(len(rows), NFILES[name])
        m = doc["early"][name]
        stamps, signatures, y, estimate = station(
            raw["records"][name], rows, m, doc["coupling"][name]
        )
        transfer = physical(forecast["radios"][name], stamps, doc["spatial"][name])
        if name != TEST[0]:
            mode.append(transfer)
        shape[name] = median(abs(q - centre) for q in signatures) if signatures else None
        same(shape[name], doc["shape"]["groups"][name]["distance"])
        same(len(signatures), doc["shape"]["groups"][name]["n"])
        shape_ok &= 2 * len(signatures) >= len(rows)
        coverage &= 2 * len(y) >= len(rows)
        all_y.extend(y)
        for k, v in estimate.items():
            all_pred[k].extend(v)
        loss = [sum(abs(x - u) for x, u in zip(estimate[meth], y, strict=True)) for meth in TIMERS]
        if 2 * len(y) >= len(rows):
            wins += int(loss[0] < loss[3])
            same(loss[0] < loss[3], m["beats_oracle"])
            same(loss[0] < min(loss[1:3]), m["beats_both_signal_controls"])
        else:
            same(m["beats_oracle"], None)
    shape_decision = None
    if shape_ok:
        near, a, b = (shape[n] for n in TEST)
        shape_decision = near <= 0.12 and near + 0.05 <= min(a, b)
    same(shape_decision, doc["shape"]["passes"])
    same(None if None in mode else all(mode), doc["both_stations"])
    pooled = doc["primary"]
    errors(all_y, all_pred, pooled["comparisons"], 125)
    same(len(all_y), pooled["paired"])
    same(wins, pooled["groups_beating_oracle"])
    primary = None
    if coverage and len(all_y) >= 74:
        a, b = [
            sum(abs(x - u) for x, u in zip(all_pred[meth], all_y, strict=True))
            for meth in (TIMERS[0], TIMERS[-1])
        ]
        primary = 10 * a <= 9 * b and wins >= 2
    same(primary, pooled["passes"])
    n = height_check(forecast, load("austin"), doc["austin"])
    return {
        **memo,
        "groups": len(LINKS),
        "recordings": sum(NFILES.values()),
        "held_primary_pairs": len(all_y),
        "austin_matches": n,
        "held_sweeps": sum(item["matched"] for group in labels.values() for item in group.values()),
        "primary": primary,
        "same_site_phase": check_signed(train["labels"], labels),
        "original_verdicts_reproduced": True,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--forecast-only", action="store_true")
    a = p.parse_args()
    print(json.dumps(plan() if a.forecast_only else verify(), indent=2))
