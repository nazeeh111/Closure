"""Build the v0.5.0 measurement study from the distributed numerical records."""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from paper.echo import FAINT, MUTED, ORANGE, SEA, TEAL, Study
from paper.report import (
    BLUE,
    BOLD,
    GRAY,
    ICE,
    INK,
    REG,
    SITE,
    SKY,
    URL,
    WIDTH,
    R,
    X,
    load,
)

NOTES = URL + "/blob/v0.5.0/"
A = load("comb-outcome")["target"]
B = load("comb-prediction")["pilot"]
LEVELS = load("phasor-check")["minimum_by_subset_size"]
STRESS = load("tone-shift")["records"]
CROSS = load("shape-check")
BANDS = load("shape-bounds")["records"]["held"]
COUNTS = load("comparison-check")
SCHEDULES = load("slot-study")
PALETTE = ("#edf1f3", "#c5dce3", "#93c8c8", "#4d9d9f", "#17717b", "#103e55")


def signed(v, n=2):
    return f"{v:+.{n}f}".replace("-", "−")


class Report(Study):
    def __init__(self, path):
        super().__init__(path)
        self.c.setTitle("Closure | What survived the measurement?")
        self.c.setSubject(
            "Measuring six radio tones, fitting competing models and choosing the next observation."
        )

    def start(self, section, title, subtitle):
        if self.p:
            self.c.showPage()
        self.p += 1
        self.c.bookmarkPage(str(self.p))
        self.c.addOutlineEntry(title, str(self.p))
        self.text(X, 38, "Closure", 15, BOLD, TEAL, href=URL)
        self.text(X + 72, 38, "MEASUREMENT STUDY    /    0.5.0", 8.6, BOLD, GRAY)
        self.text(R, 38, section.upper(), 8.8, BOLD, INK, "right")
        self.line(X, 50, R, 50, INK, 0.9)
        self.text(X, 88, title, 23.6, BOLD, w=WIDTH)
        self.para(115, subtitle, size=11.7, color=GRAY, leading=16, bottom=150)
        self.line(X, 745, R, 745)
        self.text(
            X,
            762,
            "Closure contributors    /    github.com/nazeeh111/Closure",
            8.8,
            REG,
            GRAY,
            href=URL,
        )
        self.text(R - 74, 762, "DECEMBER 2026", 8.2, BOLD, GRAY, "right")
        self.text(R, 762, f"{self.p:02}   /   10", 9.2, BOLD, INK, "right")

    def tag(self, x, y, s, c=TEAL):
        self.text(x, y, s.upper(), 8.7, BOLD, c)

    def refs(self, label, url, label2, url2):
        self.text(X, 725, label, 9.5, REG, BLUE, w=240, href=url)
        self.text(R, 725, label2, 9.5, REG, BLUE, "right", w=270, href=url2)


def tone_values(packet, step):
    a, b = packet["measurement"]["steps"][step]["sections"]
    for f, v, w in zip((-4, -3, -2, 2, 3, 4), a["lines"], b["lines"], strict=True):
        u, z = v["amplitude"], w["amplitude"]
        g, h = max(v["guards"]), max(w["guards"])
        yield f, *(20 * math.log10(x) for x in (z / u, (z - h) / (u + g), (z + h) / (u - g)))


def front(p):
    p.start(
        "The question",
        "What survived the measurement?",
        "A radio tone rose while another fell in half a second. Could the receiver have done it? Two recordings, an unsuccessful prediction and a bound on what a simpler explanation would cost.",
    )
    p.tag(X, 171, "First level   /   measured change in amplitude")
    x0 = X + 95

    def x(v):
        return x0 + (v + 6) * 27

    p.text(X, 197, "Offset", 9, BOLD, GRAY)
    p.text(R - 55, 197, "W2NAF", 9, BOLD, TEAL, "right")
    p.text(R, 197, "N6GN", 9, BOLD, BLUE, "right")
    for i in range(-6, 7, 2):
        p.text(x(i), 197, str(i).replace("-", "−"), 9, REG, GRAY, "middle")
        p.line(x(i), 204, x(i), 414, FAINT if not i else MUTED, 0.9 if not i else 0.5)
    for n, (a, b) in enumerate(zip(tone_values(A, 0), tone_values(B, 0), strict=True)):
        hz, va, *_ = a
        vb = b[1]
        y = 222 + n * 34
        p.text(X, y + 3, signed(hz, 0) + " kHz", 10.5, REG, INK)
        p.line(x(va), y, x(vb), y, FAINT, 1.1)
        p.dot(x(vb), y, 3.6, BLUE)
        p.dot(x(va), y, 4.3, TEAL)
        p.text(R - 55, y + 3, signed(va), 10.4, REG, TEAL, "right")
        p.text(R, y + 3, signed(vb), 10.4, REG, BLUE, "right")
    p.note(
        435,
        "Changes in dB between windows centered 500 ms apart. Frequencies are relative to the recorded carrier. W2NAF received 10 MHz, N6GN 15 MHz. The two links do not isolate the effect of frequency.",
        468,
    )
    p.section(492, "The prediction and the measurement")
    p.para(
        516,
        "The registered gain prediction missed. Only one of the first five levels cleared the threshold. The separate phase criterion in the same recording passed. Neither result identifies the cause. A timing shift of nine milliseconds changes the gain verdict, while the strongest level remains unusual throughout the tested grid.",
        bottom=574,
    )
    p.box(
        595,
        "A stronger question for a small instrument",
        "How much would the measurements have to change before a common gain and delay could explain them? At the first level the answer exceeds 46% at W2NAF. Even after discarding any one of six tones, the threshold exceeds 23%. The assumptions and attaining fits are on page 4.",
        height=90,
    )
    p.refs(
        "Try the six tones offline",
        SITE + "tones.html",
        "Read the protocol fixed before scoring",
        URL + "/blob/predictions-015/experiments/COMB.md",
    )


def gain(p):
    p.start(
        "Register 015",
        "How far apart are the plausible gains?",
        "A small dot marks the measured change at each signed tone. Each bar allows both of its measurements to move by the amplitude of the strongest nearby guard frequency.",
    )
    rows = list(tone_values(A, 0))
    left = min(r[3] for r in rows)
    right = max(r[2] for r in rows)

    def x(v):
        return X + 68 + 25 * (v + 10)

    p.rect(x(left), 169, x(right) - x(left), 192, "#fff0d7")
    for j in range(-10, 8, 2):
        p.line(x(j), 169, x(j), 361, FAINT if not j else MUTED, 0.55)
        p.text(x(j), 378, str(j).replace("-", "−"), 9, REG, GRAY, "middle")
    p.text(R, 378, "dB", 9, REG, GRAY, "right")
    for j, (f, observed, lo, hi) in enumerate(rows):
        y = 185 + 32 * j
        col = TEAL if observed > 0 else BLUE
        p.text(X, y + 3, signed(f, 0) + " kHz", 10, REG, INK)
        p.line(x(lo), y, x(hi), y, col, 3)
        for v in (lo, hi):
            p.line(x(v), y - 5, x(v), y + 5, col, 1.3)
        p.dot(x(observed), y, 4, INK)
    p.text((x(left) + x(right)) / 2, 162, f"{right - left:.3f} dB", 10.3, BOLD, ORANGE, "middle")
    p.note(
        402,
        "The amber gap runs from the smallest upper limit at +3 kHz to the largest lower limit at −2 kHz. Even the most favorable single omission leaves 4.796 dB of separation.",
        436,
    )
    p.section(460, "Two errors for each change")
    p.para(
        484,
        "Take the later amplitude minus its allowance and divide by the earlier amplitude plus its allowance. This gives the smallest possible ratio. Reverse both signs for the largest. The smallest possible spread is the gap between the two furthest disjoint ranges, or zero if they all intersect.",
        bottom=535,
    )
    p.para(
        557,
        "One guard is the largest amplitude 25, 35 or 45 Hz to either side of a tone. Require a signal at least three times that amplitude in each window. Use four or more tones. An interferer exactly on a tone could evade the guard. These limits describe a sensitivity test, without a statistical confidence level.",
        bottom=613,
    )
    p.box(
        630,
        "A separate prediction about phase",
        "The three positive tones gave a wrapped second difference of 77.695°. Allowing for the error disks consumes 46.252°. The 31.443° remainder clears the 20° test. Common phase and a straight phase slope cancel in this calculation.",
        height=75,
    )
    p.refs(
        "All tone and control measurements",
        NOTES + "docs/tones.md",
        "Check all 2,520 projections independently",
        NOTES + "experiments/comb_check.py",
    )


def timing(p):
    p.start(
        "Alignment",
        "Nine milliseconds change the verdict",
        "The main prediction required at least two of the first five levels to show more than 2 dB of spread. The registered placement gave one. A later placement gives two.",
    )
    q = STRESS["iq-b"]
    p.tag(X, 166, "Number of W2NAF levels above 2 dB")
    off = X + 66
    dw = (WIDTH - 66) / 121
    dy = 16
    for i, d, n, *_ in q["rows"]:
        p.rect(off + (i + 60) * dw, 184 + (4 - d) * dy, dw + 0.14, dy + 0.08, PALETTE[n])
    for k in (-4, -2, 0, 2, 4):
        p.text(off - 10, 195 + (4 - k) * dy, signed(k / 8, 2) + " Hz", 8.7, REG, GRAY, "right")
    for k in range(-60, 61, 20):
        xpos = off + (k + 60.5) * dw
        p.text(xpos, 345, signed(k, 0) if k else "0", 8.8, REG, GRAY, "middle")
    for n, c in enumerate(PALETTE):
        p.rect(X + n * 38, 360, 15, 9, c)
        p.text(X + n * 38 + 19, 368, n, 9, REG, GRAY)
    p.text(R, 369, "Window shift in milliseconds", 9, REG, GRAY, "right")
    for k, c in [(0, INK), (9, ORANGE)]:
        xpos = off + (k + 60.5) * dw
        p.dot(xpos, 256, 5.2, "#ffffff")
        p.dot(xpos, 256, 3.2, c)
    p.note(
        395,
        "Black marks the registered setting. Orange marks the nearest reversal at the same carrier. Rows shift the carrier estimate. Each of the 1,089 cells reuses the same W2NAF recording.",
        430,
    )
    p.section(454, "Separate the single step from the five-step claim")
    rows = [["Receiver", "Gain count met", "Phase count met", "First-level range"]]
    for label, key in (("W2NAF", "iq-b"), ("N6GN", "iq-open")):
        s = STRESS[key]
        rows.append(
            [
                label,
                f"{s['gain_two']:,} / 1,089",
                f"{s['phase_one']:,} / 1,089",
                f"{s['smallest_first_mdb'] / 1000:.3f}–{s['largest_first_mdb'] / 1000:.3f} dB",
            ]
        )
    p.grid(486, [110, 124, 128, 158], rows, 25)
    p.para(
        579,
        "The strongest step at W2NAF never fell below 4.775 dB on this grid. The corresponding N6GN step never exceeded 0.265 dB. The other levels were more sensitive to which samples and neighboring frequencies entered the comparison.",
        bottom=630,
    )
    p.para(
        653,
        "A search using only the tones placed their onset at 36.660 seconds and the carrier at +17.875 Hz. The registered placement came from a separate noise segment. The automatically selected result is exploratory and cannot replace the original miss.",
        bottom=704,
    )
    p.refs(
        "Move the alignment yourself",
        SITE + "tones.html#w2naf-timing",
        "Reproduce the sensitivity grid",
        NOTES + "experiments/tone_shift.py",
    )


def inverse(p):
    p.start(
        "Joint fit",
        "How much error buys a simpler explanation?",
        "Allow one overall gain, phase and delay between the two time windows. Give each complex reading a disk of possible true values. How large must those disks be before all tones agree?",
    )
    p.tag(X, 164, "Minimum relative error   /   percent of the observed magnitude")
    x0 = X + 65

    def x(v):
        return x0 + v * 7

    for k in range(0, 51, 10):
        p.text(x(k), 194, str(k) + "%", 9, REG, GRAY, "middle")
        p.line(x(k), 202, x(k), 380, MUTED, 0.55)
    p.text(R, 194, "W2NAF", 9, BOLD, TEAL, "right")
    for i in range(5):
        a = LEVELS[f"target/relative/{i}/" + ("5" if i in (2, 4) else "6")]
        b = LEVELS[f"pilot/relative/{i}/6"]
        y = 221 + i * 35
        p.text(X, y + 2, f"Level {i + 1}", 10.2, REG, INK)
        p.rect(x0, y - 5, x(a[0] / 100) - x0, 6, TEAL)
        p.rect(x0, y + 3, x(b[1] / 100) - x0, 4, BLUE)
        p.text(R, y + 3, f"{a[0] / 100:.2f}–{a[1] / 100:.2f}%", 10.2, REG, TEAL, "right")
    p.note(
        401,
        "Teal marks W2NAF, blue N6GN. N6GN needs at most 1.20% in any of the five cases. Five tones qualified at W2NAF levels 3 and 5. The other rows use six tones.",
        438,
    )
    p.section(459, "An exclusion and a construction")
    p.para(
        483,
        "Multiplying an uncertain complex reading by a gain and phase rotation gives another disk. It can explain the later reading exactly when the disks overlap. The same gain and phase slope must work on every tone, so independent per-tone checks can be misleading.",
        bottom=536,
    )
    p.para(
        554,
        "For each lower limit, cover all positive gains by transforming a gain s to s divided by 1 + s. A second program rules out every interval by magnitude or by exhausting the corners of the allowed phase regions. At the upper limit it substitutes an explicit gain and phase ramp. The checker verified 44 fits.",
        bottom=610,
    )
    p.box(
        626,
        "Which tone matters most?",
        "Losing +2 kHz brings the first W2NAF bound down to 23.33–23.34%. With errors proportional to nearby interference instead, −2 kHz matters most. The receiver and uncertainty model both influence the best calibration.",
        height=78,
    )
    p.refs(
        "Reconstruct the disk argument",
        NOTES + "docs/tone-limits.md",
        "Inspect the independent verifier",
        NOTES + "experiments/phasor_check.py",
    )


def repeated(p):
    p.start(
        "Registers 014 and 014a",
        "Would the same noise identify the path?",
        "The waveform contains two identical two-second noise passages, 27 seconds apart. Use the first second of each to define two candidate network responses, A and B. Then ask which candidate fits each reserved section.",
    )
    p.tag(X, 176, "Similarity after allowing scale, phase and delay")
    q = CROSS["comparisons"]["full"]
    for i, row in enumerate(q["pairs"]):
        y = 217 + i * 70
        p.text(X, y + 13, "Held " + ("A" if i == 0 else "B"), 11, BOLD)
        for j, v in enumerate(row):
            mid = X + 97 + 186 * j
            col = SEA if i == j else ICE
            p.rect(mid, y - 14, 177, 60, col)
            p.text(mid + 12, y + 3, "Against " + ("A" if j == 0 else "B"), 9.5, REG, GRAY)
            p.text(
                mid + 12, y + 30, f"{v['lower'] / 10**12:.6f}", 18, BOLD, TEAL if i == j else INK
            )
    p.note(
        364,
        "Teal marks the predicted identities. Each correct match needed a lead of 0.10. Both sections favored A. The first lead was +0.007 and the second was −0.063. Both missed the threshold.",
        405,
    )
    p.section(426, "Could a few bad bands account for the change?")
    p.para(
        449,
        "Assume trustworthy readings can each move by 1 dB and 5°. Of 76 signed frequency bands, only 25 can fit one common explanation. Two largest sets exist. They share 24 bands and exchange +2750 and +2950 Hz.",
        bottom=497,
    )
    w = WIDTH / 90
    by = {r["index"]: r for r in BANDS["contrasts"]}
    model = BANDS["fits"]["joint"]
    for j in range(90):
        col = (
            ICE
            if j not in by
            else TEAL
            if j in model["always_kept"]
            else ORANGE
            if j in model["exchangeable"]
            else "#bbc6ce"
        )
        p.rect(X + w * j, 514, w - 0.65, 30, col)
    for i, label in [(0, "−4.5 kHz"), (45, "Carrier"), (90, "+4.5 kHz")]:
        p.text(
            X + w * i,
            560,
            label,
            9.3,
            REG,
            GRAY,
            "left" if i == 0 else "right" if i == 90 else "middle",
        )
    p.note(
        585,
        "Teal bands appear in both largest fits. Orange bands are exchangeable. Gray bands occur in neither. The pale gaps omit the carrier neighborhood and the two 1 kHz tone neighborhoods.",
        617,
    )
    p.para(
        642,
        "Two adjacent 400 ms sections within W2NAF already give a maximum of 24 bands, versus all 76 at N6GN. The shorter measurement could be noisier. These comparisons cannot identify the cause or prove a change in ionospheric path length.",
        bottom=698,
    )
    p.refs(
        "Inspect both unsuccessful predictions",
        NOTES + "docs/shape.md",
        "Review the 93,302 phase coincidences",
        NOTES + "docs/band-support.md",
    )


def clock(p):
    p.start(
        "Register 013",
        "A weak pulse can move a clock by an hour",
        "The broadcasts carry calendar information on a 100 Hz tone. Each vertical strip below is a second of a real AC0G-B4 recording. Read down to see how long the tone lasts.",
    )
    data = load("clock-traces")["b4_0103_faded"]
    q = load("clock-study")["readings"]["b4_0103_faded"]["frames"][0]
    assert q["erased_seconds"] == [12, 20, 30, 31]
    high = sorted(t for t in data if t is not None)[-100]
    left = X + 50
    w = (WIDTH - 50) / 60
    p.tag(X, 166, "Received 100 Hz tone   /   magnitude in 20 ms intervals")
    for k in range(60):
        for j, v in enumerate(data[50 * k : 50 * (k + 1)]):
            level = min(5, int((v or 0) * 6 / high))
            p.rect(left + k * w, 190 + j * 3.5, w - 0.32, 3.59, PALETTE[level])
    for j in (0, 200, 500, 800, 1000):
        p.text(left - 8, 193 + j * 0.175, str(j), 9, REG, GRAY, "right")
    for k in (0, 10, 20, 30, 40, 50, 60):
        p.text(left + w * k, 384, str(k), 9.1, REG, GRAY, "middle")
    for k in q["erased_seconds"]:
        p.rect(left + k * w, 180, w - 0.4, 6, ORANGE)
    p.note(
        406,
        "Seconds run across the page and milliseconds down it. Orange marks missing calendar bits at seconds 12, 20, 30 and 31. At second 20 a short versus a long pulse can distinguish 00 from 01 hours.",
        446,
    )
    p.section(461, "What did the unfamiliar recordings show?")
    rows = [
        ["Recording", "First blind rule", "Exploratory follow-up"],
        ["Local KiwiSDR", "One match", "Start +0.840 s"],
        ["W2NAF", "Two minutes", "Minute tone selects 19:08"],
        ["SDRUtah", "Size rejected", "End within 0.563 s"],
        ["Gqrx, earlier", "Stereo rejected", "Partial minute selects 20:56"],
        ["Gqrx, later", "Stereo rejected", "Start +0.447 s"],
    ]
    p.grid(492, [137, 141, 242], rows, 23)
    p.para(
        642,
        "The prediction required three unique matches within two seconds of the filenames and no wrong unique match. It got one of five. The Utah timeline is consistent with naming at the end. The original start-time score remains a miss.",
        bottom=701,
    )
    p.refs(
        "Inspect second 20",
        SITE + "clock.html#fade",
        "Check the one-second Gqrx follow-up",
        NOTES + "docs/one-pulse.md",
    )


def slots(p):
    p.start(
        "Observation design",
        "Save sixteen seconds out of four minutes",
        "Suppose the recorder has a stable second grid and needs to keep only the most informative slots. One marked fade can erase any five consecutive seconds. One other bit can be wrong.",
    )
    p.tag(X, 168, "One optimal schedule   /   each mark saves a whole second")
    spec = SCHEDULES["cases"][0]["plan"]["sparse"]["plans"][-1]
    assert spec["count"] == 16 and spec["span"] == 199
    for m in range(4):
        left = X + 77
        w = (WIDTH - 77) / 60
        y = 204 + m * 37
        p.text(X, y + 11, f"Minute {m + 1}", 10.1, REG, INK)
        for j in range(60):
            col = TEAL if m * 60 + j in spec["slots"] else ICE
            p.rect(left + w * j, y, w - 0.7, 16, col)
            if col == TEAL and j not in (30, 31):
                p.text(left + w * (j + 0.5), y - 4, j, 8.5, REG, TEAL, "middle")
        p.text(left + w * 31, y - 4, "30, 31", 8.5, REG, TEAL, "middle")
    p.note(
        356,
        "The first follow-up boundary is second zero. In each row keep seconds 20, 30 and 31 plus one minute bit. The schedule runs from 13 through 211. Acquisition and clock synchronization are extra.",
        390,
    )
    p.section(414, "An extra doubt costs ninety more seconds")
    p.grid(
        448,
        [166, 84, 147, 123],
        [
            ["Original errors", "Labels", "Seconds saved", "Span"],
            ["None, tightest span", "16", "17", "192 s"],
            ["None, least storage", "16", "16", "199 s"],
            ["One, both limits", "376", "106", "230 s"],
        ],
        25,
    )
    p.para(
        566,
        "Every pair needs three distinguishing bits after a fade. Two differences could be explained by one error under each hypothesis. With 376 labels, 96 positions are forced. The independent checker rejects all 11,440 useful ways to add only nine positions. Twenty choices work with ten more.",
        bottom=629,
    )
    p.box(
        643,
        "The limit is conditional",
        "These counts assume a known second grid and marked losses. A precise time label alone cannot establish a radio’s physical delay.",
        height=68,
    )
    p.refs(
        "Try a lost cluster and a wrong bit",
        SITE + "clock.html#sparse",
        "Check the complete storage proof",
        NOTES + "docs/time-slots.md",
    )


def reversal(p):
    p.start(
        "Missing reference readings",
        "Can more readings change the winner?",
        "Two W2NAF streams on 10 MHz show a relative timing drift. We compared a transferred correction with a fixed delay across 44 half-hours after an initial calibration.",
    )
    p.tag(X, 168, "Reference lag available   /   after the first two hours")
    for j, day in enumerate((10, 11)):
        values = load(f"2024-05-{day}")["lag_s"][4:]
        assert len(values) == 44
        y = 198 + j * 48
        p.text(X, y + 12, f"May {day}", 10.2, BOLD)
        for k, a in enumerate(values):
            p.rect(X + 61 + k * 9.18, y, 8.3, 16, TEAL if a is not None else MUTED)
        p.text(R, y + 12, f"{sum(v is not None for v in values)} / 44", 10.2, REG, INK, "right")
    p.note(
        285,
        "Teal denotes measured lags. Gray denotes gaps. Each forecast comparison uses one shared value per gap. Positive differences in absolute error favor the correction.",
        324,
    )
    p.section(343, "May 10 held up to six incorrect lags")
    p.para(
        367,
        "Even with all seven gaps against it, the correction leads by 118.929 seconds of total absolute error. Six changed reference readings still leave at least 5.129 seconds. Seven changes can reverse the order.",
        bottom=412,
    )
    p.section(439, "May 11 depended on missing values")
    p.para(
        463,
        "The correction led by 7.546 seconds on average over the twelve measured half-hours. The 32 gaps allow either model to win. Seek the largest separation between their predictions first. A recovered value removes twice that separation from the width of the possible total score.",
        bottom=510,
    )
    q = COUNTS["storm-11"]
    rows = [["Favored solution", "Just too few", "Best total", "Enough", "Best total"]]
    for k, name in (("a", "Correction"), ("b", "Fixed delay")):
        r = q[k]
        rows.append(
            [
                name,
                str(r["minimum"] - 1),
                signed(float(r["one_less_total_s"]), 3) + " s",
                str(r["minimum"]),
                signed(float(r["attained_total_s"]), 3) + " s",
            ]
        )
    p.grid(548, [155, 87, 99, 65, 114], rows, 25)
    p.para(
        647,
        "The table gives the best result achievable if recovered readings favor the named model. Five favorable recoveries can establish a correction win, eighteen a fixed-delay win. Some gaps may have no physically meaningful lag to recover.",
        bottom=700,
    )
    p.refs(
        "Challenge the May 11 result",
        SITE + "compare.html#storm-11",
        "See the proof and recovery times",
        NOTES + "docs/measurement-budget.md",
    )


def networks(p):
    p.start(
        "Outside instruments",
        "The choice of dates matters",
        "A radar spectrum can be a better predictor than signal strength for one comparison calendar and worse for another. Fix the calendar before looking at the answers.",
    )
    p.tag(X, 167, "Oregon radar comparison   /   worst lead in percentage points")
    p.grid(
        199,
        [209, 86, 112, 113],
        [
            ["Western coverage rule", "Pairs", "Equal pairs", "Equal winters"],
            ["Ignore coverage", "27,236", "+3.37", "+2.23"],
            ["Hypothetical coverage A", "19,381", "−0.57", "−2.10"],
            ["Hypothetical coverage B", "18,201", "+0.32", "−1.16"],
        ],
        26,
    )
    p.para(
        318,
        "All rows match dates 2 to 28 days apart and eastern radar coverage within ten percentage points. The western coverage assigned to missing data changes the pair list. A negative lower limit admits a win by intensity. The coverage assumptions are hypothetical.",
        bottom=373,
    )
    p.para(
        389,
        "On the original fixed set of 48,399 pairs, even the worst assignments to all 908 gaps cannot reverse the winner. Thirteen changed references are insufficient. An explicit arrangement with fourteen does reverse it.",
        bottom=439,
    )
    p.section(465, "The independent ionosondes")
    p.para(
        490,
        "Scranton issued 583 forecasts for each of two reference stations across 880 scheduled slots. The primary low-band order test required at least 58% overall and above 50% in each ten-day half.",
        bottom=533,
    )
    p.grid(
        563,
        [164, 107, 136, 113],
        [
            ["Station", "Overall", "Last ten days", "Verdict"],
            ["Millstone Hill", "56.85%", "47.53%", "Failed"],
            ["Alpena", "60.33%", "47.16%", "Failed"],
        ],
        24,
    )
    p.note(
        654,
        "Both passed a separate comparison of changes 90 minutes apart on available observations. Missing targets could reverse it. Height order at matched hours cannot establish a disturbance arrival time.",
        700,
    )
    p.refs(
        "Try the Oregon pairing rules",
        SITE + "compare.html#oregon",
        "Read the Scranton outcome",
        NOTES + "docs/ion-results.md",
    )


def next_test(p):
    p.start(
        "Field work",
        "Which observations would help most?",
        "The W2NAF and N6GN receivers used different radio frequencies. A frequency-dependent change at the transmitter, in the path or in the receiving system could account for their disagreement.",
    )
    p.tag(X, 165, "Remove the site and frequency ambiguity")
    for j, v in enumerate(("10 MHz", "15 MHz")):
        p.text(X + 251 + j * 143, 200, v, 11, BOLD, INK, "middle")
    for i, label in enumerate(("Site A", "Site B")):
        p.text(X + 19, 242 + i * 53, label, 11, BOLD)
        for j in (0, 1):
            x = X + 185 + 143 * j
            y = 211 + 53 * i
            p.rect(x, y, 132, 43, SEA if i == j else SKY)
            p.text(
                x + 66,
                y + 26,
                "Measured" if i == j else "Add this path",
                10.4,
                BOLD,
                TEAL if i == j else BLUE,
                "middle",
            )
    p.note(
        333,
        "The diagonal represents the existing two-site design. Record both missing paths during a future test. They cannot be reconstructed from this archived pair.",
        374,
    )
    p.section(393, "Collect controls at the same time")
    p.para(
        419,
        "Split a common antenna feed into two receiver chains and retain raw I/Q with a clock log. Measure the receiver against a known bench signal. Record nearby quiet periods and independent ionosonde or satellite data. Fix the tone selection, error model and timing tolerance before seeing the event.",
        bottom=482,
    )
    p.section(502, "Run the checks")
    p.para(
        527,
        "The source and accompanying tables preserve the estimates, abstentions and controls. Original recordings remain with the providers. Public GitHub readbacks document issue order. They cannot certify absence of prior knowledge. This study reports no operational warning or confirmed atmospheric discovery.",
        bottom=588,
    )
    for j, (title, addr) in enumerate(
        [
            ("Record and analyze a test signal on your own radio", NOTES + "docs/tone-reader.md"),
            (
                "Reproduce the registered predictions, failed tests and follow-ups",
                NOTES + "docs/reproduce.md",
            ),
            ("Download the instrument, tables and earlier studies", URL + "/releases/tag/v0.5.0"),
            (
                "Source credits and licensing for HamSCI, NIST, GIRO, SuperDARN and radio operators",
                NOTES + "NOTICE.md",
            ),
            (
                "Original WWV/H scientific modulation waveform, Collins and collaborators",
                "https://doi.org/10.5281/zenodo.5602094",
            ),
            (
                "Next prospective station experiment and conditions for replication",
                URL + "/blob/predictions-005/experiments/REPLICATION.md",
            ),
        ]
    ):
        p.link(610 + 19 * j, title, addr)


def build(path):
    if path.exists():
        raise FileExistsError(path)
    p = Report(path)
    for page in (
        front,
        gain,
        timing,
        inverse,
        repeated,
        clock,
        slots,
        reversal,
        networks,
        next_test,
    ):
        page(p)
    p.c.save()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    build(cli.parse_args().out)
