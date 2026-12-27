"""Create two synthetic packet batches for practicing a withheld-site forecast."""

from __future__ import annotations

import argparse
from pathlib import Path

from closure.cli import dump, save
from closure.demo import simulate
from closure.inputs import utc
from closure.network import Plan, encode

START = "2027-02-13T17:00:00Z"
TARGET = "quarry"
TEMPLATE = Path(__file__).resolve().parents[1] / "examples/field.json"


def create(folder):
    plan = Plan(dict(Plan.load(TEMPLATE).obj, id="simulated-practice"))
    cutoff = utc(START)
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / "plan.json", dump(plan.obj))
    with (folder / "prefix.ndjson").open("x") as early, (folder / "held.ndjson").open("x") as later:
        for row in simulate(plan, drop=0.02, split=0.01, random_walk=2):
            target = plan.paths[row["path"]]["station"] == TARGET
            held = target or utc(row["utc"]) >= cutoff
            print(encode(row), file=later if held else early)
    print("Synthetic packets. Keep held.ndjson away from the issuer.")
    print(f"Collect {folder / 'prefix.ndjson'} first. Issue at {START} with {TARGET} withheld.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_directory", type=Path)
    create(p.parse_args().new_directory)
