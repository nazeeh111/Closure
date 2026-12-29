"""Recount exclusions and selection from CSV without the raw solver or external packages."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "evidence"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify():
    def load(name):
        return json.loads((ROOT / (name + ".json")).read_bytes())

    with (ROOT / "echo-lines.csv").open(newline="") as f:
        table = list(csv.DictReader(f))
    strong = set()
    four = set()
    for r in table:
        key = (r["receiver_band"], r["utc"][11:16].replace(":", "") + "/" + r["slot"])
        if r["eligible"] == "1":
            require(key not in strong, "duplicate eligible sweep")
            strong.add(key)
            if r["left_phase_score"] and r["right_phase_score"]:
                four.add(key)
    counts = Counter((group, slot.split("/")[0]) for group, slot in four)
    selected = {(g, s) for g, s in four if counts[g, s.split("/")[0]] >= 4}
    gain = load("gain")["series"]
    require(
        selected == {(g, s) for g, d in gain.items() for s in d["cases"]}, "gain sample selection"
    )
    doc = load("voltage")
    require(doc["percent"] == 10, "wrong relative allowance")
    decisions = {(g, s): r for g, d in doc["series"].items() for s, r in d["rows"].items()}
    require(decisions.keys() == strong, "raw selection")
    excluded = set()
    for k, v in decisions.items():
        low = v["minimum_wrong_energy"]
        energy = v["energy"]
        high = v["witness_error_energy"]
        require(
            type(energy) is int and energy > 0 and type(high) is int and 0 <= high <= energy,
            "energy",
        )
        require(v["feasible"] == (100 * high <= energy), "witness budget")
        if v["excluded"]:
            require(type(low) is int and low <= high and 100 * low > energy, "forced energy")
            require(8 * v["leaves"] == 7 * v["nodes"] + 8 and v["leaves"] >= 8, "incomplete cover")
            excluded.add(k)
        else:
            require(low is None, "unclosed box reported a lower limit")
    paired = load("pcm-pair")["cases"]
    require(len(paired) == 40, "control count")
    same = 0
    for a in paired.values():
        require(a["input"]["witness"] * 100 <= a["input"]["energy"], "baseline witness")
        for k in ("0.54", "0.8"):
            trial = a[k]
            require(100 * trial["before"]["wrong"] > trial["before"]["energy"], "filtered pair")
            require(100 * trial["after"]["witness"] <= trial["after"]["energy"], "inverse witness")
            require(trial["max_difference_counts"] <= 1, "inverse mismatch")
            same += 1
    return {
        "strong": len(strong),
        "both_scores": len(four),
        "four_per_file": len(selected),
        "strong_excluded": len(excluded),
        "four_excluded": len(excluded & selected),
        "excluded_files": len({(g, s.split("/")[0]) for g, s in excluded}),
        "controlled_transitions": same,
        "scope": "Coverage and arithmetic on released tables. Voltage inequalities over samples require WAV replay.",
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
