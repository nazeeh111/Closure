"""Precommit envelope-only clip decisions before reading reserved Tokyo frequency files."""

from __future__ import annotations

import argparse
import csv
import io
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256

import numpy as np

from closure.buffer import certify, priority, rolling_bounds, roughness, tile

from . import data
from .data import EVIDENCE, HERE, RAW, ROOT, digest, write

CAT = json.loads((HERE / "tokyo.json").read_text())
TRIAL = range(1, 3)
TEST = range(3, 11)
FIRST = 12
WINDOWS = 1439
END = FIRST + 60 * WINDOWS
SPAN = slice(FIRST, END)
PAYLOAD = EVIDENCE / "tokyo-choices.csv"
COMMIT = EVIDENCE / "tokyo-forecast.json"
FIELDS = [
    "selected",
    "weak_mean",
    "weak_middle",
    "inverse_4s",
    "inverse_square",
    "coldest_second",
    "weakest_single",
    "level_swing",
    "inverse_curvature",
]
HASHED = [
    "src/closure/buffer.py",
    "experiments/tokyo.py",
    "experiments/tokyo.json",
    "experiments/data.py",
    "experiments/TOKYO.md",
]


def catalog():
    out = {}
    for name, spec in CAT.items():
        stem = name.split("__")[-1]
        date = datetime.strptime(stem[:10], "%Y-%m-%d") + timedelta(days=1)
        if date.year != 2021 or date.month != 12 or not 1 <= date.day <= 10:
            raise ValueError("unexpected recording date")
        kind = stem.split("-")[-1][:-4]
        if (
            kind not in ("ampl", "freq")
            or (date.day, kind) in out
            or not spec["path"].endswith("/" + name)
        ):
            raise ValueError("wrong or duplicate channel")
        phase = "trial" if date.day in TRIAL else ("level" if kind == "ampl" else "hidden")
        if spec["phase"] != phase:
            raise ValueError("wrong Tokyo partition")
        out[date.day, kind] = name
    if len(out) != 20:
        raise ValueError("incomplete Tokyo catalog")
    return out


def fetch(phase, gh=False):
    catalog()
    if phase not in ("level", "hidden", "trial"):
        raise ValueError("bad input stage")
    old = data.CAT
    try:
        data.CAT = CAT
        data.download(phase, gh)
    finally:
        data.CAT = old


def load(day, kind, role):
    key = catalog()[day, kind]
    if CAT[key]["phase"] != role:
        raise ValueError("channel is withheld")
    path = RAW / key
    data.check(path, CAT[key])
    t, x = np.loadtxt(path, unpack=True)
    origin = datetime(2021, 12, day, tzinfo=UTC).timestamp()
    if (
        len(t) != 86402
        or not np.isfinite(t).all()
        or not np.isfinite(x).all()
        or abs(t[0] - origin) > 15
        or np.any(np.abs(np.diff(t) - 1) > 0.001)
        or np.max(np.abs(t - np.linspace(t[0], t[-1], len(t)))) > 3e-6
    ):
        raise ValueError("unexpected Tokyo data sampling")
    return t, x


def design(db):
    amp = 10 ** (db[:END] / 20)
    error = 5.0001e-9 + amp * 5.8e-8
    z, lo, hi = rolling_bounds(amp, error)
    scale = tile(amp[SPAN])[:, :, :, -1]
    chosen, robust = certify(z[SPAN], lo[SPAN], hi[SPAN], scale)
    x = tile(z[SPAN])
    floor = np.maximum(x, 0.01 * scale[..., None])
    weight = np.array([1.0, 4.0, 1.0])
    p = priority(z[SPAN], scale)
    ordered = np.sort(p, axis=1)
    inverse = scale**-2
    estimates = [
        chosen,
        scale.mean(axis=2).argmin(axis=1),
        scale[..., 1].argmin(axis=1),
        (weight / scale).sum(axis=2).argmax(axis=1),
        (weight * inverse).sum(axis=2).argmax(axis=1),
        floor[:, :, 1].min(axis=2).argmin(axis=1),
        floor.min(axis=(2, 3)).argmin(axis=1),
        np.ptp(scale, axis=2).argmax(axis=1),
        abs(inverse[..., 0] - 2 * inverse[..., 1] + inverse[..., 2]).argmax(axis=1),
    ]
    return np.stack([*estimates, robust, ordered[:, -1] == ordered[:, -2]], axis=1).astype(int)


def inputs(days):
    buf = io.StringIO(newline="")
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["day", "minute", "start_unix_s", *FIELDS, "certified", "tie"])
    for day in days:
        t, db = load(day, "ampl", "trial" if day in TRIAL else "level")
        pred = design(db)
        for i, x in enumerate(pred):
            out.writerow([day, i, f"{t[FIRST + i * 60]:.6f}", *x])
    return buf.getvalue()


def parse(text, days):
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames != ["day", "minute", "start_unix_s", *FIELDS, "certified", "tie"]:
        raise ValueError("unexpected columns")
    series = {}
    for day in days:
        rows = []
        for k in range(WINDOWS):
            d = next(reader, None)
            if not d or int(d["day"]) != day or int(d["minute"]) != k:
                raise ValueError("shifted or missing prediction")
            ix = [int(d[f]) for f in FIELDS]
            flags = [int(d[k]) for k in ("certified", "tie")]
            if not all(0 <= p < 5 for p in ix) or any(v not in (0, 1) for v in flags):
                raise ValueError("out of range")
            rows.append([float(d["start_unix_s"]), *ix, *flags])
        series[day] = np.array(rows)
    if next(reader, None):
        raise ValueError("extra predictions")
    return series


def receipt(text):
    pred = parse(text, TEST)
    return {
        "rules": {k: digest(ROOT / k) for k in HASHED},
        "data_sha256": sha256(text.encode()).hexdigest(),
        "records": WINDOWS * len(TEST),
        "certified": sum(int(x[:, -2].sum()) for x in pred.values()),
        "days": list(TEST),
        "clip_seconds": 12,
        "unit": "Nominal one-second blocks after skipping the first twelve source rows",
        "purpose": "Store one of five clips per buffered minute for a large frequency second difference",
    }


def write_text(path, text):
    if path.exists():
        if path.read_bytes() != text.encode():
            raise ValueError("changed file " + path.name)
        return
    with path.open("xb") as f:
        f.write(text.encode())


def issue():
    text = inputs(TEST)
    doc = receipt(text)
    write_text(PAYLOAD, text)
    write(COMMIT, doc)


def verify(sha):
    if not sha or digest(COMMIT) != sha:
        raise ValueError("invalid receipt before accessing frequency")
    text = PAYLOAD.read_bytes().decode()
    if receipt(text) != json.loads(COMMIT.read_text()):
        raise ValueError("selection rule or issued table changed")
    return text


def separated_labels(microhz):
    """Strict inequality remains exact even at a margin of 672 microhertz."""
    if microhz.dtype != np.int64:
        raise ValueError("integer microhertz required")
    order = np.sort(microhz, axis=1)
    return order[:, -1] - order[:, -2] > 2 * 16 * 21


def result_day(p, microhz):
    if microhz.shape != (WINDOWS, 5):
        raise ValueError("unexpected frequency grid")
    winners = microhz.argmax(axis=1)
    rows = np.arange(len(p))
    keys = p[:, 1:-2].astype(int)
    best = keys[:, 0]
    correct = best == winners
    separated = separated_labels(microhz)
    cert = p[:, -2].astype(bool)
    options = {k: int(np.sum(keys[:, i] == winners)) for i, k in enumerate(FIELDS)}
    leads = {str(k): int(np.sum(best[:-k] == winners[k:])) for k in (1, 2, 5)}
    offsets = {str(k): int(np.sum((best + k) % 5 == winners)) for k in range(1, 5)}
    robust = separated & cert
    consecutive = [correct[q : q + 60] for q in range(0, WINDOWS, 60)]
    counts = np.bincount(winners, minlength=5)
    picked = microhz[rows, best]
    total = int(np.sum(microhz))
    if not total > 0:
        raise ValueError("all differences vanish")
    return {
        "n": len(rows),
        "matches": options,
        "rotations": offsets,
        "most_common_position": int(np.max(counts)),
        "position_counts": counts.tolist(),
        "future_matches": leads,
        "certified": int(cert.sum()),
        "both_stable": int(robust.sum()),
        "stable_hits": int(np.sum(robust & correct)),
        "stable_weak_mean": int(np.sum(robust & (keys[:, 1] == winners))),
        "selection_ties": int(p[:, -1].sum()),
        "label_ties": int(np.sum((microhz == microhz.max(axis=1, keepdims=True)).sum(axis=1) > 1)),
        "label_near_ties": int(np.sum(~separated)),
        "hourly_hits": [int(s.sum()) for s in consecutive],
        "sum_retained_microhz": int(picked.sum()),
        "sum_all_microhz": total,
        "captured_fraction": round(float(np.sum(picked)) / total, 9),
        "mean_retained_hz": round(float(picked.mean()) * 1e-6, 9),
        "mean_all_hz": round(float(microhz.mean()) * 1e-6, 9),
    }


def score(text, days):
    pred = parse(text, days)
    results = {}
    labels = io.StringIO(newline="")
    output = csv.writer(labels, lineterminator="\n")
    output.writerow(["day", "minute", "winner", *(f"clip_{k}_hz" for k in range(5))])
    for day in days:
        t, f = load(day, "freq", "trial" if day in TRIAL else "hidden")
        if not np.array_equal(pred[day][:, 0], t[SPAN][::60]):
            raise ValueError("timestamp mismatch")
        if np.any(abs(f[SPAN] - 1000) > 20):
            raise ValueError("unexpected intermediate frequency")
        # Frequency rows are published at six decimals. Work in integer microhertz
        # before taking absolute values. The factor four cancels the final average.
        raw = np.rint(f[SPAN] * 1.0e6).astype(np.int64)
        q = raw.reshape(-1, 5, 12)
        d = q[:, :, 1:] - q[:, :, :-1]
        v = abs(d[:, :, 7:11] - d[:, :, 3:7]).sum(axis=2)
        y = v * 1e-6
        if not np.allclose(roughness(f[SPAN]), y, rtol=0, atol=2e-11):
            raise ValueError("inconsistent second differences")
        results[str(day)] = result_day(pred[day], v)
        for k, row in enumerate(y):
            output.writerow([day, k, int(row.argmax()), *(f"{u:.6f}" for u in row)])
    report = {"daily": results}
    if days == TEST:
        report["decision"] = decide(results)
    return report, labels.getvalue()


def decide(results):
    if list(map(int, results)) != list(TEST):
        raise ValueError("incomplete test days")
    vals = list(results.values())

    def total(k):
        return sum(t[k] for t in vals)

    hits = {k: sum(t["matches"][k] for t in vals) for k in FIELDS}
    chosen = hits["selected"]
    n = total("n")
    ref = max(sum(t["rotations"][str(j)] for t in vals) for j in range(1, 5))
    same = sum(total_for_site["most_common_position"] for total_for_site in vals)
    advantage = sum(t["matches"]["selected"] > t["matches"]["weak_mean"] for t in vals)
    main = (
        100 * chosen >= 35 * n
        and 100 * (chosen - max(ref, same)) >= 8 * n
        and 100 * (chosen - hits["weak_mean"]) >= 3 * n
        and advantage >= 6
    )
    count = total("both_stable")
    secondary = None
    if count >= 1000 and sum(t["both_stable"] >= 50 for t in vals) >= 6:
        secondary = (
            100 * total("stable_hits") >= 40 * count
            and 100 * (total("stable_hits") - total("stable_weak_mean")) >= 2 * count
        )
    return {
        "matched": hits,
        "n": n,
        "advantage_days": advantage,
        "best_rotation": ref,
        "daily_best_fixed": same,
        "primary": main,
        "stable_n": count,
        "stable_hits": total("stable_hits"),
        "stable_weak_mean": total("stable_weak_mean"),
        "stable_criterion": secondary,
        "beats_strongest_simple": chosen > max(hits[k] for k in FIELDS[1:]),
        "captured_fraction": round(total("sum_retained_microhz") / total("sum_all_microhz"), 9),
        "one_minute_later": {
            "matched": sum(t["future_matches"]["1"] for t in vals),
            "n": n - len(TEST),
        },
    }


def run_check(offline=True, gh=False):
    sha = (EVIDENCE / "tokyo.sha256").read_text().split()[0]
    verify(sha)
    if not offline:
        for group in ("trial", "level"):
            fetch(group, gh)
    trial, _ = score(inputs(TRIAL), TRIAL)
    write(EVIDENCE / "tokyo-development.json", trial)
    issue()
    if not offline:
        fetch("hidden", gh)
    report, labels = score(verify(sha), TEST)
    write(EVIDENCE / "tokyo-scores.json", report)
    write_text(EVIDENCE / "tokyo-labels.csv", labels)
    print("PASS Tokyo clip selection")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["trial", "level", "issue", "hidden", "score", "check"])
    p.add_argument("--sha256")
    p.add_argument("--gh", action="store_true")
    a = p.parse_args()
    if a.phase in ("trial", "level"):
        fetch(a.phase, a.gh)
    elif a.phase == "hidden":
        verify(a.sha256)
        fetch("hidden", a.gh)
    elif a.phase == "issue":
        issue()
    elif a.phase == "score":
        report, labels = score(verify(a.sha256), TEST)
        write(EVIDENCE / "tokyo-scores.json", report)
        write_text(EVIDENCE / "tokyo-labels.csv", labels)
    else:
        run_check()
