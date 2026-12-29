"""Real-voltage sign check for all strong pairs. Includes explicitly changed examples."""

from __future__ import annotations

import argparse
import json
from collections import Counter

import numpy as np

from closure import sounder, sweeps, voltage

from . import echo_files as files
from . import image_leakage
from .data import EVIDENCE, write

TABLE = EVIDENCE / "voltage.json"
CONTROL = EVIDENCE / "voltage-controls.json"


def decision(record):
    if record["excluded"]:
        return "excluded"
    return "feasible" if record["feasible"] else "open"


def analyze(role, recordings, group, eligible):
    rows = {}
    for stamp, doc in recordings.items():
        if not doc["sweeps"]:
            continue
        path = files.file(group[stamp], role)
        x, rate = sounder.audio(path)
        for item in doc["sweeps"]:
            tone = item["tones"]
            if not tone or tone["ratio"] < 0.18:
                continue
            tick = round(item["start_s"] * 8000)
            raw = voltage.raw_frame(x, rate, tick)
            case = voltage.examine(rate, tick, tone["first_hz"], tone["second_hz"], raw)
            rows[stamp + "/" + str(item["slot"])] = case
    if not set(eligible).issubset(rows):
        raise ValueError("missing four-line cases")
    return {
        "rows": rows,
        "all_pairs": dict(Counter(decision(r) for r in rows.values())),
        "four_lines": dict(Counter(decision(rows[k]) for k in eligible)),
        "distinct_files": len({k.split("/")[0] for k in rows}),
        "any_excluded": len({k.split("/")[0] for k, r in rows.items() if r["excluded"]}),
    }


def study():
    source = json.loads((EVIDENCE / "echo-training.json").read_bytes())["labels"]
    targets = json.loads((EVIDENCE / "echo-labels.json").read_bytes())
    cat = files.catalog()
    outer = json.loads((EVIDENCE / "gain.json").read_bytes())["series"]
    out = {}
    for role, records in {files.SOURCE: source, **targets}.items():
        r = analyze(role, records, cat[role], outer[role]["cases"])
        print(role, r["all_pairs"], r["four_lines"], flush=True)
        out[role] = r
    return {
        "status": "exploratory, after reveal",
        "percent": 10,
        "depth": 8,
        "node_limit": 4096,
        "series": out,
    }


def quantize(x):
    return np.rint(x * (30000 / np.max(abs(x)))).astype(np.int64)


def controls():
    t, g, x = image_leakage.field()
    demo = voltage.examine(48000, 0, 0, 16, quantize(x.real * g))
    if demo["excluded"]:
        raise ValueError("incorrect real-voltage exclusion")
    # Also record the cost of an explicit, known choice of coefficients.
    raw = quantize(g * x.real)
    design, _, energy = voltage.signs(48000, 0, 0, 16, raw)
    direction = [100, 0, 55, 0]
    guaranteed = design.T @ direction > 72 * sum(direction)
    known = int(energy[~guaranteed].sum())
    if known * 100 > int(energy.sum()):
        raise ValueError("injected phase witness failed")
    # Exact same delayed sweeps as the complex-correlation comparison,
    # with digital quantization applied after mixing.
    ref = sounder.resample(*sounder.audio(files.file(files.TX_REF, "reference")))
    out = {}
    for delay in (10, 14, 18, 22):
        sep = delay * sweeps.SLOPE / sounder.RATE
        t = sweeps.TIME
        a = 2 * np.pi * sep * t
        modulation = (
            1
            + 0.42 * np.cos(a + 0.4)
            + 0.21 * np.sin(2 * a + 0.7)
            + 0.12 * np.sin(2 * np.pi * 6.35 * t)
        )
        for slot, n, _ in sweeps.locate(ref):
            pair = ref[n : n + len(t)] + 0.55 * ref[n - delay : n + len(t) - delay]
            delayed = ref[n - 2 * delay : n + len(t) - 2 * delay]
            for name, y in (
                ("pair", pair),
                ("real_gain", modulation * pair),
                ("third", pair + 0.24 * delayed),
                ("filter", pair - 0.255 * delayed),
            ):
                q = quantize(y)
                picks = sweeps.tones(q / 32768.0)
                if picks is None or picks["ratio"] < 0.18:
                    raise ValueError("control lost the strong pair")
                first = round(picks["first_hz"], 6)
                second = round(picks["second_hz"], 6)
                case = voltage.examine(8000, 0, first, second, q)
                out[f"{name}/{delay}/{slot}"] = {"hz": [first, second], **case}
    return {
        "fast_gain": demo,
        "known_direction": direction,
        "known_error_energy": known,
        "sweeps": out,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--controls", action="store_true")
    a = p.parse_args()
    if a.controls:
        write(CONTROL, controls())
    else:
        write(TABLE, study())
