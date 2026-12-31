"""Post-reveal question. How much *additional* support could settle the Tromsø test?"""

from __future__ import annotations

import json
from collections import Counter

from closure import range_design, sao4, trace_forecast

from . import arctic, data


def study(*, offline=True):
    arctic.check_public(True)
    paths = arctic.inputs.acquire(offline=offline)
    _, records = sao4.batch(paths, "ranges", arctic.TARGET)
    grid = {j: r for j, (_, r) in trace_forecast.grid(records, arctic.DAY, arctic.DAYS).items()}
    rows = json.loads(arctic.OUTCOME.read_bytes())["local"]["rows"]
    counts = Counter()
    for r in rows:
        if r["slot"] % 96 == 95:
            continue
        j = r["slot"]
        if not r["read_utc"]:
            key = "missing"
        elif not r["support"]:
            key = "no_signs"
        elif r["support"] < 20:
            key = "few_signs"
        elif not r["sign"] or not r["sign"]["direction"]:
            key = "other_abstention"
        elif r["paired"]:
            key = "scored"
        elif r["truth"] == 0:
            key = "zero"
        elif not grid[j] or not grid[j + 1]:
            key = "empty_endpoint"
        else:
            key = "too_few_matches"
        counts[key] += 1
    return {
        "schema": "closure-arctic-design/1",
        "observed": dict(counts),
        **range_design.search(grid, rows),
    }


if __name__ == "__main__":
    data.write(data.EVIDENCE / "arctic-design.json", study())
