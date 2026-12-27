"""Pinned public inputs. Separate download commands for stations reserved for scoring."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CAT = json.loads((HERE / "sources.json").read_text())
RAW = ROOT / "work/data"
EVIDENCE = ROOT / "evidence"


def check(path, spec):
    if path.stat().st_size != spec["bytes"]:
        raise ValueError(f"wrong size for {path.name}")
    # Git object IDs are upstream file identifiers. The receipt uses SHA-256.
    sha = hashlib.sha1(b"blob %d\0" % spec["bytes"])
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            sha.update(chunk)
    if sha.hexdigest() != spec["blob"]:
        raise ValueError(f"source changed: {path.name}")


def source(prefix, *, allowed):
    keys = [k for k in CAT if k.startswith(prefix)]
    if len(keys) != 1:
        raise ValueError(f"need one source for {prefix}")
    key = keys[0]
    spec = CAT[key]
    if spec["phase"] not in allowed:
        raise ValueError(f"source outside permitted phase: {key}")
    path = RAW / key
    check(path, spec)
    return path


def download(phase, github=False):
    RAW.mkdir(exist_ok=True, parents=True)
    for name, spec in CAT.items():
        if spec["phase"] != phase:
            continue
        path = RAW / name
        if path.name != name or not spec["repo"].count("/") == 1:
            raise ValueError("invalid manifest")
        if not path.exists():
            part = path.with_suffix(path.suffix + f".{os.getpid()}.part")
            try:
                with part.open("xb") as f:
                    if github:
                        subprocess.run(
                            [
                                "gh",
                                "api",
                                "-H",
                                "Accept: application/vnd.github.raw+json",
                                f"repos/{spec['repo']}/git/blobs/{spec['blob']}",
                            ],
                            stdout=f,
                            check=True,
                        )
                    else:
                        url = f"https://raw.githubusercontent.com/{spec['repo']}/{spec['ref']}/{quote(spec['path'])}"
                        with urlopen(url, timeout=180) as res:
                            for chunk in iter(lambda: res.read(1 << 20), b""):
                                f.write(chunk)
                                if f.tell() > spec["bytes"]:
                                    raise ValueError("oversized source")
                check(part, spec)
                os.link(part, path)
            finally:
                part.unlink(missing_ok=True)
        check(path, spec)
        print("verified", path.name, flush=True)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def canonical(obj):
    return json.dumps(obj, indent=2, allow_nan=False, sort_keys=True) + "\n"


def write(path, obj):
    """Exclusive outputs. A rerun verifies an earlier result without replacing it."""
    path.parent.mkdir(exist_ok=True, parents=True)
    body = canonical(obj)
    if path.exists():
        if path.read_text() != body:
            raise ValueError(f"{path} already exists with different results")
    else:
        with path.open("x") as f:
            f.write(body)
    print(path.name, digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=sorted({d["phase"] for d in CAT.values()}))
    parser.add_argument("--gh", action="store_true", help="use GitHub CLI instead of raw HTTP")
    args = parser.parse_args()
    download(args.phase, args.gh)
