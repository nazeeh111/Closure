"""Compute the early measurement and the distinct sweep labels in separate passes."""

from __future__ import annotations

from closure import echoes, sounder, sweeps

from . import echo_files as files
from .data import EVIDENCE, canonical, write


def numeric(x):
    if isinstance(x, dict):
        return {k: numeric(v) for k, v in x.items()}
    if isinstance(x, list):
        return [numeric(v) for v in x]
    if isinstance(x, float):
        return round(x, 9)
    return x


def template():
    return echoes.reference(files.file(files.TX_REF, "reference"))


def bench():
    spec, _ = template()
    # The same reference at both inputs should never identify a second path.
    quiet = echoes.diagnose(spec, spec)
    wave = sounder.resample(*sounder.audio(files.file(files.SWEEP, "reference")))
    stamps, scores = sweeps.peaks(wave)
    if len(stamps) != 1 or quiet["status"] != "no_contrast":
        raise ValueError("reference self-check failed")
    return {
        "self_test": numeric(quiet),
        "pilot_template_peak_sample": stamps[0],
        "pilot_template_match": round(float(scores[0]), 8),
    }


def first(roles):
    ref = template()
    assignments = files.catalog()
    records = {}
    for role in roles:
        group = {}
        for k, name in assignments[role].items():
            path = files.file(name, role)
            item = echoes.predict(path, ref)
            # The catalog verifies file identity. No sweep measurement occurs here.
            group[k] = numeric(item)
        records[role] = group
        print("Prefix", role, len(group), flush=True)
    return records


def preflight(roles, records, *, replaying=False):
    """Finish the complete check before reading any waveform for sweep labels."""
    assignments = files.catalog()
    if (
        set(records) != set(roles)
        or not roles
        or any(set(records[r]) != set(assignments[r]) for r in roles)
    ):
        raise ValueError("wrong prefix coverage")
    if any(role in files.RESERVED for role in roles):
        actual = first(roles)
        if replaying:
            from .reproduce import compare

            compare(records, actual, "echo-prefix")
        elif canonical(records) != canonical(actual):
            raise ValueError("issued predictions do not reproduce from the waveforms")
    for role in roles:
        for k, name in assignments[role].items():
            path = files.file(name, role)
            prefix = records[role][k]["prefix"]
            if abs(prefix["issue_s"] - prefix["read_frames"] / prefix["rate_hz"]) > 1e-8:
                raise ValueError("invalid sample count")
            sounder.verify_prefix(
                path, {**prefix, "issue_s": prefix["read_frames"] / prefix["rate_hz"]}
            )
    print("PASS echo-prefix", flush=True)


def labels(roles, records, *, replaying=False):
    preflight(roles, records, replaying=replaying)
    assignments = files.catalog()
    results = {}
    for role in roles:
        group = {}
        for k, name in assignments[role].items():
            group[k] = numeric(sweeps.measure(files.file(name, role)))
        results[role] = group
        print("Sweeps", role, len(group), flush=True)
    return results


def training():
    roles = [files.SOURCE]
    reference = bench()
    predictions = first(roles)
    measurements = labels(roles, predictions)
    return {
        "reference": reference,
        "prefix": predictions[files.SOURCE],
        "labels": measurements[files.SOURCE],
    }


if __name__ == "__main__":
    files.prepare(["reference", files.SOURCE], offline=True)
    write(EVIDENCE / "echo-training.json", training())
