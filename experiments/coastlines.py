"""Transform four pinned Natural Earth layers into the lab's local map."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REPO = "nvkelso/natural-earth-vector"
REV = "ca96624a56bd078437bca8184e78163e5039ad19"
PARTS = {
    "land": (
        "land",
        "c412c52b5286ba727dcb7047ecd6080bcbeb8298",
        "e874b27a51d146452be360cafb3cc50c86001074a67d534113e6534682f9826b",
    ),
    "lake": (
        "lakes",
        "5ddced58279ea13ae5023929f135bb7ecfd12d95",
        "d350b75978b26fe839b797c2c529b2fb8f47fb3983c03f4964e36d5df9378a52",
    ),
    "border": (
        "admin_0_boundary_lines_land",
        "f2da10de881015c7182951b59a75b1e4e27356c6",
        "2faac4f6b34386f3d21b6e018cf151f241f00e5c936d44dd17d7d9bfb147fa48",
    ),
    "state": (
        "admin_1_states_provinces_lines",
        "41da0731acea59ed0ffc499e517e185a0d033a14",
        "72cca93c850d412628a5da4bc5ebfe21ba4d376eb34611bde6b623ee73f0fdcf",
    ),
}


def read(cache, part, gh=False):
    key, blob, checksum = part
    filename = f"ne_50m_{key}.geojson"
    path = cache / filename
    if path.exists():
        b = path.read_bytes()
    elif gh:
        raw = subprocess.check_output(["gh", "api", f"repos/{REPO}/git/blobs/{blob}"])
        b = base64.b64decode(json.loads(raw)["content"])
    else:
        with urlopen(
            f"https://raw.githubusercontent.com/{REPO}/{REV}/geojson/{filename}", timeout=120
        ) as f:
            b = f.read(5000000)
    if hashlib.sha256(b).hexdigest() != checksum:
        raise ValueError("different Natural Earth data")
    if not path.exists():
        with path.open("xb") as f:
            f.write(b)
    return json.loads(b)["features"]


def simplify(path, limit):
    """Approximate lines on a lat/lon grid to at most the chosen angular tolerance."""
    stack = [(0, len(path) - 1)]
    keep = {0, len(path) - 1}
    while stack:
        i, j = stack.pop()
        x, y = path[i]
        dx, dy = path[j][0] - x, path[j][1] - y
        l = dx * dx + dy * dy
        far = limit**2
        which = None
        for k in range(i + 1, j):
            px, py = path[k][0] - x, path[k][1] - y
            f = max(0, min(1, (px * dx + py * dy) / l)) if l else 0
            error = (px - f * dx) ** 2 + (py - f * dy) ** 2
            if error > far:
                far, which = error, k
        if which is not None:
            stack.extend([(i, which), (which, j)])
            keep.add(which)
    return [round(v * 100) for i in sorted(keep) for v in path[i][:2]]


def compact(features, kind):
    groups = []
    for obj in features:
        g = obj["geometry"]
        typ = g["type"]
        segments = g["coordinates"]
        if typ.startswith("Multi"):
            typ = typ[5:]
        else:
            segments = [segments]
        for collection in segments:
            rings = collection if typ == "Polygon" else [collection]
            xs, ys = zip(*[a[:2] for a in rings[0]], strict=True)
            if max(ys) < -45 or max(xs) < -174 or min(xs) > 88:
                continue
            if kind == "state" and (
                max(xs) < -130 or min(xs) > -60 or min(ys) > 60 or max(ys) < 20
            ):
                continue
            if max(max(xs) - min(xs), max(ys) - min(ys)) < 0.18:
                continue
            group = []
            for ring in rings:
                line = simplify(ring, 0.046)
                if len(line) >= (8 if typ == "Polygon" else 4):
                    group.append(line)
            if group:
                groups.append(group)
    return groups


def build(cache, gh=False):
    cache.mkdir(exist_ok=True, parents=True)
    layers = {name: compact(read(cache, part, gh), name) for name, part in PARTS.items()}
    return {
        "credit": "Made with Natural Earth · 1:50m · simplified",
        "revision": REV,
        "scale": 100,
        **layers,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "work/map")
    parser.add_argument("--gh", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "experiments/coastlines.json")
    a = parser.parse_args()
    data = build(a.cache, a.gh)
    raw = json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"
    if a.out.exists() and a.out.read_text() != raw:
        raise ValueError("map differs from existing file")
    if not a.out.exists():
        with a.out.open("x") as f:
            f.write(raw)
    print({k: len(v) for k, v in data.items() if k in PARTS}, len(raw))
