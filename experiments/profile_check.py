"""Verify all reported mixture bounds by direct substitution, even without the source maps.

This is a standard-library calculation. It never imports the mixture solver,
an array library or a mathematical optimization package.
"""

from __future__ import annotations

import argparse
import csv
import json
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, pairwise, permutations
from math import ceil, floor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "src" / "closure" / "mixview" / "profiles.json"
STUDY = ROOT / "evidence" / "profile-study.json"
CHECK = ROOT / "evidence" / "profile-check.json"
ONE = F(1)
ZERO = F(0)
EPS = F(1, 50)


def need(condition, msg):
    if not condition:
        raise ValueError(msg)


def point(record):
    result = [F(*x) for x in record]
    need(min(result) >= 0 and sum(result) == 1, "invalid mixture weights")
    return result


def originals(day):
    spec = json.loads((ROOT / "experiments/spots.json").read_bytes())["files"][day]
    path = ROOT / "work/data" / Path(spec["path"]).name
    expected = json.loads((ROOT / "evidence" / "spot-local.json").read_bytes())["digests"][day]
    need(sha256(path.read_bytes()).hexdigest() == expected, "original bytes")
    with path.open() as h:
        lines = list(csv.reader(h))
    parts = {}
    for label, offset in (("A", 0), ("B", 1)):
        rows = []
        for first in range(840, 1320, 15):
            h = [int(x) for x in lines[first][40 + offset : 240 : 2]]
            for row in lines[first + 1 : first + 15]:
                for j in range(100):
                    h[j] += int(row[40 + offset + 2 * j])
            rows.append(h)
        parts[label] = rows
    return parts


def verify_count(table, report):
    """The signed identities bound every deficient-rank model. Check attainability separately."""
    p = [[F(c, sum(r)) for c in r] for r in table]
    k = len(p[0])
    r = F(*report["lower"])
    need(report["rank"] == report["bands"] == k and r > 0, "rank")
    remaining = set(combinations(range(k), 2))
    for cert in report["pairs"]:
        a, b = cert["pair"]
        remaining.remove((a, b))
        entries = cert["signed_rows"]
        need(
            all(0 <= j < len(p) for j, x in entries)
            and len({j for j, _ in entries}) == len(entries),
            "invalid row",
        )
        actual = 1 / sum(abs(F(*x)) for j, x in entries)
        need(actual == F(*cert["value"]) and actual >= r, "lower bound")
        for i in range(k):
            val = sum(F(*x) * p[j][i] for j, x in entries)
            need(val == int(i == a) - int(i == b), "coordinate difference")
    need(not remaining, "missing pair")
    upper = report["attaining"]
    components = [point(q) for q in upper["templates"]]
    need(len(components) == k - 1 and all(len(q) == k for q in components), "too many profiles")
    distances = []
    for row, beta in zip(p, upper["mix"], strict=True):
        weights = point(beta)
        need(len(weights) == k - 1, "wrong mixture order")
        reconstructed = [
            sum(a * v[j] for a, v in zip(weights, components, strict=True)) for j in range(k)
        ]
        distances.append(sum(abs(a - b) for a, b in zip(row, reconstructed, strict=True)) / 2)
    need(max(distances) == r, "fit and lower bound do not meet")
    return r


def triangle(rows, proof, radius):
    # The mass vector of an exact mixture has a constant projection.
    vertices = [point(p) for p in proof["templates"]]
    need(len(vertices) == 2, "need a line")
    for p, b in zip(rows, proof["mix"], strict=True):
        t = F(*b)
        need(0 <= t <= 1, "mixture fraction")
        restored = [(1 - t) * u + t * v for u, v in zip(*vertices, strict=True)]
        need(
            sum(abs(u - v) for u, v in zip(p, restored, strict=True)) <= 2 * radius,
            "triangle coverage",
        )


def width(rows):
    """Search for the largest group inside any strip of width twice EPS.

    The archived points are interior at this allowance. In each sector
    projection order changes only when a pair ties, so a narrowest strip
    on any chosen subset has a minimizing orientation in this list.
    """
    need(min(min(row) for row in rows) >= EPS, "requires interior")
    depth = 0
    for j in range(3):
        k = (j + 1) % 3
        angles = {ZERO, ONE}
        for a, b in combinations(rows, 2):
            if a[k] == b[k]:
                continue
            u = (a[j] - b[j]) / (b[k] - a[k])
            if 0 <= u <= 1:
                angles.add(u)
        for u in angles:
            values = sorted(row[j] + u * row[k] for row in rows)
            left = 0
            for i, y in enumerate(values):
                while y - values[left] > 2 * EPS:
                    left += 1
                depth = max(depth, i - left + 1)
    return depth


def observe(rows, n):
    """Predict component counts by listing extrema at all slope breakpoints."""
    limits = [[] for _ in range(3)]
    for hi, mid, lo in ((0, 1, 2), (0, 2, 1), (1, 0, 2)):
        # Each previous projection has radius EPS for this interior data.
        lines = [(v[hi] + s * EPS, v[mid]) for v in rows for s in (-1, 1)]
        levels = [(ZERO, ZERO), (ONE, ZERO), (ZERO, ONE)]
        cuts = {ZERO, ONE}
        for (a, b), (c, d) in combinations(lines + levels, 2):
            if b != d and 0 <= (x := (a - c) / (d - b)) <= 1:
                cuts.add(x)
        values = [[] for _ in range(3)]
        for x in cuts:
            minimum = max(v[hi] + x * v[mid] - EPS for v in rows)
            maximum = min(v[hi] + x * v[mid] + EPS for v in rows)
            if minimum > maximum:
                continue
            # Clipped simplex vertices. Along an edge each coordinate
            # varies as a ratio of affine functions between breakpoints.
            scores = {hi: ONE, mid: x, lo: ZERO}
            for i, j, k in permutations(range(3)):
                if minimum <= scores[i] <= maximum:
                    values[i].append(ONE)
                    values[j].append(ZERO)
                    values[k].append(ZERO)
                if scores[i] != scores[j]:
                    for level in (minimum, maximum):
                        alpha = (level - scores[j]) / (scores[i] - scores[j])
                        if 0 <= alpha <= 1:
                            values[i].append(alpha)
                            values[j].append(ONE - alpha)
                            values[k].append(ZERO)
        for j, v in enumerate(values):
            if v:
                a = max(0, ceil(n * (min(v) - EPS)))
                b = min(n, floor(n * (max(v) + EPS)))
                if a <= b:
                    limits[j].append((a, b))
    out = []
    for pieces in limits:
        allowed = []
        for a, b in sorted(pieces):
            if allowed and a <= allowed[-1][1] + 1:
                allowed[-1][1] = max(allowed[-1][1], b)
            else:
                allowed.append([a, b])
        out.append(allowed)
    return out


def audit(raw=False):
    tables = json.loads(RECORD.read_bytes())
    proof = json.loads(STUDY.read_bytes())
    need(sha256(RECORD.read_bytes()).hexdigest() == proof["counts"], "changed counts")
    need(tables["edges"] == [400, 1100, 1300, 1400, 1500, 1800, 1900, 2400], "bands")
    need(
        set(tables["quarters"])
        == set(proof["dates"])
        == {"2021-01-11", "2021-11-03", "2021-12-09"},
        "dates",
    )
    output = {}
    for day, parts in tables["quarters"].items():
        fresh = originals(day) if raw else None
        for side in ["A", "B"]:
            profiles = parts[side]
            item = proof["dates"][day][side]
            need(
                len(profiles) == 32 and all(len(r) == 7 and min(r) >= 0 for r in profiles),
                "histograms",
            )
            if raw:
                bands = [v // 20 - 20 for v in tables["edges"]]
                need(
                    profiles
                    == [[sum(row[a:b]) for a, b in pairwise(bands)] for row in fresh[side]],
                    "fresh bins",
                )
            result = {}
            for k, cuts in ((3, (0, 3, 5, 7)), (4, (0, 1, 4, 6, 7)), (5, (0, 1, 2, 4, 5, 7))):
                need(tables["bands"][str(k)] == [tables["edges"][u] for u in cuts], "coordinates")
                table = [[sum(r[a:b]) for a, b in pairwise(cuts)] for r in profiles]
                r = verify_count(table, item["rank"][str(k)])
                result[str(k)] = [r.numerator, r.denominator]
                if k == 3:
                    three = table
                    pts = [[F(c, sum(row)) for c in row] for row in three]
                    triangle(pts, item["triangle"]["witness"], r)
                    need(
                        r == F(*item["triangle"]["low"]) == F(*item["triangle"]["high"]),
                        "triangle radius",
                    )
            inside = item["at_two_percent"]
            best = width(pts)
            need(
                sorted(inside["kept"] + inside["dropped"]) == list(range(32))
                and len(inside["kept"]) == best,
                "outlier threshold",
            )
            triangle([pts[i] for i in inside["kept"]], inside["witness"], EPS)
            result["kept"] = best
            if day == "2021-01-11":
                q = item["query"]
                need(q["earlier"] == [14, 20] and q["later"] == 26, "times")
                n = sum(three[26])
                allowed = observe([pts[14], pts[20]], n)
                counts = []
                for j, candidate in enumerate(q["plan"]["candidates"]):
                    need(candidate["allowed"] == allowed[j], "allowed answers")
                    count = sum(b - a + 1 for a, b in allowed[j])
                    counts.append(count)
                    need(candidate["excluded"] == n + 1 - count, "exclusions")
                    need(
                        q["replies"][j]["feasible"]
                        == any(a <= three[26][j] <= b for a, b in allowed[j]),
                        "readback",
                    )
                need(
                    counts[1] < min(counts[0], counts[2])
                    and q["plan"]["recommended"] == ["middle"],
                    "next count",
                )
                result["middle"] = allowed[1]
                result["reported"] = three[26][1]
            output[day + "/" + side] = result
    return {"schema": "closure-profile-check/1", "verified": output}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", action="store_true")
    calculated = audit(p.parse_args().raw)
    need(calculated == json.loads(CHECK.read_bytes()), "verification totals")
    print(json.dumps(calculated, sort_keys=True))
