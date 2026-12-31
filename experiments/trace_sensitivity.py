"""After-reveal checks. Compute sign stability, disagreement and timing controls."""

from __future__ import annotations

import json
from collections import Counter

from closure import trace_budget

from . import data


def study():
    observed = json.loads((data.EVIDENCE / "trace-outcome.json").read_bytes())["local"]
    rows = observed["rows"]
    matched = [r for r in rows if r["paired"]]
    collisions = [r for r in matched if r["sign"]["vote"] == -r["sign"]["direction"]]
    miss = [r for r in rows if not r["paired"] and r["sign"] and r["sign"]["direction"]]
    # Fixed eligible slots. The response never enters predictor construction.
    earlier = []
    for lead in range(-8, 9):
        pairs = []
        for r in rows:
            j = r["slot"] + lead
            if (
                r["sign"]
                and r["sign"]["direction"]
                and r["slot"] // 96 == j // 96
                and rows[j]["truth"]
            ):
                pairs.append((r["sign"]["direction"], rows[j]["truth"]))
        earlier.append({"steps": lead, "paired": len(pairs), "hits": sum(a == b for a, b in pairs)})
    challenges = trace_budget.stability(rows)
    d = Counter("missing" if r["truth"] is None else "tie" for r in miss)
    return {
        "schema": "closure-trace-sensitivity/1",
        "label_budget": challenges,
        "unscored": dict(d),
        "disagree": len(collisions),
        "win_on_disagreement": sum(r["truth"] == r["sign"]["direction"] for r in collisions),
        "direction_by_lag": earlier,
    }


if __name__ == "__main__":
    data.write(data.EVIDENCE / "trace-sensitivity.json", study())
