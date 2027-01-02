"""Standard-library verification of the two competing repairs and radio rechecks."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
from pathlib import Path

if __package__:
    from . import repair_check as rc
    from . import transfer_check as tc
else:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import repair_check as rc
    import transfer_check as tc

E = rc.PROOF.parent
check = rc.require


def load(name):
    return json.loads((E / f"bridge-{name}.json").read_bytes())


def contrast(row, y):
    k = tc.NOMINAL[row["band"]]
    d = F(row["donor_twice"], 2)
    return (
        *row["nodes"],
        (140971 * y - k * d) / (140971 - k),
        F(140971 + k, abs(140971 - k)),
        F(2 * k * row["age"], abs(140971 - k)),
    )


def forecasts(tables, u, v, band, twice):
    # Work on the doubled-frequency grid. The upper bound is also
    # reconstructed as the negative of a bound in reverse orientation.
    k = tc.NOMINAL[band]
    out = []
    for d in tables:
        a, b = sorted([(140971 - k) * z for z in (-d[v, u], d[u, v])])
        left = (2 * a + twice * k - 2 * (140971 + k)) / 281942
        right = (2 * b + twice * k + 2 * (140971 + k)) / 281942
        out.append([-((-left) // 1), right // 1])
    return out


def fresh(plan):
    historical = list(tc.measurements())
    ids = {}
    for _, a, (hi, lo), _, _name in historical:
        if a["primary"]:
            for r in (lo, hi):
                ids.setdefault(r, f"R{len(ids) + 1:02}")
    base = rc.records(rc.SHEET)
    for index, r, (hi, lo), y, _name in historical:
        if r["primary"]:
            check(contrast({"nodes": [ids[lo], ids[hi]], **r}, y) == base[f"e{index + 1}"])
    expected = {tuple(sorted(v[:2])) for v in base.values()}
    models = []
    for omitted in (("e33", "e501"), ("e33", "e936")):
        models.append(rc.distances(sorted(ids.values()), rc.system(base, F(1, 2), omitted=omitted)))
    table, _ = tc.grid()
    old = defaultdict(lambda: defaultdict(list))
    forbidden = set()
    # Rebuild 022's occupied transmissions from the presence of any
    # candidate with disjoint sets. Do not read further frequency values.
    for key, station in sorted(table.items()):
        t, b, _x = key
        for low, hi in combinations(sorted(station), 2):
            if b == 14:
                old[low, hi][t].append(int(station[hi][14]) - int(station[low][14]))
                continue
            if t < 10080:
                continue
            hist = old[low, hi]
            z = next((hist[j] for j in range(t - 2, t - 61, -2) if j in hist), None)
            if z is None:
                continue
            vals = sorted(z)
            q = tc.bounds(abs(vals[len(vals) // 2] + vals[(len(vals) - 1) // 2]), tc.NOMINAL[b])
            a, m, c = sorted(q.values())
            if a[1] < m[0] and m[1] < c[0]:
                forbidden.add(key)
                break
    check(len(forbidden) == len(historical))
    # Reconstruct the incidence of each raw spot, up to renaming. A
    # shared spot is one possible omission even if used in several pairs.
    usage = defaultdict(set)

    def depend(label, slot, participants, age):
        a, c = participants
        usage[slot, a].add(label)
        usage[slot, c].add(label)
        t = slot[0] - age
        for tx in by_donor[t]:
            where = t, 14, tx
            if a in table[where] and c in table[where]:
                usage[where, a].add(label)
                usage[where, c].add(label)

    by_donor = defaultdict(list)
    for when, b, kind in table:
        if b == 14:
            by_donor[when].append(kind)
    for slot, (idx, detail, ends, _, _) in zip(sorted(forbidden), historical, strict=True):
        if detail["primary"]:
            depend(f"e{idx + 1}", slot, ends, detail["age"])
    count = 0
    seen = set()
    answers = []
    for key, station in sorted(table.items()):
        t, b, _x = key
        if key in forbidden or t < 10080 or b == 14:
            continue
        for i, j in combinations(sorted(station.keys() & ids.keys(), key=ids.get), 2):
            u, v = ids[i], ids[j]
            if any((u, v) not in d for d in models):
                continue
            hist = old[tuple(sorted((i, j)))]
            last = next((h for h in range(t - 2, t - 61, -2) if h in hist), None)
            if last is None:
                continue
            count += 1
            direct = (u, v) in expected
            first = (u, v) not in seen and not direct
            seen.add((u, v))
            diagnostic = any(-a[v, u] > b0[u, v] for a, b0 in (models, models[::-1]))
            if not (first or diagnostic):
                continue
            vals = sorted(hist[last])
            twice = (1 if i < j else -1) * (vals[len(vals) // 2] + vals[(len(vals) - 1) // 2])
            z = plan["rows"][len(answers)]
            p = {k: w for k, w in z.items() if k != "projection"}
            check(
                p
                == {
                    "nodes": [u, v],
                    "band": b,
                    "day": t // 1440 + 1,
                    "age": t - last,
                    "donor_twice": twice,
                    "diagnostic": diagnostic,
                    "primary": first,
                }
            )
            check(z["projection"]["bands"] == forecasts(models, u, v, b, twice))
            depend(f"q{len(answers) + 1}", key, (i, j), t - last)
            answers.append(int(station[j][14]) - int(station[i][14]))
    check(count == plan["available"] and len(answers) == len(plan["rows"]))
    recorded = defaultdict(set)
    for edge, labels in load("faults")["results"]["report"]["groups"].items():
        for v in labels:
            recorded[v].add(edge)
    check(Counter(map(frozenset, usage.values())) == Counter(map(frozenset, recorded.values())))
    return answers


def proof_check(records, listing):
    # For each advertised optimum, recursively check that any improving
    # subset must hit a certified cycle at every depth.
    proofs = {frozenset(x["omitted"]): x for x in listing["proof"]}
    h = rc.system(records, 0)
    for n, w in enumerate(listing["profile"]):
        top = rc.f(w["extra"])
        check(len(w["omitted"]) <= n)
        rc.check_fit(rc.system(records, top, omitted=w["omitted"]), w["values"])
        front = {frozenset()}
        arcs = rc.system(records, top)
        for k in range(n + 1):
            following = set()
            for s in front:
                cycle = proofs[s]["cycle"]["walk"]
                affected = {u for u, sign in cycle}
                check(affected.isdisjoint(s))
                check(rc.walk(arcs, cycle) <= 0 and rc.walk(h, cycle) < 0)
                if k < n:
                    following.update(s | {v} for v in affected)
            front = following


def audit(*, raw=False):
    plan = load("prediction")
    scored = load("outcome")
    check(
        sha256((E / "bridge-prediction.json").read_bytes()).hexdigest()
        == scored["prediction"]
        == load("readback")["files"]["evidence/bridge-prediction.json"]
    )
    answers = {r["row"]: r["reply"] for role in ("primary", "diagnostics") for r in scored[role]}
    if raw:
        check([answers[k] for k in range(1, len(answers) + 1)] == fresh(plan))
    stats = Counter()
    original = rc.records(rc.SHEET)
    diags = {}
    extra = {}
    for j, row in enumerate(plan["rows"], 1):
        y = answers[j]
        q = row["projection"]
        ranges = [set(range(a, b + 1)) for a, b in q["bands"]]
        union = set.union(*ranges)
        check(
            len(union) == q["choices"]
            and set().union(*(set(range(a, b + 1)) for a, b in q["answers"])) == union
        )
        check(len(set.intersection(*ranges)) == q["shared"])
        detail = {"row": j, "reply": y, "branches": [y in a for a in ranges], "network": y in union}
        d = F(row["donor_twice"], 2)
        for name, center in (
            ("zero", 0),
            ("scaled", d * tc.NOMINAL[row["band"]] / 140971),
            ("fixed", d),
        ):
            a, b = q["controls"][name]
            check(
                b - a + 1 == len(union)
                and abs(center - b) < abs(center - (a - 1))
                and abs(center - a) <= abs(center - (b + 1))
            )
            detail[name] = a <= y <= b
        extra[f"q{j}"] = contrast(row, y)
        if row["diagnostic"]:
            diags[f"q{j}"] = extra[f"q{j}"]
            check(detail in scored["diagnostics"])
        if row["primary"]:
            check(detail in scored["primary"])
            for k in ("network", "scaled", "fixed", "zero"):
                stats[k] += int(detail[k])
    check(dict(stats) == scored["scores"] and len(scored["primary"]) == scored["n"] == 70)
    check(scored["decision"] == "fail" and stats["network"] < stats["scaled"])
    analysis = load("limits")
    state = []
    for m in analysis["fits"]:
        for name, added in (("before", {}), ("after", diags), ("expanded", extra)):
            bounds = original | added
            optimum = m[name]
            v = rc.f(optimum["extra"])
            levels = rc.system(bounds, v, omitted=m["removed"])
            rc.check_fit(levels, optimum["values"])
            path = optimum["limiting"]["walk"]
            check(rc.walk(levels, path) == 0 and rc.walk(rc.system(bounds, 0), path) < 0)
            if name == "after":
                state.append(v <= F(1, 2))
    check(
        state == scored["survive"] and sum(state) == 1 and scored["diagnostic_decision"] == "pass"
    )
    for k, g in (
        ("primary", original),
        ("with_diagnostic", original | diags),
        ("expanded", original | extra),
    ):
        proof_check(g, analysis[k])
    return {
        "schema": "closure-bridge-check/1",
        "complete": len(answers),
        "original": len(original),
        "diagnostic": len(diags),
        "expanded": len(original | extra),
        "scores": dict(stats),
        "survival": state,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", action="store_true")
    print(json.dumps(audit(raw=parser.parse_args().raw), sort_keys=True))
