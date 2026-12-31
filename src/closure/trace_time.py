"""Compare the next and preceding intervals at an identical set of frequencies."""

from __future__ import annotations

from .trace_forecast import DAILY, change, grid
from .trace_sign import sign


def contrast(issued, ranges, day, days):
    """Evaluate the original decisions at t on the shared t-1,t,t+1 support."""
    slots = grid(ranges, day, days)
    rows = []
    counts = [0] * days
    for r in issued:
        j = r["slot"]
        p = (r["sign"] or {}).get("direction", 0)
        if not p or not 0 < j % DAILY < DAILY - 1 or any(k not in slots for k in (j - 1, j, j + 1)):
            continue
        a, b, c = (slots[k][1] for k in (j - 1, j, j + 1))
        basis = {f: b[f] for f in a.keys() & b.keys() & c.keys()}
        left = change(a, basis)
        right = change(basis, c)
        if not left or not right:
            continue
        rows.append(
            {"slot": j, "support": len(basis), "direction": p, "before": left, "after": right}
        )
        counts[j // DAILY] += 1
    n = len(rows)
    forward = sum(r["direction"] == sign(r["after"]) for r in rows)
    previous = sum(r["direction"] == sign(r["before"]) for r in rows)
    best = max(previous, n - previous)
    ok = n >= 80 and sum(x >= 20 for x in counts) >= 2
    return {
        "n": n,
        "counts": counts,
        "forward": forward,
        "previous": previous,
        "opposite": n - previous,
        "supported": ok,
        "pass": ok and 20 * (forward - best) >= n,
        "rows": rows,
    }
