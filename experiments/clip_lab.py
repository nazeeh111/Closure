"""Encode relative four-second levels and the exact public buffer decisions for replay."""

from __future__ import annotations

import base64
import csv
import json
import math
import struct

import numpy as np

from . import tokyo
from .data import EVIDENCE, write
from .verify_tokyo import micro


def levels():
    db = np.concatenate([tokyo.load(day, "ampl", "level")[1][tokyo.SPAN] for day in tokyo.TEST])
    x = db.reshape(-1, 60)
    deficit = x.max(axis=1, keepdims=True) - x
    step = max(1, math.ceil(deficit.max() * 10 / 255)) / 10
    encoded = np.rint(deficit / step).astype(np.uint8)
    if not np.allclose(encoded * step, deficit, atol=step / 2 + 1e-8, rtol=0):
        raise ValueError("level encoding overflow")
    return {
        "step_db": step,
        "count": len(x),
        "description": "Tokyo trailing levels relative to each minute maximum, one byte per sample",
        "deficit": base64.b64encode(encoded.tobytes()).decode("ascii"),
    }


def package():
    d = json.loads((EVIDENCE / "tokyo-levels.json").read_bytes())
    with tokyo.PAYLOAD.open() as f, (EVIDENCE / "tokyo-labels.csv").open() as g:
        encoded = bytearray()
        for i, (a, b) in enumerate(zip(csv.DictReader(f), csv.DictReader(g), strict=True)):
            for r in (a, b):
                if (int(r["day"]), int(r["minute"])) != (3 + i // 1439, i % 1439):
                    raise ValueError("unexpected buffer key")
            scores = [micro(b[f"clip_{j}_hz"]) for j in range(5)]
            if scores.index(max(scores)) != int(b["winner"]):
                raise ValueError("winner disagrees with energies")
            encoded.extend(
                struct.pack(
                    "<dBB5I",
                    float(a["start_unix_s"]),
                    int(a["selected"]),
                    int(a["weak_mean"]),
                    *scores,
                )
            )
    if (
        len(encoded) != d["count"] * 30
        or len(base64.b64decode(d["deficit"])) != d["count"] * 60
        or d["count"] != 11512
    ):
        raise ValueError("incomplete clip record")
    return {**d, "records": base64.b64encode(encoded).decode("ascii")}


if __name__ == "__main__":
    write(EVIDENCE / "tokyo-levels.json", levels())
    print("level precision", package()["step_db"], "dB")
