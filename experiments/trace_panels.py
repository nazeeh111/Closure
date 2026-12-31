"""Post-reveal channel loss, disclosure, code sensitivity and local field replay."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from collections import Counter

from closure import (
    ionogram,
    trace_codes,
    trace_field,
    trace_io,
    trace_panel,
    trace_sign,
    trace_web,
)
from closure import (
    trace_forecast as tf,
)

from . import arctic, data, trace_study

GRID = tuple(range(2_000_000, 16_000_001, 25_000))


def levels(path):
    """Retain the measured signed Doppler codes for the calibration sensitivity test."""
    records = {}
    for _, rec in ET.iterparse(path, events=("end",)):
        if rec.tag != "SAORecord":
            continue
        header = rec.find(".//FrequencyStepping")
        step = header.find("LinearStepping")
        if (
            float(header.get("StartFrequency")) != 2
            or float(header.get("StopFrequency")) != 16
            or float(step.get("Step")) != 0.025
            or step.get("Units") != "MHz"
        ):
            raise ValueError("unexpected nominal grid")
        t = ionogram.timestamp(rec.get("StartTimeUTC"))
        traces = [
            tr
            for tr in rec.iter("Trace")
            if tr.get("Type") == "standard"
            and tr.get("Layer") == "F2"
            and tr.get("Polarization") == "O"
            and tr.get("Multiple", "1") == "1"
        ]
        word = {}
        if len(traces) == 1:
            tr = traces[0]
            v = {z.get("Name") or z.tag: z.text.split() for z in tr if z.text}
            for f, a, x in zip(v["FrequencyList"], v["Amplitude"], v["DopplerShift"], strict=True):
                if float(a) > 0 and float(x) not in (0, 99):
                    hz = round(1e6 * float(f))
                    number = round(float(x) / 1.5625)
                    if hz not in GRID or number * 1.5625 != float(x):
                        raise ValueError("unexpected sweep frequency or code")
                    word[hz] = number
        records[t] = word
        rec.clear()
    return tf.grid(records, trace_study.DAY, trace_study.DAYS)


def _row(word):
    fault = trace_panel.faults(word)
    selected = trace_panel.shortest(word)
    if not selected:
        raise ValueError("missing sweep proof")
    chosen = {k: word[k] for k in selected}
    d = trace_sign.verify_selection(word, chosen)["direction"]
    if d != fault["direction"] or not trace_panel.supported(chosen):
        raise ValueError("insufficient disclosure")
    for family in ("flip_hz", "drop_hz"):
        change = set(fault[family])
        damaged = {
            f: -x if f in change else x
            for f, x in word.items()
            if family == "flip_hz" or f not in change
        }
        if (tf.estimate(damaged) or {}).get("direction", 0) == d:
            raise ValueError("fault witness does not break decision")
    return {
        "shortest": len(chosen),
        "ordered": trace_panel.stop_at(word),
        "loss": len(fault["drop_hz"]),
        "lost_gate": len(fault["lose_support_hz"]),
        "mixed": fault["minimum_mixed"],
        **trace_web.groups(word),
    }


def site(name, offline):
    polar = name == arctic.TARGET
    if polar:
        arctic.check_public(True)
        paths = arctic.inputs.acquire(offline=offline)
        source = trace_io.Snapshot("sao4", tuple((x.name, x.read_bytes()) for x in paths))
        start, days = arctic.DAY, arctic.DAYS
        codes = None
    else:
        trace_study.check_public(True)
        path = trace_study.acquire(name, offline)
        source = trace_io.snapshot(path)
        start, days = trace_study.DAY, trace_study.DAYS
        codes = levels(path)
    plan = trace_field.issue(source)
    words = tf.grid(source.read("signs")[1], start, days)
    score = tf.score_local(plan["decisions"], source.read("ranges")[1], start, days)
    if name != trace_study.PILOT:
        reg = arctic if polar else trace_study
        if (
            plan["decisions"] != json.loads(reg.SECOND.read_bytes())["decisions"]
            or score != json.loads(reg.OUTCOME.read_bytes())["local"]
        ):
            raise ValueError("changes in automatic schedule or field replay")
    else:
        if {k: v for k, v in score.items() if k != "rows"} != json.loads(
            trace_study.PLAN.read_bytes()
        )["pilot_local"]:
            raise ValueError("pilot drift")
    result = []
    totals = Counter()
    unknown = Counter()
    for r in score["rows"]:
        j = r["slot"]
        if j % 96 == 95:
            continue
        word = words.get(j, (None, {}))[1]
        d = (r["sign"] or {}).get("direction", 0)
        row = {"slot": j}
        if codes is not None:
            raw = codes.get(j, (None, {}))[1]
            if {f: trace_sign.sign(v) for f, v in raw.items()} != word:
                raise ValueError("wrong codes")
            how = trace_panel.discover(GRID, word.get)
            if how["direction"] != d:
                raise ValueError("discovery disagrees")
            unknown.update(
                {
                    "places": len(GRID),
                    "queried": how["reads"],
                    "signs": how["signs"],
                    "scheduled": 1,
                }
            )
            row.update(queries=how["reads"], queried_signs=how["signs"])
        if d:
            row.update(_row(word))
        if r["paired"]:
            hit = d == r["truth"]
            totals.update(
                {
                    "n": 1,
                    "hits": int(hit),
                    "available": len(word),
                    "fixed": r["sign"]["keep"],
                    "shortest": row["shortest"],
                    "longer": int(row["shortest"] > r["sign"]["keep"]),
                    "ordered": row["ordered"],
                    "flip1": int(r["sign"]["changes"] == 1),
                    "loss1": int(row["loss"] == 1),
                    "safe1": int(row["mixed"] >= 2),
                    "safe1_hits": int(row["mixed"] >= 2 and hit),
                    "safe5": int(row["mixed"] > 5),
                }
            )
            if codes is not None:
                c = trace_codes.compare(raw)
                if c["signed"] != d:
                    raise ValueError("code sign disagreement")
                row.update(numeric=c["numeric"], invariant=c["fixed"])
                if c["fixed"] is None:
                    row.update(alternative_codes=c)
                # A single, strictly increasing mapping on both XML archives.
                alt = {f: trace_sign.sign(x) * (1 + 30 * (abs(x) - 1)) for f, x in raw.items()}
                alt_sign = trace_codes.compare(alt)["numeric"]
                totals.update(
                    {
                        "nominal": len(GRID),
                        "queried": how["reads"],
                        "queried_signs": how["signs"],
                        "numeric_hits": int(c["numeric"] == r["truth"]),
                        "numeric_disagree": int(c["numeric"] != d),
                        "two_central_codes": int(all(abs(v) == 1 for v in raw.values())),
                        "common_recode_hits": int(alt_sign == r["truth"]),
                        "fixed_sign": int(c["fixed"] == d),
                        "fixed_hits": int(c["fixed"] == d and hit),
                    }
                )
        result.append(row)
    return {
        "field_digest": trace_field.digest(trace_field.canonical(plan)),
        "totals": dict(totals),
        "nominal_schedule": dict(unknown),
        "rows": result,
    }


def study(*, offline=True):
    return {
        "schema": "closure-sweep-study/1",
        "sites": {
            s: site(s, offline) for s in (trace_study.HELD, trace_study.PILOT, arctic.TARGET)
        },
    }


if __name__ == "__main__":
    data.write(data.EVIDENCE / "trace-panels.json", study())
