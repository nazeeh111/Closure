"""What has to be set aside when a single faulty station or reused report can affect many comparisons?"""

from __future__ import annotations

import json
from fractions import Fraction as F

from closure import conflicts, mesh_cli, next_offset
from closure.mixture import encode

from . import bridge, data, transfer_proof
from . import transfer_study as t

EXPANDED = mesh_cli.EXAMPLE.with_name("expanded.csv")


def expanded():
    bridge.check_public()
    slots = json.loads(bridge.PLAN.read_bytes())["rows"]
    score = json.loads(bridge.OUTCOME.read_bytes())
    measured = {v["row"]: v["reply"] for k in ("primary", "diagnostics") for v in score[k]}
    lines = [
        (j, *p["nodes"], p["donor_twice"], t.UNIT[p["band"]], measured[j], p["age"])
        for j, p in enumerate(slots, 1)
    ]
    more = transfer_proof.sheet(lines).splitlines(keepends=True)[1:]
    return mesh_cli.EXAMPLE.read_bytes() + b"".join(b"q" + line[1:] for line in more)


def dependency(*, offline=True):
    bridge.check_public()
    path = bridge.field_archive.source(t.SPEC, offline)
    grid, _ = t.layout(path, False)
    original, _ = t.choose(grid, False)
    alternative, _ = bridge.proposals(grid, original)
    # Track every original report supplying either the new contrast or
    # the last donor median. IDs are local ordinals. No station names leave.
    reports = {}
    groups = {}

    def add(name, key, pair, age):
        when, band, x = key
        donor = when - age
        members = [(when, band, x, z) for z in pair]
        for (b, tx), values in sorted(grid[donor].items()):
            if b == 14 and set(pair) <= values.keys():
                members.extend((donor, 14, tx, z) for z in pair)
        if len(members) < 4:
            raise ValueError("no earlier common transmitter")
        groups[name] = sorted(reports.setdefault(v, f"d{len(reports) + 1}") for v in members)

    for i, row in enumerate(original, 1):
        if row["primary"]:
            add(f"e{i}", row["key"], row["pair"], row["age"])
    for j, (q, key, pair) in enumerate(alternative, 1):
        add(f"q{j}", key, pair, q["age"])
    return groups


def study(*, offline):
    if EXPANDED.read_bytes() != expanded():
        raise ValueError("different comparison list")
    observations, _, _ = mesh_cli.parse(EXPANDED.read_bytes())
    reports = dependency(offline=offline)
    networks = {
        "comparison": {r.key: [r.key] for r in observations},
        "receiver": {r.key: sorted((r.start, r.end)) for r in observations},
        "report": reports,
    }
    results = {}
    for k, groups in networks.items():
        result = conflicts.compressed(observations, extra=F(1, 2), groups=groups)
        # Keep the original certificates in compact form. Any assignments at
        # tied solutions can be recovered by shortest paths from the table.
        result["groups"] = groups
        result["constraints"] = len(observations)
        result["entities"] = len(set().union(*map(set, groups.values())))
        result["designs"] = [
            next_offset.choices(observations, result, extra=F(1, 2), error=eps)
            for eps in [F(0), F(1, 2)]
        ]
        results[k] = result
    return encode(
        {
            "schema": "closure-conflict-families/1",
            "input": data.digest(EXPANDED),
            "results": results,
        }
    )


if __name__ == "__main__":
    if not EXPANDED.exists():
        with EXPANDED.open("xb") as h:
            h.write(expanded())
    out = study(offline=True)
    for k, r in out["results"].items():
        print(
            k,
            r["entities"],
            r["minimum"],
            len(r["repairs"]),
            len(r["conflicts"]),
            r["necessary"],
            flush=True,
        )
    data.write(data.EVIDENCE / "bridge-faults.json", out)
