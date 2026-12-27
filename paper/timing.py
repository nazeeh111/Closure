"""Small, accessible, dependency-free chart of the two held days for GitHub."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def chart():
    a = [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="420" '
            'viewBox="0 0 1100 420" role="img" aria-labelledby="title desc">'
        ),
        '<title id="title">Relative receiver lag at W2NAF on 10 and 11 May 2024</title>',
        (
            '<desc id="desc">A slope fixed in April predicts a loss of about 12 seconds in a day. '
            "Measured dots track the predicted line. Coverage falls from 41 of 48 half-hours "
            "to 15 of 48.</desc>"
        ),
        '<rect width="1100" height="420" rx="13" fill="#f4f6fa"/>',
        '<g font-family="Arial, Helvetica, sans-serif" font-size="17" fill="#19202b">',
        '<text x="34" y="44" font-size="24" font-weight="bold">Relative lag at 10 MHz</text>',
        '<circle cx="564" cy="36" r="5" fill="#2057ab"/>',
        '<text x="579" y="43">Measured</text>',
        '<path d="M700 36h31" stroke="#19202b" stroke-width="2.8"/>',
        '<text x="742" y="43">Clock model</text>',
        '<path d="M891 36h31" stroke="#6c737c" stroke-dasharray="6 6" stroke-width="2"/>',
        '<text x="934" y="43">Fixed delay</text>',
    ]
    f = json.loads((ROOT / "evidence" / "forecast.json").read_text())
    hz = f["receiver_transfer"]["prediction_hz"]
    for j, day in enumerate(("10", "11")):
        d = json.loads((ROOT / "evidence" / f"2024-05-{day}.json").read_text())
        n = sum(v is not None for v in d["lag_s"])
        a += [
            f'<g transform="translate({34 + j * 540},0)">',
            f'<text x="0" y="97" font-size="21" font-weight="bold">May {day}, 2024</text>',
            f'<text x="487" y="97" text-anchor="end">{n} / 48 half-hours</text>',
            '<rect x="53" y="126" width="425" height="190" fill="white"/>',
            '<rect x="53" y="126" width="35.42" height="190" fill="#dfe9f7"/>',
        ]

        def y(v):
            return 126 - 190 * v / 16

        for v in [0, -4, -8, -12, -16]:
            a += [
                f'<path d="M53 {y(v):.2f}h425" stroke="#d2d8e1"/>',
                f'<text x="45" y="{y(v) + 5:.2f}" text-anchor="end" fill="#505965">{v} s</text>',
            ]
        for h in [0, 6, 12, 18, 24]:
            a.append(
                f'<text x="{53 + h * 425 / 24:.2f}" y="343" text-anchor="middle" fill="#505965">{h:02}</text>'
            )
        t0 = d["if_initial_lag_s"]
        end = t0 - 86400 * hz / (1000 + hz)
        a += [
            f'<path d="M53 {y(d["fixed_initial_lag_s"]):.2f}h425" stroke="#6c737c" stroke-width="2" stroke-dasharray="6 6"/>',
            f'<path d="M53 {y(t0):.2f}L478 {y(end):.2f}" stroke="#19202b" stroke-width="2.5"/>',
        ]
        for i, v in enumerate(d["lag_s"]):
            if v is not None:
                a.append(
                    f'<circle cx="{53 + (i + 0.5) * 425 / 48:.2f}" cy="{y(v):.2f}" r="4.1" fill="#2057ab"/>'
                )
        a.append("</g>")
    a.extend(
        [
            '<text x="34" y="389" fill="#505965">UTC hours. Shading marks the two-hour calibration. Lines continue through gaps in the measurements.</text>',
            "</g></svg>",
        ]
    )
    return "\n".join(a) + "\n"


if __name__ == "__main__":
    (ROOT / "docs" / "timing.svg").write_text(chart())
