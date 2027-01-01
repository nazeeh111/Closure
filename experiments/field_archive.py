"""Verify public source files and separate published plans from later reveals."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

from . import data


def source(spec, offline):
    """Keep local data private. Check the upstream Git object before writing."""
    name = Path(spec["path"]).name
    if name in ("", ".", "..") or not re.fullmatch(r"[a-zA-Z0-9_.-]+", name):
        raise ValueError("invalid source name")
    path = data.RAW / name
    if not path.exists() and not offline:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", spec["repo"]) or not re.fullmatch(
            "[a-f0-9]{40}", spec["blob"]
        ):
            raise ValueError("invalid source identifier")
        raw = subprocess.check_output(
            [
                "gh",
                "api",
                "-H",
                "Accept: application/vnd.github.raw+json",
                f"repos/{spec['repo']}/git/blobs/{spec['blob']}",
            ]
        )
        oid = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
        if len(raw) != spec["bytes"] or oid != spec["blob"]:
            raise ValueError("unexpected archive contents")
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as h:
            h.write(raw)
    data.check(path, spec)
    return path


def inputs(names):
    return {name: data.digest(data.ROOT / name) for name in names}


def check(tag, receipt, files, absent, names):
    """Local consistency only. The git tag and commit are independently inspectable."""
    record = json.loads(receipt.read_bytes())
    if (
        json.loads(files[0].read_bytes())["inputs"] != inputs(names)
        or record["tag"] != tag
        or record["inputs"] != len(names)
        or record["files"] != {str(p.relative_to(data.ROOT)): data.digest(p) for p in files}
        or record["absent"] != [p.name for p in absent]
        or not all(
            re.fullmatch("[0-9a-f]{40}", record[k]) for k in ("tree", "commit", "tag_object")
        )
    ):
        raise ValueError("required public prediction or protocol changed")
