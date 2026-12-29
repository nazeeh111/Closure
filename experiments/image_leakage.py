"""Deliberately fast real gain can mix the mirror image into a positive-frequency test."""

from __future__ import annotations

import numpy as np

from closure.envelope import lower_bound, native


def field():
    t = np.arange(12000) / 48000
    a = 2 * np.pi * t * (400 + 5000 * t)
    b = 2 * np.pi * 16 * t
    g = 1 + 0.6 * np.cos(2 * a + 3 * b) - 0.3 * np.cos(2 * a - b)
    signal = np.exp(1j * a) + 0.55 * np.exp(1j * (a + b))
    return t, g, signal


def example():
    t, g, signal = field()
    out = {}
    for name, gain in (("flat", np.ones_like(g)), ("fast", g)):
        real = gain * signal.real
        _, _, v, guard = native(t, real, 0, 16, sensitivity=True)
        a = 2 * np.pi * t * (400 + 5000 * t)
        z = np.exp(-2j * np.pi * 16 * t)
        mixed = gain * signal * np.exp(-1j * a) * np.sin(4 * np.pi * t) ** 2
        vv = [np.sum(mixed * z**j) for j in range(-5, 7)]
        out[name] = {
            "nominal_real_input": lower_bound(v),
            "relaxed_real_input": guard[-1],
            "nominal_complex_input": lower_bound(vv),
        }
    return out


if __name__ == "__main__":
    import json

    print(json.dumps(example(), indent=2))
