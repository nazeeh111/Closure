"""Register 012. Freeze model, issue predictions and only then open held reference profiles."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from collections import Counter

from closure import soundings as radio

from . import ion_files as sources
from . import ion_score
from .data import EVIDENCE, ROOT, canonical, digest, write

METHOD = EVIDENCE / "ion-method.json"
MESSAGE = EVIDENCE / "ion-forecast.json"
CSV = EVIDENCE / "ion-issued.csv"
REPORT = EVIDENCE / "ion-scores.json"
INPUTS = (
    "src/closure/soundings.py",
    "src/closure/order_bounds.py",
    "experiments/ion.py",
    "experiments/ion_files.py",
    "experiments/ion_score.py",
    "experiments/ion.json",
    "experiments/data.py",
    "experiments/ION.md",
    "docs/ion-method.md",
)


def numeric(doc):
    if isinstance(doc, dict):
        return {key: numeric(v) for key, v in doc.items()}
    if isinstance(doc, (tuple, list)):
        return [numeric(v) for v in doc]
    if type(doc) is float:
        if not math.isfinite(doc):
            raise ValueError("nonfinite result")
        return round(doc, 9)
    return doc


def stream(days, role):
    rows = {}
    checks = {}
    for d in days:
        rows[d], checks[d] = radio.decode_chirps(sources.file(sources.SOURCE, d, role), d)
    return rows, checks


def profiles(days, role):
    rows = {}
    totals = Counter()
    for d in days:
        rows[d], audit = radio.parse_target(sources.file(sources.TARGET, d, role), d)
        totals.update(audit)
    return rows, dict(totals)


def issue(data, clock):
    decisions = {}
    for d, q in data.items():
        issued = numeric(radio.issue(q, clock))
        for t in radio.SCHEDULE:
            # Recompute each feature from a prefix with every later timestamp removed.
            visible = [sample for sample in q if sample[0] < t]
            early = numeric(radio.opening(visible, t))
            row = issued[radio.hhmm(t)]
            if early != {k: row[k] for k in early}:
                raise ValueError("noncausal feature")
            if row["last_utc_s"] is not None and row["last_utc_s"] >= t:
                raise ValueError("late sample included")
        decisions[d] = issued
    return decisions


def register():
    days = sources.FIT
    x, diag = stream(days, "fit")
    y, quality = profiles(days, "fit")
    clock = numeric(radio.reference(x, y))
    predictions = issue(x, clock)
    return numeric(
        {
            "schema": "closure-ion-method/1",
            "dates": days,
            "held_dates": sources.HELD,
            "reference": clock,
            "status": "development, common clock centres include the nine fitted days",
            "methods": {k: digest(ROOT / k) for k in INPUTS},
            "files": sources.validate(),
            "source_counts": diag,
            "reference_qc": quality,
            "predictions": predictions,
            "practice": ion_score.full(predictions, y, days, clock, design=False),
        }
    )


def verify(path, expected):
    if not expected or digest(path) != expected:
        raise ValueError("incorrect or absent receipt")
    r = json.loads(path.read_bytes())
    if path == METHOD:
        if r["methods"] != {k: digest(ROOT / k) for k in INPUTS}:
            raise ValueError("registered method changed")
        if r != register():
            raise ValueError("development model does not reproduce")
    return r


def lattice(checks):
    q = Counter()
    for v in checks.values():
        q.update(v)
    return {
        "outside": q["outside_grid"],
        "floor": q["floor"],
        "unique_detections": q["detections"],
        "inconsistent_flags": q["flag_conflict"],
        "ambiguous": q["ambiguous"],
        "passes": False
        if q["outside_grid"]
        else bool(q["floor"])
        if q["detections"] >= 500
        else None,
    }


def forecast(sha):
    model = verify(METHOD, sha)
    raw, checks = stream(sources.HELD, "source")
    return {
        "schema": "closure-ion-forecast/1",
        "method_sha256": sha,
        "source_counts": checks,
        "detector": lattice(checks),
        "records": issue(raw, model["reference"]),
    }


def export(doc):
    columns = [
        "day",
        "issue_utc",
        "band",
        "attempts",
        "detections",
        "last_sample_s",
        "last_echo_s",
        "echo_fraction",
        "source_height_km",
        "residual_km",
    ]
    for s in radio.STATIONS:
        columns.extend(
            s + "_" + v for v in ("hF2_km", "hmF2_km", "foF2_MHz", "peak_slot", "clock_slot")
        )
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(columns)
    for day, items in sorted(doc["records"].items()):
        for key, r in sorted(items.items()):
            row = [
                day,
                key[:2] + ":" + key[2:] + ":00",
                "low" if key <= "1200" else "high",
                r["attempts"],
                r["detections"],
                r["last_utc_s"],
                r["last_echo_utc_s"],
                r["echo_fraction"],
                r["height_km"],
                r["anomaly_km"],
            ]
            for s in radio.STATIONS:
                row.extend((r[s] or {}).get(k) for k in (*radio.FIELDS, "peak", "clock_peak"))
            writer.writerow(row)
    return buf.getvalue()


def commit(path, doc):
    sha = path.with_suffix(".sha256")
    body = canonical(doc)
    if path.exists() and path.read_text() != body:
        raise ValueError("conflicting prior issue")
    write(path, doc)
    line = digest(path) + "  evidence/" + path.name + "\n"
    if sha.exists():
        if sha.read_text() != line:
            raise ValueError("conflicting receipt")
    else:
        with sha.open("x") as f:
            f.write(line)


def preflight(method_sha, forecast_sha):
    released = verify(MESSAGE, forecast_sha)
    if released != forecast(method_sha) or export(released) != CSV.read_text():
        raise ValueError("forecast or readable export disagrees")
    return released


def public_record(stage):
    """Require the recorded public readback for a completed stage, offline as well."""
    if stage not in ("method", "forecast"):
        raise ValueError("unknown stage")
    log = EVIDENCE / f"ion-{stage}-readback.json"
    if not log.is_file():
        raise ValueError(f"missing {stage} readback before acquisition")
    r = json.loads(log.read_bytes())
    if (
        r["tag"] != ("methods-012" if stage == "method" else "predictions-012")
        or r["held_target_present"] is not False
        or r["held_source_present"] != (stage == "forecast")
    ):
        raise ValueError("inconsistent stage readback")
    must = [METHOD, METHOD.with_suffix(".sha256")]
    if stage == "forecast":
        must += [
            MESSAGE,
            MESSAGE.with_suffix(".sha256"),
            CSV,
            EVIDENCE / "ion-method-readback.json",
        ]
    if r["fetched_sha256"] != {f"evidence/{p.name}": digest(p) for p in must}:
        raise ValueError("readback does not match issued files")


def score(method_sha, forecast_sha, *, offline, gh):
    public_record("method")
    public_record("forecast")
    released = preflight(method_sha, forecast_sha)
    clock = json.loads(METHOD.read_bytes())["reference"]
    print("PASS register 012 and all 880 source decisions", flush=True)
    sources.prepare("target", offline=offline, gh=gh)
    obs, quality = profiles(sources.HELD, "target")
    return numeric(
        {
            "schema": "closure-ion-scores/1",
            "forecast_sha256": forecast_sha,
            "method_sha256": method_sha,
            "target_qc": quality,
            "results": ion_score.full(released["records"], obs, sources.HELD, clock),
        }
    )


def receipt(path):
    sha = path.with_suffix(".sha256").read_text().split()[0]
    if digest(path) != sha:
        raise ValueError("registered bytes changed")
    return sha


def replay(offline, gh):
    # Never turn a rehearsal or an unfinished issue into a reveal.
    if not REPORT.is_file():
        raise ValueError("a replay requires an existing score report")
    report = json.loads(REPORT.read_bytes())
    if report.get("schema") != "closure-ion-scores/1" or set(report.get("results", {})) != set(
        radio.STATIONS
    ):
        raise ValueError("not a completed run")
    m, p = receipt(METHOD), receipt(MESSAGE)
    if (report.get("method_sha256"), report.get("forecast_sha256")) != (m, p):
        raise ValueError("score report belongs to different receipts")
    public_record("method")
    public_record("forecast")
    sources.prepare("fit", offline=offline, gh=gh)
    verify(METHOD, m)
    sources.prepare("source", offline=offline, gh=gh)
    return score(m, p, offline=offline, gh=gh)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("prepare", "issue", "score", "check"))
    p.add_argument("--method-sha")
    p.add_argument("--forecast-sha")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--offline", action="store_true")
    g.add_argument("--gh", action="store_true")
    a = p.parse_args()
    if a.stage == "prepare":
        sources.absent("target")
        sources.absent("source")
        if MESSAGE.exists() or REPORT.exists():
            raise ValueError("cannot register after issue")
        sources.prepare("fit", offline=a.offline, gh=a.gh)
        commit(METHOD, register())
    elif a.stage == "issue":
        sources.absent("target")
        if REPORT.exists():
            raise ValueError("scores already exist")
        public_record("method")
        verify(METHOD, a.method_sha)
        sources.prepare("source", offline=a.offline, gh=a.gh)
        doc = forecast(a.method_sha)
        if CSV.exists():
            if CSV.read_text() != export(doc):
                raise ValueError("changed forecast CSV")
        else:
            with CSV.open("x", newline="") as f:
                f.write(export(doc))
        commit(MESSAGE, doc)
    elif a.stage == "score":
        write(REPORT, score(a.method_sha, a.forecast_sha, offline=a.offline, gh=a.gh))
    else:
        if replay(a.offline, a.gh) != json.loads(REPORT.read_bytes()):
            raise ValueError("012 replay mismatch")
        print("PASS register 012")
