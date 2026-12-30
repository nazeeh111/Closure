"""Audit the WWV spectral decisions with the standard library and no FFT.

Continuous upper and lower bounds are obtained by covering the unit
circle with rational arcs. Integer arithmetic in the maximization includes
rounding error. The input is the published, quantized response vectors.
Reproducing the observations themselves also requires the raw-file replay.
"""

from __future__ import annotations

import cmath
import hashlib
import heapq
import json
import math
from itertools import combinations
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "evidence"
OUTPUT = DIR / "shape-check.json"
TICK = 10**12
KEEP = tuple(k for k in range(90) if k not in {34, 35, 54, 55} and not 40 <= k < 50)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    return json.loads((DIR / f"{name}.json").read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def times(a, b):
    x, y = a
    u, v = b
    return (x * u - y * v, x * v + y * u)


def conjugate(a):
    return (a[0], -a[1])


def power(a):
    return a[0] ** 2 + a[1] ** 2


def ceildiv(a, b):
    return -(-a // b)


def products(a, b):
    x = [times(k, l) for k, l in zip(a[0], b[1], strict=True)]
    y = [times(k, l) for k, l in zip(a[1], b[0], strict=True)]
    z = [times(i, conjugate(j)) for i, j in zip(x, y, strict=True)]
    return z, sum(map(power, x)) * sum(map(power, y))


def enclose(z, den2, *, tolerance=1000):
    """Maximize a degree <=89 polynomial on the unit circle to 1e-9.

    The two signs of ((1-q^2)+2iq)/(1+q^2), -1<=q<=1, cover the
    circle. Arc length per step of 1/m in q is at most 2/m. Remove
    half the degree as a phase ramp to bound curvature by degree^2/4.
    A chord between endpoints then misses by at most degree^2/(8m^2).
    """
    den = math.isqrt(den2)
    degree = len(z) - 1
    require(den > 0 and 0 < degree <= 89 and tolerance > 0, "invalid norm, degree or tolerance")
    # The Cauchy-Schwarz inequality on the input vectors bounds the sum
    # of normalized coefficient magnitudes by 1, as required by curvature.
    work = 0
    best = 0
    witness = None
    queue = []

    def evaluate(sign, j, m):
        nonlocal best, work, witness
        work += 1
        a = sign * (m * m - j * j)
        b = sign * 2 * j * m
        c = m * m + j * j
        u, v = 0, 0
        for x, y in reversed(z):
            u, v = x + (a * u - b * v) // c, y + (b * u + a * v) // c
        # Each non-initial step rounds two coordinates down. The
        # previous error is rotated without amplification. An allowance
        # of two integer units per step covers the Euclidean error.
        r = math.isqrt(u * u + v * v)
        lo = max(0, (r - 2 * degree) * TICK // (den + 1))
        hi = ceildiv((r + 2 * degree + 1) * TICK, den)
        if lo > best or witness is None:
            best, witness = lo, [sign, j, m]
        return hi

    def put(sign, j, m, left, right):
        gap = ceildiv(degree * degree * TICK, 8 * m * m)
        upper = min(TICK, max(left, right) + gap)
        if upper > best:
            heapq.heappush(queue, (-upper, sign, j, m, left, right))

    for sign in (-1, 1):
        l, c, r = [evaluate(sign, j, 1) for j in (-1, 0, 1)]
        put(sign, -1, 1, l, c)
        put(sign, 0, 1, c, r)
    while queue and -queue[0][0] > best + tolerance:
        _, sign, j, m, left, right = heapq.heappop(queue)
        mid = evaluate(sign, 2 * j + 1, 2 * m)
        put(sign, 2 * j, 2 * m, left, mid)
        put(sign, 2 * j + 1, 2 * m, mid, right)
        require(work < 200000, "increase precision or check flat response")
    return {
        "lower": best,
        "upper": max(best, -queue[0][0] if queue else best),
        "rational_point": witness,
        "evaluations": work,
    }


def check_score(saved, a, b):
    z, d = products(a, b)
    answer = enclose(z, d)
    # Separate floating evaluation at the reported grid point.
    f = saved["index"] / 65536
    q = sum(complex(*v) * cmath.exp(-math.tau * 1j * k * f) for k, v in enumerate(z))
    raw = round(1e6 * abs(q) / math.sqrt(d))
    free = round(1e6 * sum(math.sqrt(power(v)) for v in z) / math.sqrt(d))
    require(
        0 <= saved["index"] < 65536 and saved["peak"] == raw and saved["free_phase"] == free,
        "grid point",
    )
    require(
        saved["lower"] == max(0, raw - 1) and saved["upper"] == min(1000000, raw + 4), "padding"
    )
    require(
        saved["lower"] * 10**6 <= answer["lower"] <= answer["upper"] <= saved["upper"] * 10**6,
        "continuous maximum outside claimed bounds",
    )
    # If a normalized pair can be made collinear after delay with relative
    # norm corrections <= e on both, then e >= sqrt((1 - S) / 2).
    answer["minimum_relative_error_ppm"] = [
        math.isqrt((TICK - answer["upper"]) // 2),
        math.isqrt((TICK - answer["lower"]) // 2) + 1,
    ]
    return answer


def states(section, mode):
    def bands(k, i):
        v = section[k]["copies"][i]["coefficients"][mode]
        require(
            len(v) == 90
            and all(
                len(row) == 2 and all(type(a) is int and abs(a) <= 10**6 for a in row) for row in v
            ),
            "expected integer grid",
        )
        require(all(v[k] == [0, 0] for k in range(90) if k not in KEEP), "excluded band")
        return v

    return [(bands("iq-b", i), bands("iq-open", i)) for i in (0, 1)]


def phase_data(section, mode):
    v = states(section, mode)
    lev = [10**10] * 90
    for state in v:
        for col in state:
            amp = [math.sqrt(power(p)) for p in col]
            center = median(amp[k] for k in KEEP)
            lev = [min(h, round(1e6 * a / center)) for h, a in zip(lev, amp, strict=True)]
    return products(*v)[0], lev


def triple(z, indices):
    a, b, c = indices
    w = times(times(z[a], z[c]), conjugate(times(z[b], z[b])))
    require(power(w) > 0, "undefined phase")
    return round(math.degrees(math.atan2(w[1], w[0])) * 1000)


def verify_triples(train, held, expected, result):
    items = [phase_data(train, k) for k in ("early", "late", "full")]
    ok = [k for k in KEEP if min(level[k] for _, level in items) >= 500000]
    pool = []
    for a, b, c in combinations(ok, 3):
        if a + c != 2 * b:
            continue
        indices = [a, b, c]
        values = [triple(z, indices) for z, _ in items]
        pool.append((-min(map(abs, values)), indices, values))
    require(expected["eligible"] == ok and expected["considered"] == len(pool), "triple candidates")
    first = min(pool)
    second = min(p for p in pool if set(p[1]).isdisjoint(first[1]))
    z, level = phase_data(held, "full")
    tests = []
    for (margin, bins, values), record in zip((first, second), expected["chosen"], strict=True):
        require(
            record == {"bins": bins, "margin_mdeg": -margin, "angles_mdeg": values}, "selection"
        )
        angle = triple(z, bins)
        floor = min(level[k] for k in bins)
        tests.append(
            {
                "bins": bins,
                "angle_mdeg": angle,
                "floor_millionths": floor,
                "criteria": floor >= 250000 and -margin > 80000 and abs(angle) > 80000,
            }
        )
    require(tests == result["triples"], "held triple calculation")
    return tests


def receipts():
    names = []
    for base, tag in [("repeat", "014"), ("shape", "014a")]:
        m = read(base + "-method")
        for path, sha in m["inputs" if base == "repeat" else "files"].items():
            require(digest(ROOT / path) == sha, "frozen input differs")
        for stage in ("method", "issue"):
            note = read(f"{base}-{stage}-readback")
            expected = ("predictions-" if stage == "issue" else "methods-") + tag
            require(
                note["tag"] == expected and f"{base}-scores.json" in note["absent"], "receipt stage"
            )
            require(f"evidence/{base}-{stage}.json" in note["files"], "missing decision digest")
            for path, sha in note["files"].items():
                require(digest(ROOT / path) == sha, "public record mismatch")
            names.append([expected, note["commit"]])
        for current, previous in [("issue", "method"), ("scores", "issue")]:
            require(
                read(base + "-" + current)[previous] == digest(DIR / f"{base}-{previous}.json"),
                "stage chain",
            )
    return names


def verify_reads(train, held):
    original = read("repeat-issue")
    require(
        not original["choices"]["network"]["issued"] and not read("repeat-scores")["primary_pass"],
        "first test",
    )
    counts = {}
    for key in ("iq-b", "iq-open", "iq-a"):
        a, b = train[key], held[key]
        fs = a["rate"]
        require(b["rate"] == fs and a["half"] == 0 and b["half"] == 1, "interval identity")
        total = 0
        for i, (x, y) in enumerate(zip(a["copies"], b["copies"], strict=True)):
            lo, hi = x["interval"]
            require([lo, hi] == original["first"][key]["intervals"][5 * i], "selection changed")
            require(y["interval"] == [lo + fs, hi + fs] and hi - lo < fs, "overlap")
            require(
                x["carrier_eighths"] == y["carrier_eighths"]
                and x["offset_frames"] == y["offset_frames"],
                "refit",
            )
            require(y["spectral_samples"] == [n + fs for n in x["spectral_samples"]], "alignment")
            for row in (x, y):
                l, r = row["interval"]
                p, q = row["spectral_samples"]
                require(l <= p < q <= r, "out of bounds")
                ok = (
                    row["match_millionths"] >= max(100000, 2 * row["reverse_millionths"])
                    and abs(row["diagnostic_offset_frames"]) < (60 * fs + 500) // 1000
                    and abs(row["carrier_eighths"]) < 800
                )
                require(ok == row["lock"] == (key != "iq-a"), "coverage")
            total += hi - lo
        counts[key] = total
    return counts


def audit():
    tags = receipts()
    selection = read("shape-issue")
    report = read("shape-scores")
    train = selection["first"]
    held = report["second"]
    result = report["outcome"]
    counts = verify_reads(train, held)
    x = states(train, "full")
    own = check_score(selection["choice"]["selection_similarity"], *x)
    require(selection["choice"]["issued"] and own["upper"] <= 8 * TICK // 10, "issuance")
    scores = {}
    for mode in ("full", "hann"):
        a, b = states(train, mode), states(held, mode)
        recorded = result[mode]
        between = check_score(recorded["between"], *b)
        pairs = [
            [check_score(recorded["scores"][j][i], a[i], b[j]) for i in (0, 1)] for j in (0, 1)
        ]
        wins = [pairs[i][i]["lower"] - pairs[i][1 - i]["upper"] for i in (0, 1)]
        passed = (
            min(wins) >= TICK // 10
            and min(pairs[i][i]["lower"] for i in (0, 1)) >= 6 * TICK // 10
            and between["upper"] <= 8 * TICK // 10
        )
        require(recorded["criteria"] == passed, "match verdict")
        scores[mode] = {"between": between, "pairs": pairs, "minimum_leads": wins, "pass": passed}
    tests = verify_triples(train, held, selection["choice"]["triples"], result)
    require(
        result["primary_pass"] == scores["full"]["pass"]
        and result["secondary_pass"] == all(t["criteria"] for t in tests),
        "decisions",
    )
    return {
        "schema": "closure-shape-check/1",
        "score_scale": TICK,
        "tags": tags,
        "selected_frames_per_file": counts,
        "selection": own,
        "comparisons": scores,
        "triples": tests,
    }


if __name__ == "__main__":
    result = audit()
    require(result == json.loads(OUTPUT.read_bytes()), "comparison audit differs")
    print(
        "PASS receipts, disjoint sample ranges, 11 continuous maxima, both identities and phase tests"
    )
