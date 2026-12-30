"""Recount register 015 from integers and independently reproject the native WAVs."""

from __future__ import annotations

import cmath
import hashlib
import itertools
import json
import math
import struct
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "evidence"
OUTPUT = E / "comb-check.json"
FREQ = (-4000, -3000, -2000, 2000, 3000, 4000)
GUARDS = (0, -25, 25, -35, 35, -45, 45)


def load(name):
    return json.loads((E / f"{name}.json").read_bytes())


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ratio(visible, m):
    """Check every ordered pair of frequencies, not just the two extremes."""
    maximum = F(1)
    for u, v in itertools.permutations(visible, 2):
        a, b, c, d = u[:4]
        w, x, y, z = v[:4]
        maximum = max(maximum, F((b - m * d) * (w - m * y), (a + m * c) * (x + m * z)))
    return maximum


def verify(step, report, m):
    a, b = step["sections"]
    require(len(a["lines"]) == len(b["lines"]) == 6, "tone count")
    terms = {}
    for k, left, right in zip(FREQ, a["lines"], b["lines"], strict=True):
        u, v = left["amplitude"], right["amplitude"]
        g, h = max(left["guards"]), max(right["guards"])
        if u >= 3 * g and v >= 3 * h and u > m * g and v > m * h:
            terms[k] = (u, v, g, h, right["phase_mdeg"] - left["phase_mdeg"])
    require(list(terms) == report["usable_hz"], "coverage")
    eligible = len(terms) >= 4
    require(eligible == report["eligible"], "minimum coverage")
    hits = [0, 0]
    if eligible:
        one = ratio(terms.values(), m)
        lost = min(ratio([v for j, v in terms.items() if j != k], m) for k in terms)
        for i, (key, x) in enumerate(zip(("gain", "one_loss"), (one, lost), strict=True)):
            hits[i] = int(x**10 > 10)
            require(
                F(*report[key]["ratio"]) == x and bool(hits[i]) == report[key]["over_2db"],
                "magnitude test",
            )
            require(
                round(20000 * math.log10(float(x))) == report[key]["spread_mdb"], "dB conversion"
            )
    else:
        require(report["gain"] is None and report["one_loss"] is None, "unusable gain")
    phase = 0
    for side, indices in (("negative", FREQ[:3]), ("positive", FREQ[3:])):
        if any(k not in terms for k in indices):
            require(side not in report["phase"], "unsupported phase")
            continue
        angle = budget = 0
        for k, w in zip(indices, (1, -2, 1), strict=True):
            u, v, g, h, p = terms[k]
            angle += p * w
            for amplitude, guard in [(u, g), (v, h)]:
                q = m * guard
                width = math.atan2(q, math.sqrt(amplitude**2 - q**2))
                budget += abs(w) * (1 + math.ceil(width * 180000 / math.pi))
        angle = angle - 360000 * ((angle + 180000) // 360000)
        r = max(0, abs(angle) - budget)
        require(
            report["phase"][side]
            == {"angle_mdeg": angle, "guard_mdeg": budget, "remaining_mdeg": r},
            "phase test",
        )
        phase |= int(r > 20000)
    return [int(eligible), *hits, phase]


def recount():
    pred = load("comb-prediction")
    target = load("comb-outcome")
    receipt = load("comb-readback")
    require(
        receipt["tag"] == "predictions-015" and receipt["absent"] == ["comb-outcome.json"],
        "issued too late",
    )
    for path, h in pred["inputs"].items():
        require(digest(ROOT / path) == h, "frozen method")
    h = digest(E / "comb-prediction.json")
    require(
        h == target["prediction"] == receipt["files"]["evidence/comb-prediction.json"],
        "prediction digest",
    )
    result = {}
    for key, packet in (
        ("source", pred["source"]),
        ("pilot", pred["pilot"]),
        ("target", target["target"]),
    ):
        steps = packet["measurement"]["steps"]
        require([row["step"] for row in steps] == list(range(10)), "step order")
        result[key] = {}
        for m in range(4):
            q = packet["checks"][str(m)]
            hits = [verify(s, r, m) for s, r in zip(steps, q["pairs"], strict=True)]
            cols = ["eligible_early", "gain_early", "one_loss_early", "phase_early"]
            counts = {name: sum(v[i] for v in hits[:5]) for i, name in enumerate(cols)}
            require(all(q[n] == x for n, x in counts.items()), "denominator")
            result[key][str(m)] = counts
    ctrl = [result[k]["1"] for k in ("source", "pilot")]
    t = result["target"]["1"]
    gain = t["gain_early"] >= 2 and all(
        q["gain_early"] == 0 and q["eligible_early"] == 5 for q in ctrl
    )
    phase = t["phase_early"] >= 1 and not any(q["phase_early"] for q in ctrl)
    require(gain == target["primary_pass"] and phase == target["phase_pass"], "wrong outcome")
    return {
        "schema": "closure-comb-check/1",
        "primary_pass": gain,
        "phase_pass": phase,
        "counts": result,
        "commit": receipt["commit"],
    }


def reproject():
    """Independent oscillator recurrence and Neumaier-style accurate sums."""
    import wave

    ref = load("comb-prediction")
    records = [
        ("unlabeled", ref["source"]),
        ("iq-open", ref["pilot"]),
        ("iq-b", load("comb-outcome")["target"]),
    ]
    original = load("shape-issue")["first"]
    n = 0
    for key, q in records:
        path = ROOT / f"work/data/code-{key}.wav"
        meta = q["measurement"]
        rate = meta["rate"]
        start_ms, offset, carrier = 0, 0, 0
        if key == "unlabeled":
            with wave.open(str(path), "rb") as f:
                data = f.readframes(f.getnframes())

            def take(data, u, v):
                return [a[0] / 32768 for a in struct.iter_unpack("<h", data[2 * u : 2 * v])]
        else:
            saved = original[key]
            first = saved["copies"][0]
            require(first["lock"], "missing original alignment")
            start_ms = saved["minute_ms"]
            carrier = first["carrier_eighths"]
            offset = first["offset_frames"]
            raw = path.read_bytes()
            p = 12
            blocks = []
            end = struct.unpack_from("<I", raw, 4)[0] + 8
            while p + 8 <= end:
                tag, size = struct.unpack_from("<4sI", raw, p)
                p += 8
                if tag == b"data":
                    blocks.append(raw[p : p + size])
                p += size + size % 2
            data = b"".join(blocks)

            def take(data, u, v, key=key):
                if key == "iq-open":
                    return [
                        complex(a, b) for a, b in struct.iter_unpack("<ff", data[u * 8 : v * 8])
                    ]
                return [
                    complex(a, b) / 32768 for a, b in struct.iter_unpack("<hh", data[u * 4 : v * 4])
                ]

        require(
            (start_ms, offset, carrier)
            == (meta["minute_ms"], meta["offset_frames"], meta["carrier_eighths"]),
            "alignment",
        )
        count = round(rate / 5)
        weights = [math.sin(math.pi * i / (count - 1)) ** 2 for i in range(count)]
        norm = math.fsum(weights)
        basis = {}
        for tone in FREQ:
            for df in GUARDS:
                a = -math.tau * (tone + df + carrier / 8) / rate
                # Restart every 64 samples to limit recurrence error.
                factor = cmath.exp(1j * a)
                w = []
                z = 1 + 0j
                for i, weight in enumerate(weights):
                    z = cmath.exp(1j * a * i) if i % 64 == 0 else z * factor
                    w.append(z * weight / norm)
                basis[tone + df] = w
        for j, step in enumerate(meta["steps"]):
            for dt, section in zip((150, 650), step["sections"], strict=True):
                a = ((start_ms + 13000 + j * 1000 + dt) * rate + 500) // 1000 + offset
                b = a + count
                require(section["samples"] == [a, b], "sampling interval")
                samples = take(data, a, b)
                for tone, observed in zip(FREQ, section["lines"], strict=True):
                    for df, mag in zip(
                        GUARDS, [observed["amplitude"], *observed["guards"]], strict=True
                    ):
                        y = [s * v for s, v in zip(samples, basis[tone + df], strict=True)]
                        r = complex(math.fsum(t.real for t in y), math.fsum(t.imag for t in y))
                        require(round(1e9 * abs(r)) == mag, "measured amplitude")
                        if not df:
                            require(
                                round(cmath.phase(r) * 180000 / math.pi) == observed["phase_mdeg"],
                                "measured phase",
                            )
                        n += 1
    return n


if __name__ == "__main__":
    import sys

    answer = recount()
    require(answer == json.loads(OUTPUT.read_bytes()), "recount differs")
    print("PASS 30 steps under four guard assumptions", answer["counts"]["target"]["1"])
    if "--raw" in sys.argv:
        print("PASS independent complex projections", reproject())
