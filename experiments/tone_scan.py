"""Reference-free I/Q search. Preserve automatically estimated starts separately."""

from __future__ import annotations

from closure import tone_reader

from . import clock_holdout as source
from . import data


def scan():
    records = {}
    for key in ("iq-b", "iq-open", "iq-a"):
        raw = source.acquire(key, offline=True).read_bytes()
        p = tone_reader.read(raw)
        records[key] = {
            "search": p["search"],
            "sample_rate": p["sample_rate"],
            "measurement": p.get("measurement"),
            "first_five": {
                n: [v["gain_early"], v["phase_early"]] for n, v in p.get("checks", {}).items()
            },
        }
    return {
        "schema": "closure-tone-scan/1",
        "scope": "exploratory search on previously measured recordings",
        "records": records,
    }


if __name__ == "__main__":
    s = scan()
    for k, r in s["records"].items():
        print(k, r["search"], r["first_five"])
    data.write(data.EVIDENCE / "tone-scan.json", s)
