"""A single-file local sweep viewer. No raw range profiles, network or external fonts."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from . import comparison_html, trace_forecast, trace_io, trace_panel, trace_sign

ROOT = Path(__file__).with_name("traceview")


def groups(word):
    """Sign counts and contributions in twelve bins on the actual frequency span."""
    lo, hi = min(word), max(word)
    buckets = [[0, 0, 0] for _ in range(12)]
    weights = trace_sign.leverage(word)
    for f, value in word.items():
        index = min(11, (f - lo) * 12 // (hi - lo))
        buckets[index][int(value > 0)] += 1
        buckets[index][2] += value * weights[f]
    return {"lo": lo, "hi": hi, "bins": buckets}


def station(summary, details, *, code, name, mode="O", selected=None, registered=False):
    rows = []
    info = {r["slot"]: r for r in details}
    for r in summary["rows"]:
        slot = r["slot"]
        if slot % 96 == 95:
            continue
        sign = r["sign"] or {}
        q = info.get(slot, {})
        bins = [[a, b, str(c)] for a, b, c in q.get("bins", [])]
        rows.append(
            {
                "slot": slot,
                "utc": r["utc"],
                "at": r["read_utc"],
                "n": r["support"],
                "dir": sign.get("direction", 0),
                "vote": sign.get("vote", 0),
                "slope": sign.get("slope", 0),
                "flips": sign.get("changes"),
                "delta": r["delta"],
                "bins": bins,
                **{k: q[k] for k in ("lo", "hi", "shortest", "ordered", "mixed", "loss") if k in q},
            }
        )
    candidates = [r["slot"] for r in rows if r["dir"] and r["delta"]]
    default = next(iter(candidates), next((r["slot"] for r in rows if r["dir"]), 0))
    return {
        "name": name,
        "code": code,
        "mode": mode,
        "registered": registered,
        "selected": selected if selected is not None else default,
        "rows": rows,
    }


def render(cases, *, notice="", recovery=None):
    return comparison_html.pack(ROOT, {"cases": cases, "recovery": recovery}, notice)


def local(source, issued, score):
    snapshot = trace_io.snapshot(source)
    if snapshot.identity() != issued["source"]:
        raise ValueError("input changed before rendering")
    mode = issued["polarization"]
    site, records = snapshot.read("signs", mode)
    grid = trace_forecast.grid(records, date.fromisoformat(issued["start"]), issued["days"])
    extra = []
    for r in score["local"]["rows"]:
        if not (r["sign"] and r["sign"]["direction"]):
            continue
        w = grid[r["slot"]][1]
        # Include no raw levels or individual sign values in the page.
        failures = trace_panel.faults(w)
        extra.append(
            {
                "slot": r["slot"],
                "shortest": len(trace_panel.shortest(w)),
                "ordered": trace_panel.stop_at(w),
                "mixed": failures["minimum_mixed"],
                "loss": len(failures["drop_hz"]),
                **groups(w),
            }
        )
    entry = station(score["local"], extra, code=site, name=site, mode=mode)
    entry["digest"] = score["forecast_sha256"]
    return render(
        [entry],
        notice="Local analysis. Closure software GPL-3.0-or-later. Source data retain their own terms.",
    )
