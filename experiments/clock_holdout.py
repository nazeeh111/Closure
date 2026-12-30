"""Register 013. Predict recording UTC before scoring file or timing metadata.

No filenames or timestamp channels enter the clock reader. Published source
identifiers, receipt checks and the original scoring code live in this file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from closure import audio_code, broadcast

from . import data

MANIFEST = data.HERE / "clock-holdout.json"
CAT = json.loads(MANIFEST.read_bytes())
INPUTS = (
    "experiments/CLOCK.md",
    "experiments/clock-holdout.json",
    "experiments/clock_holdout.py",
    "src/closure/audio_code.py",
    "src/closure/broadcast.py",
    "src/closure/timecode.py",
)
METHOD = data.EVIDENCE / "clock-method.json"
ISSUE = data.EVIDENCE / "clock-issue.json"
TARGET = data.EVIDENCE / "clock-names.json"
RESULT = data.EVIDENCE / "clock-scores.json"
SITES = ("iq-a", "iq-b", "tone-a", "tone-b", "tone-c")
BLIND = (*SITES, "unlabeled")
PILOT = "iq-open"


def path(key):
    return data.RAW / f"code-{key}.wav"


def readback(stage):
    return data.EVIDENCE / f"clock-{stage}-readback.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ensure_public(stage):
    """Check local commitments against the receipt for the public tag."""
    reference = METHOD if stage == "method" else ISSUE
    note = readback(stage)
    if not note.exists():
        raise ValueError(f"missing GitHub readback for {stage}")
    r = json.loads(note.read_bytes())
    tag = "methods-013" if stage == "method" else "predictions-013"
    required = [METHOD]
    if stage == "issue":
        required += [readback("method"), ISSUE]
    expected = {str(p.relative_to(data.ROOT)): data.digest(p) for p in required}
    if (
        r["tag"] != tag
        or r["fetched_sha256"] != expected
        or r["absent_from_tag"]
        != (
            ["clock-names.json", "clock-scores.json"]
            + (["clock-issue.json"] if stage == "method" else [])
        )
        or r["input_count"] != len(INPUTS)
        or not re.fullmatch("[a-f0-9]{40}", r["commit"])
    ):
        raise ValueError("unexpected public readback")
    return data.digest(reference)


def acquire(key, *, offline):
    spec = CAT[key]
    f = path(key)
    if not f.exists() and not offline:
        f.parent.mkdir(parents=True, exist_ok=True)
        # The blob API addresses sample bytes by ID. Do not resolve the path.
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", spec["repo"]) or not re.fullmatch(
            "[a-f0-9]{40}", spec["blob"]
        ):
            raise ValueError("unexpected archive reference")
        raw = subprocess.check_output(
            [
                "gh",
                "api",
                "-H",
                "Accept: application/vnd.github.raw+json",
                f"repos/{spec['repo']}/git/blobs/{spec['blob']}",
            ]
        )
        if (
            len(raw) != spec["bytes"]
            or hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != spec["blob"]
        ):
            raise ValueError("upstream recording mismatch")
        with f.open("xb") as out:
            out.write(raw)
    data.check(f, spec)
    return f


def read_audio(key, *, offline):
    f = acquire(key, offline=offline)
    raw = f.read_bytes()
    record = {"sha256": sha(raw)}
    try:
        x, fs, layout = audio_code.unpack(raw, iq=CAT[key]["mode"] == "iq", prefix=True)
    except ValueError as exc:
        return {**record, "status": "unsupported", "reason": str(exc)}
    q = broadcast.inspect(x, fs)
    record.update(layout=layout, status=q["status"], phase_ms=q["phase_ms"], frames=q["frames"])
    c = q["calendar"]
    if not c:
        return record
    record["calendar"] = c
    # Derive candidate first-sample times. A candidate is a point estimate
    # conditional on the frame index and the declared nominal sample rate.
    begin = q["frames"][0]["start_ms"]
    record["starts"] = [
        (datetime.fromisoformat(t) - timedelta(milliseconds=begin))
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
        for t in c["labels"]
    ]
    return record


def method(*, offline):
    if set(CAT) != {PILOT, *BLIND} or any("path" in CAT[k] for k in BLIND):
        raise ValueError("unexpected clock manifest")
    return {
        "schema": "closure-clock-method/1",
        "files": {p: data.digest(data.ROOT / p) for p in INPUTS},
        "development": read_audio(PILOT, offline=offline),
        "tested": list(SITES),
        "negative_or_unlabeled": "unlabeled",
    }


def issue(*, offline):
    expected = ensure_public("method")
    if data.canonical(method(offline=offline)) != METHOD.read_text():
        raise ValueError("the published method or pilot has changed")
    return {
        "schema": "closure-clock-issue/1",
        "method_sha256": expected,
        "scope": "UTC inferred from samples. Start names and timestamp payloads excluded. Public archive with analyst-held metadata, no third-party custody.",
        "predictions": {key: read_audio(key, offline=offline) for key in BLIND},
    }


def reference_time(k, name):
    s = Path(name).name
    if k == "unlabeled":
        return None
    if k in ("tone-b", "tone-c"):
        m = re.search(r"gqrx_(\d{8}_\d{6})_", s)
        if m:
            return datetime.strptime(m[1], "%Y%m%d_%H%M%S").replace(tzinfo=UTC)
    else:
        m = re.search(r"(\d{4}-\d{2}-\d{2}T\d{2}[ _]\d{2}[ _]\d{2})Z", s)
        if m:
            return datetime.fromisoformat(m[1].replace(" ", ":").replace("_", ":")).replace(
                tzinfo=UTC
            )
    raise ValueError("unexpected recording date convention")


def check_names(names):
    if set(names) != set(BLIND):
        raise ValueError("reference key mismatch")
    for k, name in names.items():
        if sha(name.encode()) != CAT[k]["name_sha256"]:
            raise ValueError("path differs from the archived commitment")


def score(issued, names):
    check_names(names)
    rows = {}
    hits = unique = supported = covered = 0
    for k in SITES:
        timestamp = reference_time(k, names[k])
        q = issued["predictions"][k]
        starts = q.get("starts", [])
        errors = [
            round((datetime.fromisoformat(s) - timestamp).total_seconds() * 1000) for s in starts
        ]
        point = q["status"] == "unique"
        ok = any(abs(x) <= 2000 for x in errors)
        hits += point and ok
        unique += point
        supported += q["status"] in ("unique", "ambiguous")
        covered += ok
        rows[k] = {
            "name_utc": timestamp.isoformat().replace("+00:00", "Z"),
            "status": q["status"],
            "candidates": q.get("calendar", {}).get("count"),
            "signed_error_ms": errors[0] if point else None,
            "nearest_abs_ms": min(map(abs, errors), default=None),
            "any_listed_match": ok,
            "primary_hit": point and ok,
        }
    return {
        "schema": "closure-clock-scores/1",
        "issue_sha256": data.digest(ISSUE),
        "names_sha256": data.digest(TARGET),
        "records": rows,
        "scheduled": len(SITES),
        "supported": supported,
        "unique": unique,
        "listed_matches": covered,
        "hits": hits,
        "passes": hits >= 3 and hits == unique,
        "unscored": issued["predictions"]["unlabeled"]["status"],
    }


def replay(offline):
    ensure_public("issue")
    issued = issue(offline=offline)
    if data.canonical(issued) != ISSUE.read_text():
        raise ValueError("clock predictions changed")
    return score(issued, json.loads(TARGET.read_bytes()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["method", "predict", "score"])
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    if args.action == "method":
        if any(path(k).exists() for k in BLIND) or any(p.exists() for p in (ISSUE, TARGET, RESULT)):
            raise ValueError("use replay after acquisition")
        data.write(METHOD, method(offline=args.offline))
    elif args.action == "predict":
        if TARGET.exists() or RESULT.exists():
            raise ValueError("use replay after opening reference names")
        data.write(ISSUE, issue(offline=args.offline))
    else:
        data.write(RESULT, replay(args.offline))
