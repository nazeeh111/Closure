"""Register 023. Ask exactly what the archive can still answer after register 022."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations
from statistics import median

from closure import mesh, mesh_cli, recheck, repair

from . import data, field_archive
from . import transfer_study as t

PLAN = data.EVIDENCE / "bridge-prediction.json"
RECEIPT = data.EVIDENCE / "bridge-readback.json"
OUTCOME = data.EVIDENCE / "bridge-outcome.json"
TAG = "predictions-023"
INPUTS = (
    "experiments/BRIDGE.md",
    "experiments/bridge.py",
    "src/closure/recheck.py",
    "src/closure/mesh_cli.py",
    "src/closure/repair.py",
    "src/closure/mesh.py",
    "src/closure/mixture.py",
    "src/closure/trace_field.py",
    "src/closure/meshview/transfer.csv",
    "evidence/transfer-proof.json",
    "evidence/transfer-outcome.json",
    "evidence/transfer-prediction.json",
    "evidence/transfer-issued.json",
    *t.INPUTS,
)
METRICS = ("network", "scaled", "fixed", "zero")


def check_public():
    field_archive.check(TAG, RECEIPT, [PLAN], [OUTCOME], INPUTS)


def initial():
    rows, _, _nodes = mesh_cli.parse(mesh_cli.EXAMPLE.read_bytes())
    proof = json.loads((data.EVIDENCE / "transfer-proof.json").read_bytes())["sets"]["primary"]
    if data.digest(mesh_cli.EXAMPLE) != proof["example"]:
        raise ValueError("wrong primary graph")
    fits = repair.search(rows, extra=F(1, 2), limit=2)
    if [r["removed"] for r in fits["answers"]] != [["e33", "e501"], ["e33", "e936"]]:
        raise ValueError("different repairs")
    network = repair.discriminate(rows, fits, extra=F(1, 2))
    return rows, fits, {tuple(r["nodes"]): r for r in network["options"]}


def recover_ids(original):
    ids = {}
    used = {}
    direct = set()

    def code(key):
        return ids.setdefault(key, f"R{len(ids) + 1:02}")

    for item in original:
        pair = item["pair"]
        used[item["key"]] = pair
        if item["primary"]:
            a, b = pair
            if item["sign"] < 0:
                a, b = b, a
            direct.add(tuple(sorted((code(b), code(a)))))
    return ids, used, direct


def proposals(grid, original):
    ids, taken, direct = recover_ids(original)
    rows, _, choices = initial()
    if {tuple(sorted((r.start, r.end))) for r in rows} != direct:
        raise ValueError("different receiver numbering")
    previous = {}
    seen = set()
    subset = []
    count = 0
    for minute, groups in sorted(grid.items()):
        acquired = defaultdict(list)
        for (band, x), g in sorted(groups.items()):
            tx = minute, band, x
            if tx in taken:
                continue
            radios = sorted([v for v in g if v in ids], key=ids.get)
            for a, b in combinations(radios, 2):
                pair = ids[a], ids[b]
                if band == 14:
                    acquired[pair].append(F(g[b] - g[a]))
                    continue
                if minute < 10080 or pair not in previous:
                    continue
                age, d = previous[pair]
                age = minute - age
                item = choices[pair]
                if age > 60 or any(l is None for l, u in item["intervals"]):
                    continue
                count += 1
                primary = pair not in direct and pair not in seen
                seen.add(pair)
                split = item["gap"] > 0
                if not (primary or split):
                    continue
                s = F(t.UNIT[band], t.DONOR)
                issued = {
                    "nodes": list(pair),
                    "day": minute // 1440 + 1,
                    "age": age,
                    "band": band,
                    "primary": primary,
                    "diagnostic": split,
                    "donor_twice": int(d * 2),
                    "projection": recheck.predict(item["intervals"], d, s),
                }
                subset.append((issued, tx, (a, b)))
        for pair, v in acquired.items():
            previous[pair] = minute, median(v)
    return subset, count


def build(offline):
    t.check_public(True)
    path = field_archive.source(t.SPEC, offline)
    if data.digest(path) != json.loads(t.ISSUE.read_bytes())["archive"]:
        raise ValueError("source differs from the earlier campaign")
    table, _ = t.layout(path, False)
    original, _ = t.choose(table, False)
    selected, n = proposals(table, original)
    fields = [v for v, burst, pair in selected]
    return (
        {
            "schema": "closure-bridge-forecast/1",
            "archive": data.digest(path),
            "inputs": field_archive.inputs(INPUTS),
            "available": n,
            "rows": fields,
        },
        selected,
        path,
    )


def forecast(*, offline):
    return build(offline)[0]


def answers(path, selected):
    check_public()
    queries = defaultdict(set)
    for _item, key, pair in selected:
        queries[key].update(pair)
    obs = {}
    for key, i, row in t.records(path, False):
        if key in queries and i in queries[key]:
            if (key, i) in obs:
                raise ValueError("duplicate selected receiver")
            obs[key, i] = int(row["frequency"])
    return [obs[k, b] - obs[k, a] for r, k, (a, b) in selected]


def evaluate(predicted, readings):
    a, models, _ = initial()
    primary = []
    diagnostics = []
    new = []
    for j, (r, y) in enumerate(zip(predicted, readings, strict=True), 1):
        row = {"row": j, "reply": y, **recheck.score(r["projection"], y)}
        if r["primary"]:
            primary.append(row)
        if r["diagnostic"]:
            diagnostics.append(row)
            new.append(
                repair.transfer(
                    f"q{j}", *r["nodes"], F(r["donor_twice"], 2), y, F(t.UNIT[r["band"]], t.DONOR)
                )
            )
    n = len(primary)
    total = {k: sum(r[k] for r in primary) for k in METRICS}
    tests = {
        "80_percent": 5 * total["network"] >= 4 * n,
        "over_others": total["network"] > max(total[k] for k in METRICS[1:]),
    }
    sufficient = n >= 60
    status = ("pass" if all(tests.values()) else "fail") if sufficient else "insufficient"
    still = []
    for i, m in enumerate(models["answers"]):
        graph = [v for v in a if v.key not in m["removed"]] + new
        answer = mesh.diagnose(graph, extra=F(1, 2))
        still.append(answer["conflict"] is None)
        if still[-1] and not all(r["branches"][i] for r in diagnostics):
            raise ArithmeticError("impossible acceptance")
    diagnostic = (
        "insufficient" if len(diagnostics) != 3 else ("pass" if sum(still) == 1 else "fail")
    )
    return {
        "schema": "closure-bridge-score/1",
        "prediction": data.digest(PLAN),
        "primary": primary,
        "scores": total,
        "criteria": tests,
        "n": n,
        "decision": status,
        "diagnostics": diagnostics,
        "survive": still,
        "diagnostic_decision": diagnostic,
    }


def score(*, offline):
    check_public()
    plan, private, path = build(offline)
    if PLAN.read_bytes() != data.canonical(plan).encode():
        raise ValueError("different public proposals")
    return evaluate(plan["rows"], answers(path, private))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["predict", "reveal"])
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    if args.phase == "predict":
        q = forecast(offline=args.offline)
        data.write(PLAN, q)
        print(
            q["available"],
            sum(a["primary"] for a in q["rows"]),
            sum(a["diagnostic"] for a in q["rows"]),
        )
        print([(a["nodes"], a["projection"]["bands"]) for a in q["rows"] if a["diagnostic"]])
    else:
        q = score(offline=args.offline)
        data.write(OUTCOME, q)
        print(q["scores"], q["decision"], q["diagnostic_decision"], q["survive"], q["diagnostics"])


if __name__ == "__main__":
    main()
