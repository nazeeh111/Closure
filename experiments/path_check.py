"""Independently check all single omissions and competing explanations, without NumPy."""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

if __package__:
    from . import ray_check as rc
else:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ray_check as rc

ROOT = Path(__file__).resolve().parents[1]
CHANNELS = (-5, -4, -3, -2, 0, 2, 3, 4, 5)


def observed(site="target", level=1):
    rows = rc.tones(site, level)
    for r in rc.read("evidence/ray-outcome.json")["outcomes"]:
        if r["level"] == level and r["site"] == site:
            left, right = r["first"], r["second"]
            angle = right["phase_mdeg"] - left["phase_mdeg"]
            a, b = left["amplitude"], right["amplitude"]
            g, h = max(left["guards"]), max(right["guards"])
            rc.require(a >= 3 * g and b >= 3 * h and min(a, b) > 0, "coverage")
            rows.append((r["khz"], a, b, g, h, rc.cosine(angle), rc.cosine(90000 - angle)))
    rows.sort()
    rc.require(tuple(t[0] for t in rows) == CHANNELS, "incomplete observations")
    return rows


def triple(row, model, tol, guards):
    """Use complex integer powers with one common denominator per frequency."""
    k, a, b, g, h, c, s = row
    if not guards:
        g, h = a, b

    def phase(pair):
        x, y = pair
        d = (x * x + y * y) ** abs(k)
        rc.require(d > 0, "invalid phase")
        return (*rc.power((x, -y if k < 0 else y), 2 * abs(k)), d)

    u, v, w = map(phase, model["rotations"])

    def value(mix):
        (r, t), (y, z), (m, n) = mix
        i, j = rc.times((y, z), u[:2])
        p, q = rc.times((m, n), v[:2])
        return ((r * u[2] + i) * v[2] + p * u[2], (t * u[2] + j) * v[2] + q * u[2])

    d, e = value(model["mix"][:3])
    t, y = rc.times(value(model["mix"][3:]), w[:2])
    d *= w[2]
    e *= w[2]
    rc.require(d * d + e * e > 0, "null earlier value")
    r, q = rc.times((c, s), (d, e))
    diff = (b * r - rc.Q * a * t) ** 2 + (b * q - rc.Q * a * y) ** 2
    first = tol * h * rc.Q - 2 * b
    x = first * first * (d * d + e * e)
    z = (tol * g * rc.Q) ** 2 * (t * t + y * y)
    rc.require(first >= 0 and (diff < x + z or (diff - x - z) ** 2 <= 4 * x * z), "three-copy fit")


def verify_case(t, params, row):
    rc.require(
        all(row[z] == params[z] for z in ("omit_khz", "basis", "possible", "excluded")),
        "changed case",
    )
    seen = [r for r in t if r[0] not in row["omit_khz"]]
    a, b = F(row["excluded"], 10000), F(row["possible"], 10000)
    rc.require(0 < a < b, "invalid bracket")
    rc.validate_fit(params["fit"], seen, b, guards=row["basis"] == "guard")
    tree = row["cover"]
    cells = rc.indices(tree)
    rc.require(len(tree) == 2 and set(cells) <= {0, 1}, "tree labels")
    n = 0
    span = max(abs(r[0]) for r in seen)
    for j, proposal in enumerate([None, params["weights"]]):
        if j not in cells:
            continue
        nets = rc.control(rc.weights(seen, proposal, a, row["basis"]), span)
        n += rc.leaves(tree[0], j, nets)
        for table in nets[2:]:
            for line in table:
                line[1::2] = [-x for x in line[1::2]]
        n += rc.leaves(tree[1], j, nets)
    rc.require(n == len(cells), "missing leaf")
    return n


def diagnosis(cases):
    """Independently derive the interval where only the carrier can repair a pair."""
    full = cases[()]
    low = cases[(0,)]["possible"]
    high = min(cases[(k,)]["excluded"] for k in CHANNELS if k)
    first = min(cases[(k,)]["excluded"] for k in CHANNELS)
    rc.require(0 < first < low <= high <= full["excluded"], "no single omission interval")
    return {
        "none_through": first,
        "only_center_from": low,
        "only_center_through": high,
        "alternative_by": min(cases[(k,)]["possible"] for k in CHANNELS if k),
    }


def audit(*, progress=False):
    study = rc.read("evidence/path-study.json")
    for path, digest in study["data"].items():
        rc.require(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, "data changed")
    params = rc.read("experiments/path-candidates.json")
    tones = observed()
    cases = {"relative": {}, "guard": {}}
    n = 0
    for candidate, row in zip(params["cases"], study["cases"], strict=True):
        group = cases[row["basis"]]
        key = tuple(row["omit_khz"])
        rc.require(key not in group, "duplicate case")
        group[key] = row
        count = verify_case(tones, candidate, row)
        n += count
        if progress:
            print("PASS", row["basis"], key, count, flush=True)
    out = {}
    for name, group in cases.items():
        rc.require(set(group) == {(), (-5, 5), *((i,) for i in CHANNELS)}, "missing case")
        out[name] = diagnosis(group)
        for level, d in study["decisions"][name].items():
            L = int(level)
            repairs = [i for i in CHANNELS if L >= group[(i,)]["possible"]]
            gaps = [i for i in CHANNELS if group[(i,)]["excluded"] < L < group[(i,)]["possible"]]
            rc.require(
                group[()]["excluded"] >= L
                and d
                == {
                    "all": "excluded",
                    "possible_omissions_khz": repairs,
                    "open_omissions_khz": gaps,
                    "unique_omission_khz": repairs[0] if len(repairs) == 1 and not gaps else None,
                },
                "diagnosis",
            )
        for row in tones:
            triple(
                row, params["three"][name], F(study["three_upper"][name], 10000), name == "guard"
            )
    for i in (1, 2, 4):
        rc.validate_fit(params["pilot"][str(i)], observed("pilot", i), F(1, 100))
    rc.require(
        study["pilot_upper"] == 100 and study["three_upper"] == {"relative": 409, "guard": 4600},
        "upper limits",
    )
    return {
        "schema": "closure-paths-check/1",
        "intervals": out,
        "rectangles": n,
        "brackets": 22,
        "triple_fits": 2,
        "pilot_examples": 3,
    }


if __name__ == "__main__":
    result = audit(progress=True)
    rc.require(result == rc.read("evidence/path-check.json"), "summary changed")
    print(json.dumps(result, sort_keys=True))
