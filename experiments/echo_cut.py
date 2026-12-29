"""Recreate each prediction from a WAV ending exactly at the stored sample boundary."""

from __future__ import annotations

import argparse
import json
import tempfile
import wave
from pathlib import Path

from closure import echoes, sounder

from . import echo_files as files
from .data import EVIDENCE, ROOT
from .echo_observe import numeric, template


def bounded_copy(source, record, output):
    n = record["read_frames"]
    with sounder.pcm(source) as f:
        if n > f.getnframes():
            raise ValueError("stored decision point past the end")
        data = f.readframes(n)
        with wave.open(str(output), "wb") as w:
            w.setnchannels(f.getnchannels())
            w.setsampwidth(f.getsampwidth())
            w.setframerate(f.getframerate())
            w.writeframes(data)
        return f.getnframes() - n


def recheck(group, issued, ref, work):
    from .reproduce import compare

    catalog = files.catalog()[group]
    if set(issued) != set(catalog):
        raise ValueError("incomplete early predictions")
    deleted = 0
    for k, name in catalog.items():
        rec = issued[k]
        src = files.file(name, group)
        with tempfile.NamedTemporaryFile(dir=work, suffix=".wav", delete=False) as f:
            path = Path(f.name)
        try:
            deleted += bounded_copy(src, rec["prefix"], path)
            result = numeric(echoes.predict(path, ref))
            compare(rec, result, name)
        finally:
            path.unlink(missing_ok=True)
    return {"decisions": len(issued), "removed_frames": deleted}


def verify(training_only):
    work = ROOT / "work"
    work.mkdir(exist_ok=True)
    ref = template()
    docs = {files.SOURCE: json.loads((EVIDENCE / "echo-training.json").read_bytes())["prefix"]}
    if not training_only:
        docs.update(json.loads((EVIDENCE / "echo-prefix.json").read_bytes())["records"])
    results = {}
    for role, group in docs.items():
        results[role] = recheck(role, group, ref, work)
        print("PASS", role, results[role], flush=True)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--development-only", action="store_true")
    verify(p.parse_args().development_only)
