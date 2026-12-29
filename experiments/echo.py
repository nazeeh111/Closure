"""Two public commitments before scoring the HamSCI eclipse echoes.

Use 'check' to replay the released study. The other three commands describe
the ordering at first issue. They deliberately preserve every earlier file.
"""

from __future__ import annotations

import argparse
import json
import math
from statistics import fmean

from . import echo_files as files
from . import echo_models as models
from . import echo_observe as observe
from . import echo_score as scoring
from .data import EVIDENCE, ROOT, canonical, digest, write

TRAIN = EVIDENCE / "echo-training.json"
FORECAST = EVIDENCE / "echo-forecast.json"
PREFIX = EVIDENCE / "echo-prefix.json"
LABELS = EVIDENCE / "echo-labels.json"
AUSTIN = EVIDENCE / "echo-austin.json"
SCORES = EVIDENCE / "echo-scores.json"
METHODS = (
    "experiments/ECHO.md",
    "docs/echo-method.md",
    "experiments/echo.json",
    "experiments/data.py",
    "experiments/echo.py",
    "experiments/echo_files.py",
    "experiments/echo_models.py",
    "experiments/echo_observe.py",
    "experiments/echo_score.py",
    "src/closure/geometry.py",
    "src/closure/echoes.py",
    "src/closure/sweeps.py",
    "src/closure/sounder.py",
)


def record(training):
    calibration = [v["shape"] for v in training["prefix"].values() if "shape" in v]
    return {
        "schema": "closure-echo-forecast/1",
        "methods": {k: digest(ROOT / k) for k in METHODS},
        "development_sha256": digest(TRAIN),
        "development": files.SOURCE,
        "date": "2024-04-08",
        "status": "retrospective, known event and published channel study",
        "predictions": {
            "early": "74 or more paired and half in every group, pooled MAE at most 90% of the group oracle and a strict win in two or more groups",
            "spatial": "two_minus_one has strictly smallest MAE against both rivals, direct copy and static geometry on each remote path",
            "other_band": "lower MAE than static geometry at AB5YO on 60 m",
            "austin": "two_minus_one MAE at most 40 km and strictly below static and both rivals",
            "shape": "AB5YO 60 m within 0.12 of source centre in median distance and at least 0.05 closer than each other radio",
            "shape_reference": [
                round(fmean(column), 9) for column in zip(*calibration, strict=True)
            ],
            "coupling": "aligned average above 0.25 and 0.20 above the mismatched average for each group",
        },
        "forecast": models.forecasts(training),
    }


def commit(path, doc):
    write(path, doc)
    sha = digest(path)
    receipt = path.with_suffix(".sha256")
    line = f"{sha}  evidence/{path.name}\n"
    if receipt.is_file():
        if receipt.read_text() != line:
            raise ValueError("receipt changed")
    else:
        with receipt.open("x") as f:
            f.write(line)
    return sha


def check_receipt(path, sha):
    if not sha or not path.is_file() or digest(path) != sha:
        raise ValueError("wrong receipt before loading held observations")
    if path.with_suffix(".sha256").read_text() != f"{sha}  evidence/{path.name}\n":
        raise ValueError("receipt does not identify the commitment")


def verify(sha):
    check_receipt(FORECAST, sha)
    actual = json.loads(FORECAST.read_bytes())
    if actual != record(json.loads(TRAIN.read_bytes())):
        raise ValueError("source predictions, input manifest or methods changed")
    return actual


def verify_prefix(sha, second):
    verify(sha)
    check_receipt(PREFIX, second)
    issued = json.loads(PREFIX.read_bytes())
    if (
        issued["schema"] != "closure-echo-prefix/1"
        or issued["forecast_sha256"] != sha
        or set(issued["records"]) != set(files.RESERVED)
    ):
        raise ValueError("inconsistent prefix commitment")
    catalog = files.catalog()
    for role, group in issued["records"].items():
        if set(group) != set(catalog[role]):
            raise ValueError("incomplete issued series")
    return issued["records"]


def issue():
    files.absent([*files.RESERVED, "ionosonde"])
    if any(p.exists() for p in (PREFIX, LABELS, AUSTIN, SCORES)):
        raise ValueError("cannot issue after early measurements")
    files.prepare(["reference", files.SOURCE], offline=True)
    case = observe.training()
    if canonical(case).encode() != TRAIN.read_bytes():
        raise ValueError("development record does not reproduce")
    files.absent([*files.RESERVED, "ionosonde"])
    return commit(FORECAST, record(case))


def early(sha, offline=False, gh=False):
    verify(sha)
    files.absent(["ionosonde"])
    if any(p.exists() for p in (LABELS, AUSTIN, SCORES)):
        raise ValueError("outcomes already extracted")
    files.prepare(["reference", *files.RESERVED], offline=offline, gh=gh)
    result = observe.first(files.RESERVED)
    return commit(
        PREFIX, {"schema": "closure-echo-prefix/1", "forecast_sha256": sha, "records": result}
    )


def score(sha, second, offline=False, gh=False, *, replaying=False):
    prefix = verify_prefix(sha, second)
    train = json.loads(TRAIN.read_bytes())
    doc = json.loads(FORECAST.read_bytes())
    files.prepare(["reference", *files.RESERVED], offline=True)
    measured = observe.labels(files.RESERVED, prefix, replaying=replaying)
    files.prepare(["ionosonde"], offline=offline, gh=gh)
    heights = scoring.soundings(files.file(files.AUSTIN, "ionosonde"))
    report = scoring.report(train, doc["forecast"], prefix, measured, heights)
    if math.dist(report["shape"]["calibration"], doc["predictions"]["shape_reference"]) > 1e-8:
        raise ValueError("signature calibration changed")
    report.update(forecast_sha256=sha, prefix_sha256=second)
    for path, document in [(LABELS, measured), (AUSTIN, heights), (SCORES, report)]:
        if replaying:
            check_archive(path, document)
        else:
            write(path, document)
    return report


def check_archive(path, document):
    from .reproduce import compare

    compare(json.loads(path.read_bytes()), json.loads(canonical(document)), path.stem)
    print("PASS", path.stem, flush=True)


def check(offline=False, gh=False):
    sha, second = (p.with_suffix(".sha256").read_text().split()[0] for p in (FORECAST, PREFIX))
    verify_prefix(sha, second)
    files.prepare(["reference", files.SOURCE], offline=offline, gh=gh)
    check_archive(TRAIN, observe.training())
    files.prepare(files.RESERVED, offline=offline, gh=gh)
    return score(sha, second, offline=offline, gh=gh, replaying=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("issue", "early", "score", "check"))
    p.add_argument("--forecast-sha")
    p.add_argument("--prefix-sha")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--offline", action="store_true")
    g.add_argument("--gh", action="store_true")
    args = p.parse_args()
    if args.action == "issue":
        issue()
    elif args.action == "early":
        early(args.forecast_sha, args.offline, args.gh)
    elif args.action == "score":
        score(args.forecast_sha, args.prefix_sha, args.offline, args.gh)
    else:
        check(args.offline, args.gh)
