"""Verify the Tromsø public repository against the registered file manifest."""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path

from . import data

MANIFEST = json.loads((data.HERE / "arctic.json").read_bytes())
NAMES = MANIFEST["files"]
REPO = "pi-tgo/digisonde24h"
REV = "a718663dd91a3eacfa011ce0a5ca206160e16354"


def paths():
    if MANIFEST["repo"] != REPO or MANIFEST["ref"] != REV or len(NAMES) != 476:
        raise ValueError("unexpected source list")
    for name in NAMES:
        if not re.fullmatch(r"TR169_202009[5-9]\d{6}\.SAO", name):
            raise ValueError("unexpected station or date")
    return [data.RAW / name for name in sorted(NAMES)]


def _checked(body, spec):
    if (
        len(body) != spec["bytes"]
        or hashlib.sha1(b"blob %d\0" % len(body) + body).hexdigest() != spec["blob"]
    ):
        raise ValueError("wrong sounding contents")
    return body


def _read_bundle(raw, expected):
    """Check the entire first response before creating any data files."""
    if not 0 < len(raw) < 16 * 1024**2:
        raise ValueError("unexpected size of SAO archive")
    found = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for item in z.infolist():
            components = item.filename.split("/")
            if len(components) != 3 or components[1] != "data" or components[2] not in expected:
                continue
            key = components[2]
            if key in found or item.file_size != expected[key]["bytes"]:
                raise ValueError("duplicate or wrong length SAO file")
            found[key] = _checked(z.read(item), expected[key])
    if found.keys() != expected.keys():
        raise ValueError("missing SAO files")
    return found


def _download():
    return subprocess.check_output(["gh", "api", f"repos/{REPO}/zipball/{REV}"])


def acquire(*, offline):
    files = paths()
    missing = []
    for path in files:
        if path.exists():
            data.check(path, NAMES[path.name])
        else:
            missing.append(path)
    if missing:
        if offline:
            raise ValueError(f"need {len(missing)} Tromsø files, starting with {missing[0].name}")
        incoming = _read_bundle(_download(), NAMES)
        data.RAW.mkdir(parents=True, exist_ok=True)
        for path in missing:
            with path.open("xb") as f:
                f.write(incoming[path.name])
            data.check(path, NAMES[path.name])
    return files


def fingerprint(files: list[Path]):
    h = hashlib.sha256()
    for path in files:
        h.update((path.name + " " + data.digest(path) + "\n").encode("ascii"))
    return h.hexdigest()
