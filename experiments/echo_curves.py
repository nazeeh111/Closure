"""Regenerate display samples directly from the eclipse WAVs. No waveform is embedded."""

from __future__ import annotations

import argparse
import base64
import json

import numpy as np

from closure import echoes, sounder, sweeps

from . import echo_files as files
from .data import EVIDENCE, write
from .echo_observe import template

PATH = EVIDENCE / "echo-curves.json"
BINS = np.arange(-240, 241)
DYNAMIC_RANGE = 60


def pack(scaled):
    y = np.asarray(scaled)
    if not np.isfinite(y).all() or np.min(y) < 0 or np.max(y) > 1 + 1e-10:
        raise ValueError("invalid display levels")
    return base64.b64encode(np.rint(255 * y).astype(np.uint8).tobytes()).decode("ascii")


def decibels(power):
    if np.max(power) <= 0:
        raise ValueError("no display spectrum")
    return pack(
        1
        + np.maximum(-DYNAMIC_RANGE, 10 * np.log10(np.maximum(power / np.max(power), 1e-10)))
        / DYNAMIC_RANGE
    )


def early(path, record, ref):
    head, x = sounder.prefix(path)
    if head["pcm_sha256"] != record["prefix"]["pcm_sha256"]:
        raise ValueError("recording prefix differs")
    if x is None:
        if record["status"] == "issued":
            raise ValueError("missing opening")
        return None
    rx = echoes.spectrum(x, head["tone_end_s"] + 0.538, head["tone_hz"] - sounder.PILOT_HZ)
    v = echoes.transfer(ref, rx)
    c, p, _, _ = echoes.centered(v[:5] * v[5:].conj(), 256)
    k = echoes.LAST
    traces = {
        "delay_us": abs(c[k:] - c[k::-1].conj()),
        "folded_us": np.sqrt(p[k:] + p[k::-1]),
        "autocorrelation_us": abs(
            np.fft.ifft(np.mean(abs(echoes.normalized(rx)) ** 2, axis=0), echoes.LAGS)
        )[: k + 1],
    }
    display = []
    for kind, y in traces.items():
        if record.get(kind) is not None and echoes.lag_max(y) != record[kind]:
            raise ValueError("lag peak changed")
        tail = y[echoes.FIRST :]
        display.append(pack(tail / tail.max()))
    # Mean power of two adjacent bins. Each row spans 640 FFT bins
    # from bin 90 through 729. Values are normalized across the ten rows.
    power = (abs(rx[:, 90:730]) ** 2).reshape(10, 320, 2).mean(axis=-1)
    return {"lags": display, "burst": decibels(power)}


def spectrum(frame, item):
    if frame.shape != sweeps.TIME.shape:
        raise ValueError("incomplete sweep display")
    v = abs(np.fft.fft(frame * sweeps.OSC * sweeps.WINDOW, 4 * sounder.RATE)[BINS])
    q = item["tones"]
    if q:
        for f in (q["first_hz"], q["second_hz"]):
            j = round(4 * f) - int(BINS[0])
            if not 1 <= j < len(v) - 1 or max(v[j - 1], v[j + 1]) > v[j] + 1e-10:
                raise ValueError("peak does not match the displayed spectrum")
    return decibels(v**2)


def series():
    train = json.loads((EVIDENCE / "echo-training.json").read_bytes())
    predicted = {
        files.SOURCE: train["prefix"],
        **json.loads((EVIDENCE / "echo-prefix.json").read_bytes())["records"],
    }
    labels = {
        files.SOURCE: train["labels"],
        **json.loads((EVIDENCE / "echo-labels.json").read_bytes()),
    }
    ref, _ = template()
    out = {}
    for group, records in files.catalog().items():
        measured = {}
        for stamp, name in records.items():
            path = files.file(name, group)
            pre = early(path, predicted[group][stamp], ref)
            rows = labels[group][stamp]["sweeps"]
            specs = {}
            if rows:
                x = sounder.resample(*sounder.audio(path))
                for item in rows:
                    j = round(item["start_s"] * sounder.RATE)
                    specs[str(item["slot"])] = spectrum(x[j : j + len(sweeps.TIME)], item)
            measured[stamp] = {"early": pre, "spectra": specs}
        out[group] = measured
        print(group, len(measured), sum(len(v["spectra"]) for v in measured.values()), flush=True)
    return {"display_only": True, "floor_db": -DYNAMIC_RANGE, "series": out}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if args.check and not PATH.exists():
        raise ValueError("missing display evidence")
    write(PATH, series())
