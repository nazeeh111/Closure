"""Alignment sensitivity. Compare 121 integer-ms placements by nine carrier offsets.

All scenarios reuse the same receiver file. These are changes of analysis
conditions, never independent trials. The committed outcome remains fixed.
"""

from __future__ import annotations

import json

import numpy as np

from closure import comb, repeat

from . import clock_holdout as source
from . import data

TIMES = tuple(range(-60, 61))
LINES = tuple(range(-4, 5))


def evaluate(rx, centers, line):
    """Vectorized measurements on exactly the requested sample windows."""
    fs = rx.rate
    n = repeat.at(200, fs)
    lo = min(centers)
    raw = rx.read(lo, max(centers) + n)
    if rx.form == 1:
        raw /= 2 ** (rx.bits - 1)
    f = np.add.outer(comb.FREQUENCIES, comb.NEAR).reshape(-1) + line / 8
    w = np.hanning(n)
    z = (np.exp((-2j * np.pi / fs) * f[:, None] * np.arange(n)) * w[None, :]) / w.sum()
    sections = np.lib.stride_tricks.sliding_window_view(raw, n)[np.asarray(centers) - lo]
    p = (sections @ z.T).reshape(len(centers), 6, 7)
    amp = np.rint(abs(p) * comb.UNIT).astype(np.int64).tolist()
    phase = np.rint(np.angle(p[:, :, 0], deg=True) * 1000).astype(int).tolist()
    return [
        {
            "samples": [i, i + n],
            "lines": [
                {"amplitude": v[0], "guards": v[1:], "phase_mdeg": u}
                for v, u in zip(a, b, strict=True)
            ],
        }
        for i, a, b in zip(centers, amp, phase, strict=True)
    ]


def summary(q):
    g = q["gain"]
    alt = q["one_loss"]
    angle = max([r["remaining_mdeg"] for r in q["phase"].values()], default=None)
    return [len(q["usable_hz"]), g and g["spread_mdb"], alt and alt["spread_mdb"], angle]


def study(verbose=False):
    target = json.loads((data.EVIDENCE / "comb-outcome.json").read_bytes())["target"]
    pilot = json.loads((data.EVIDENCE / "comb-prediction.json").read_bytes())["pilot"]
    out = {}
    for key, packet in (("iq-b", target), ("iq-open", pilot)):
        m = packet["measurement"]
        rx = repeat.Receiver(source.acquire(key, offline=True).read_bytes())
        rows = []
        for delta in LINES:
            carrier = m["carrier_eighths"] + delta
            runs = [[] for _ in TIMES]
            for k in range(5):
                sections = []
                for j in range(len(comb.TIMES)):
                    center = m["steps"][k]["sections"][j]["samples"][0]
                    indices = [center + repeat.at(ms, rx.rate) for ms in TIMES]
                    w = evaluate(rx, indices, carrier)
                    if not delta and w[60] != m["steps"][k]["sections"][j]:
                        raise ValueError("registered tone projection changed")
                    sections.append(w)
                for row, u, v in zip(runs, *sections, strict=True):
                    report = comb.compare({"step": k, "sections": [u, v]})
                    row.append(report)
            for shift, row in zip(TIMES, runs, strict=True):
                gain = sum(bool(q["gain"] and q["gain"]["over_2db"]) for q in row)
                phase = sum(
                    any(s["remaining_mdeg"] > 20000 for s in q["phase"].values()) for q in row
                )
                one = sum(bool(q["one_loss"] and q["one_loss"]["over_2db"]) for q in row)
                rows.append([shift, delta, gain, phase, one, *summary(row[0])])
            if verbose:
                print(key, delta, len(rows), flush=True)
        base = next(r for r in rows if r[:2] == [0, 0])
        expected = packet["checks"]["1"]
        if base[2:5] != [expected[s] for s in ("gain_early", "phase_early", "one_loss_early")]:
            raise ValueError("registered decision changed")
        nearest = []
        for col, limit in [(2, 2), (3, 1)]:
            changed = [r for r in rows if not r[1] and (r[col] >= limit) != (base[col] >= limit)]
            nearest.append(min(changed, key=lambda r: (abs(r[0]), r[0]))[0] if changed else None)
        out[key] = {
            "start_sample": m["steps"][0]["sections"][0]["samples"][0],
            "carrier_eighths": m["carrier_eighths"],
            "nearest_ms": nearest,
            "gain_two": sum(row[2] >= 2 for row in rows),
            "phase_one": sum(row[3] >= 1 for row in rows),
            "all_first_over_two": all(row[6] is not None and row[6] > 2000 for row in rows),
            "smallest_first_mdb": min(row[6] for row in rows if row[6] is not None),
            "largest_first_mdb": max(row[6] for row in rows if row[6] is not None),
            "rows": rows,
        }
    return {
        "schema": "closure-tone-shift/1",
        "columns": [
            "shift_ms",
            "line_delta_eighths",
            "early_gain_count",
            "early_phase_count",
            "early_gain_one_loss",
            "first_tones",
            "first_mdb",
            "first_one_loss_mdb",
            "first_phase_mdeg",
        ],
        "records": out,
    }


if __name__ == "__main__":
    result = study(True)
    for k, r in result["records"].items():
        print(k, {s: v for s, v in r.items() if s != "rows"})
    data.write(data.EVIDENCE / "tone-shift.json", result)
