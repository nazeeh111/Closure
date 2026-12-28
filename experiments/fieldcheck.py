"""Pass the six historical files through the volunteer packet interface, end to end."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from closure.fragments import clip
from closure.network import Plan, decode, encode
from closure.recovery import match
from closure.station import station_grape

from .data import EVIDENCE, ROOT, write
from .matching import CHANNELS, EXPERIMENTS, file_for

GRIDS = {1: "EN91fh", 2: "EN91fl", 3: "EN91fh", 4: "EN91fl", 24: "JO33kg", 35: "JO33lg"}


def reduce(node):
    path = file_for(node, "targets" if node in (3, 35) else "inputs")
    key = f"N{node:07d}"
    cfg = json.loads((ROOT / "examples/neighbors.json").read_text())
    item = cfg["paths"]["N0000024"]
    item.update(
        grid=GRIDS[node],
        carrier_hz=CHANNELS[node],
        beacon="CHU" if node in (4, 24, 35) else "WWV",
        station=key,
    )
    cfg.update(paths={key: item}, start_utc="2022-01-15T00:00:00Z", epochs=8640)
    plan = Plan(cfg)
    hours = [[] for _ in range(24)]
    for t, observation in station_grape(path, plan, key, mask_conflicts=True):
        # One second is a declared example for packet gating, not a hardware certification.
        packet = decode(encode(plan.packet(key, t, observation, 1)))
        hours[(t - plan.start) // 3600].append(packet)
    blocks = []
    for hour, rows in enumerate(hours):
        if not rows:
            blocks.extend([[None] * 90 for _ in range(4)])
            continue
        parts = clip(plan, key, rows, start=plan.start + hour * 3600, role="reference")
        blocks.extend(parts["reference"])
    return blocks


def audit():
    data = {k: reduce(k) for k in GRIDS}
    targets = json.loads((EVIDENCE / "neighbor-scores.json").read_text())
    cases = {}
    for site, (ref, query, control) in EXPERIMENTS.items():
        cases[site] = {}
        for name, source in [("doppler", ref), ("other", control), ("reversed", ref)]:
            table = targets[site]["comparisons"][name]["rows"]
            rows = [v for h in table for v in h["independent"]]
            preds = []
            for i, part in enumerate(data[query]):
                base = i // 4 * 4
                unknown = part[::-1] if name == "reversed" else part
                preds.append(match(data[source][base : base + 4], unknown)["choice"])
            cases[site][name] = {
                "compared": sum(r is not None for r in preds),
                "matched": sum(r == k % 4 for k, r in enumerate(preds)),
                "changed_from_register": [
                    k for k, (v, r) in enumerate(zip(rows, preds, strict=True)) if v["choice"] != r
                ],
            }
    return {
        "cases": cases,
        "bins_per_receiver": 8640,
        "missing_or_rejected": {
            str(k): sum(v is None for row in parts for v in row) for k, parts in data.items()
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    write(p.parse_args().out, audit())
