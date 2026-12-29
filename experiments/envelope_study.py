"""After-reveal tests at native sample rates and controlled delays on the TX waveform."""

from __future__ import annotations

import argparse
import cmath
import json
from collections import Counter, defaultdict
from statistics import median

import numpy as np

from closure import envelope, sounder, sweeps

from . import echo_files as files
from . import envelope_check as exact
from . import gain_study
from .data import EVIDENCE, digest, write
from .echo_observe import numeric
from .echo_side import factors

PATH = EVIDENCE / "envelope.json"
SCALE = 100_000_000


def phasor(row):
    u = factors(row)[1]
    return [round(float(u.real), 9), round(float(u.imag), 9)]


def certify(v):
    z = v * (SCALE / np.max(abs(v)))
    numbers = np.rint(np.column_stack((z.real, z.imag))).astype(np.int64).tolist()
    y = [complex(*r) for r in numbers]
    tick = int(envelope.lower_bound(y) * exact.UNIT)
    if tick and not exact.above(*exact.gram(numbers), tick):
        tick -= 1
    exact.verify_tick(numbers, tick)
    return numbers, tick


def entry(check):
    nums, tick = certify(check["moments"])
    return {
        "correlations": nums,
        "limit": tick,
        "frequency": round(check["frequency"], 9),
        "frequency_rate": round(check["frequency_rate"], 9),
        "phases": {k: phasor(check[k]) for k in ("original", "native", "narrow")},
    }


def summarize(out):
    summaries = {}
    groups = defaultdict(list)
    for key, r in out.items():
        groups[key.split("/")[0]].append(r)
    for name in ("original", "native", "narrow"):
        avg = {
            stamp: sum(complex(*r["phases"][name]) for r in rows) / len(rows)
            for stamp, rows in groups.items()
        }
        if name == "original":
            base = avg
        summaries[name] = {
            "files": len(avg),
            "changed": [k for k, z in avg.items() if (base[k].imag < 0) != (z.imag < 0)],
            "negative": sum(z.imag < 0 for z in avg.values()),
            "angle": cmath.phase(sum(avg.values())),
            "median_change": median(
                abs(cmath.phase(complex(*r["phases"][name]) / complex(*r["phases"]["original"])))
                for r in out.values()
            ),
            "max_change": max(
                abs(cmath.phase(complex(*r["phases"][name]) / complex(*r["phases"]["original"])))
                for r in out.values()
            ),
        }
    for name in ("nominal", "frequency", "frequency_rate"):

        def clears(r, q, method=name):
            if method == "nominal":
                return r["limit"] >= q * exact.UNIT // 100
            return r[method] > q / 100

        summaries[name] = {
            str(q): sum(clears(r, q) for r in out.values()) for q in exact.THRESHOLDS
        }
        summaries[name + "_files_5pct"] = dict(
            sorted(
                Counter(str(sum(clears(r, 5) for r in rows)) for rows in groups.values()).items()
            )
        )
    return numeric(summaries)


def study():
    original = json.loads((EVIDENCE / "echo-training.json").read_bytes())["labels"]
    targets = json.loads((EVIDENCE / "echo-labels.json").read_bytes())
    cat = files.catalog()
    series = {}
    for role, traces in {files.SOURCE: original, **targets}.items():
        required = gain_study.select(traces)
        out = {}
        other = []
        for stamp, rec in traces.items():
            if not rec["sweeps"]:
                continue
            x, rate = sounder.audio(files.file(cat[role][stamp], role))
            for item in rec["sweeps"]:
                key = stamp + "/" + str(item["slot"])
                check = envelope.diagnostic(x, rate, item)
                if check is None:
                    continue
                if key in required:
                    out[key] = entry(check)
                else:
                    other.append(
                        (key, check["nominal"], check["frequency"], check["frequency_rate"])
                    )
        if required.keys() != out.keys():
            raise ValueError("gain selection changed")
        rest = {k: list(map(float, (a, b, c))) for k, a, b, c in other}
        summary = summarize(out)
        series[role] = {"rows": out, "summary": summary, "other_strong_pairs": numeric(rest)}
        print(role, len(out), len(other), summary["nominal"], summary["frequency_rate"], flush=True)
    return {
        "unit": exact.UNIT,
        "source": digest(EVIDENCE / "gain.json"),
        "status": "exploratory, after all registered scores",
        "peak_scale": SCALE,
        "series": series,
    }


def controls(*, cascade=False):
    """Known mixtures using the actual archive reference with multiple delays."""
    x = sounder.resample(*sounder.audio(files.file(files.TX_REF, "reference")))
    events = sweeps.locate(x)
    if len(events) != 10:
        raise ValueError("reference sweep count changed")
    out = {}
    for d in (10, 14, 18, 22):
        # Delayed copies, evaluated directly in the archived technical sequence.
        separation = sweeps.SLOPE * d / sounder.RATE
        t = sweeps.TIME
        a = 2 * np.pi * separation * t
        g = (
            1
            + 0.42 * np.cos(a + 0.4)
            + 0.21 * np.sin(2 * a + 0.7)
            + 0.12 * np.sin(2 * np.pi * 6.35 * t)
        )
        length = len(t)
        for slot, n, _ in events:

            def shift(k, base=n, length=length):
                return x[base - k : base - k + length]

            pair = shift(0) + 0.55 * shift(d)
            cases = [
                ("pair", pair),
                ("real_gain", g * pair),
                ("third", pair + 0.24 * shift(2 * d)),
            ]
            if cascade:
                # An input with two paths, followed by a linear delayed filter.
                observed = shift(0) + 0.85 * shift(d)
                filtered = observed - 0.30 * (shift(d) + 0.85 * shift(2 * d))
                swapped = shift(0) - 0.30 * shift(d) + 0.85 * (shift(d) - 0.30 * shift(2 * d))
                if (
                    max(
                        np.max(abs(filtered - swapped)),
                        np.max(abs(filtered - (pair - 0.255 * shift(2 * d)))),
                    )
                    > 1e-12
                ):
                    raise ValueError("two filter orderings changed the output")
                cases = [("filter", filtered)]
            for name, y in cases:
                first = sweeps.tones(y)
                fits = {"injected": (0, -separation)}
                if first and first["ratio"] >= 0.18:
                    fits["picked"] = (first["first_hz"], first["second_hz"])
                for mode, (lo, hi) in fits.items():
                    _, _, v, bounds = envelope.native(t, y, lo, hi, sensitivity=True)
                    out[f"{name}/{d}/{slot}/{mode}"] = [lo, hi, envelope.lower_bound(v), *bounds]
    return numeric({"source": files.TX_REF, "sample_rate_hz": sounder.RATE, "rows": out})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--controls", action="store_true")
    options = p.parse_args()
    if options.controls:
        write(EVIDENCE / "envelope-controls.json", controls())
        write(EVIDENCE / "envelope-filter.json", controls(cascade=True))
    else:
        write(PATH, study())
        print(exact.audit(), flush=True)
