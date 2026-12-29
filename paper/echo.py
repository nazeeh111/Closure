"""Build the eclipse and calibration study from the released numerical records."""

from __future__ import annotations

import argparse
import base64
import math
from collections import Counter
from itertools import pairwise
from pathlib import Path

from paper.report import (
    BLUE,
    BOLD,
    GRAY,
    ICE,
    INK,
    MONO,
    REG,
    SITE,
    SKY,
    URL,
    WIDTH,
    Paper,
    R,
    X,
    load,
)

TEAL = "#006c61"
SEA = "#e1f4ee"
ORANGE = "#b54d0d"
FAINT = "#91a2b5"
MUTED = "#d8dee7"
NOTES = URL + "/blob/v0.4.0/"
LAB = SITE + "echo.html"
A = "AB5YO-40m"
B = "AB5YO-60m"
C = "N5DUP-40m"
D = "N6RFM-40m"
HELD = (B, C, D)
SC = load("echo-scores")
PLAN = load("echo-forecast")["forecast"]
LABELS = load("echo-labels")
ANGLES = {
    A: load("echo-side")["development"],
    **{k: v["summary"] for k, v in load("echo-side-check")["groups"].items()},
}
CERT = load("phase-certificate")
NATIVE = load("voltage-check")


def named(key):
    return key.replace("-", "  ").replace("m", " m")


def fmt(x, places=2):
    return f"{x:.{places}f}".replace("-", "−")


def unit_time(key):
    return key[:2] + ":" + key[2:]


class Study(Paper):
    def __init__(self, path):
        super().__init__(path)
        self.c.setTitle("Closure | When a radio changes an echo")
        self.c.setSubject(
            "A held receiver experiment, voltage counterexamples and sharp calibration limits for nine digital responses."
        )

    def start(self, section, title, subtitle):
        if self.p:
            self.c.showPage()
        self.p += 1
        self.c.bookmarkPage(str(self.p))
        self.c.addOutlineEntry(title, str(self.p))
        self.text(X, 38, "Closure", 15, BOLD, BLUE, href=URL)
        self.text(X + 72, 38, "ECHO STUDY    /    0.4.0", 8.6, BOLD, GRAY)
        self.text(R, 38, section.upper(), 8.8, BOLD, INK, "right")
        self.line(X, 50, R, 50, INK, 0.9)
        self.text(X, 88, title, 24, BOLD, w=WIDTH)
        self.para(115, subtitle, size=11.8, color=GRAY, leading=16, bottom=148)
        self.line(X, 745, R, 745)
        self.text(
            X,
            762,
            "Closure contributors    /    HamSCI eclipse observations and digital controls",
            8.7,
            REG,
            GRAY,
            href=URL,
        )
        self.text(R - 74, 762, "29 DEC 2026", 8.2, BOLD, GRAY, "right")
        self.text(R, 762, f"{self.p:02}   /   08", 9.2, BOLD, INK, "right")

    def note(self, y, msg, bottom):
        self.para(y, msg, size=9.4, leading=12.5, color=GRAY, bottom=bottom)

    def box(self, y, title, body, height=73):
        self.rect(X, y, WIDTH, height, SKY)
        self.text(X + 12, y + 19, title, 11, BOLD, BLUE, w=WIDTH - 24)
        self.para(
            y + 36, body, x=X + 12, width=WIDTH - 24, size=10.3, leading=13.3, bottom=y + height - 9
        )

    def grid(self, y, widths, rows, step=23):
        assert sum(widths) == WIDTH
        x = X
        cols = []
        for i, w in enumerate(widths):
            cols.append((x + 7 if i == 0 else x + w - 7, w - 12, "left" if i == 0 else "right"))
            x += w
        self.table(y, cols, rows, step=step)


def trace(p, points, col=TEAL, weight=1.45):
    for a, b in pairwise(points):
        if a is not None and b is not None:
            p.line(*a, *b, col, weight)


def overview(p):
    p.start(
        "01   /   Signal",
        "When a radio changes an echo",
        "A burst of noise precedes a set of rising tones. Can inexpensive receivers predict the spacing of the later echoes, and which observations can separate a filter from the sky?",
    )
    key = "1409"
    r = load("echo-prefix")["records"][B][key]
    label = LABELS[B][key]
    curves = load("echo-curves")["series"][B][key]
    y = label["spacing_us"]
    p.section(173, "A prediction made from the first 16.95 seconds")
    p.para(
        195,
        "On 8 April 2024, WA5FRF transmitted a known sequence during the solar eclipse. At 14:09 UTC the station AB5YO recorded it on the 60 m band. Closure stopped at the first noise burst. The early phase calculation marked one delay. Ten later sweeps provided a separate measurement.",
        bottom=236,
    )
    p.text(X, 269, "Opening noise", 11.5, BOLD)
    p.text(X + 270, 269, "First later sweep", 11.5, BOLD)
    for j in range(2):
        left = X + 27 + 270 * j
        top = 288
        width = 211
        h = 104
        p.rect(left, top, width, h, ICE)
        for i in range(4):
            d = top + i * h / 3
            p.line(left, d, left + width, d, MUTED)
            p.text(left - 5, d + 3, str(-20 * i) if j else fmt(1 - i / 3, 1), 8, REG, GRAY, "right")
        if j:
            values = base64.b64decode(curves["spectra"]["0"])
            lines = label["sweeps"][0]["tones"]
            marks = [(lines[k] + 60) / 120 for k in ("first_hz", "second_hz")]
            ticks = ["−60", "−30", "0", "30", "60"]
        else:
            values = base64.b64decode(curves["early"]["lags"][0])
            marks = [(r["delay_us"] / 15.625 - 71) / 108]
            ticks = [fmt((71 + i * 27) * 0.015625, 2) for i in range(5)]
        for i, v in enumerate(ticks):
            p.text(left + width * i / 4, 408, v, 8.7, REG, GRAY, "middle")
        p.text(
            left + width / 2,
            425,
            ["Apparent delay, ms", "Residual frequency, Hz"][j],
            9,
            REG,
            GRAY,
            "middle",
        )
        pts = [
            (left + width * i / (len(values) - 1), top + h * (1 - v / 255))
            for i, v in enumerate(values)
        ]
        trace(p, pts, TEAL, 1.2)
        for m in marks:
            a, b = pts[round(m * (len(values) - 1))]
            p.line(a, b, a, top + h, ORANGE, 0.95, [3, 2])
            p.dot(a, b, 2.7, ORANGE)
    p.note(
        447,
        "Left, normalized phase-difference strength by delay. Right, power in dB below the peak after removing the nominal chirp. The orange marks show the early estimate and the first measured line pair. Display curves use 256 levels.",
        475,
    )
    p.grid(
        503,
        [211, 105, 103, 101],
        [
            ("14:09 UTC    /    AB5YO", "Early, ms", "Later, ms", "Error, µs"),
            (
                "First burst and later median",
                fmt(r["delay_us"] / 1000, 3),
                fmt(y / 1000, 3),
                fmt(abs(r["delay_us"] - y), 1),
            ),
        ],
    )
    p.para(
        566,
        "A millisecond (ms) is one thousandth of a second. A microsecond (µs) is a millionth. Each sweep rises at 10,000 Hz per second, so 1 ms of differential delay would separate its lines by 10 Hz if delay alone caused the difference. Doppler, filtering and nonlinearities can also move the peaks.",
        bottom=620,
    )
    p.link(636, "Try this file in the echo lab. Pick a delay before opening the sweeps.", LAB)
    p.box(
        660,
        "The forecast test fell short. It led to a calibration question.",
        "Only 64 of 110 held files supported a score. The subsequent work asks a narrower question. How many frequency measurements are enough to distinguish nine specified phase responses?",
    )


def results(p):
    p.start(
        "02   /   Recorded predictions",
        "What happened at the held receivers?",
        "The early estimator compares the two halves of known noise. It removes the symmetric part of their lag response. The remaining peak is a candidate separation.",
    )
    p.section(173, "From 110 scheduled recordings to 64 comparisons")
    counts = Counter()
    for v in SC["early"].values():
        counts.update(v["status_counts"])
    a = X
    pieces = [
        ("Paired", "paired", TEAL),
        ("No supported label", "no_label", ORANGE),
        ("No prediction", "not_issued", GRAY),
    ]
    for _, k, col in pieces:
        width = WIDTH * counts[k] / 110
        p.rect(a, 191, width - 1, 17, col)
        a += width
    for off, (title, k, col) in zip([0, 126, 350], pieces, strict=True):
        p.text(X + off, 227, f"{counts[k]}   {title}", 10.3, BOLD, col)
    p.para(
        256,
        "Each file counted at most once. The published plan required 74 pairs, including at least half of each group. N5DUP contributed 14 of 32. The shortest gap from the stored sample boundary to the scheduled sweep train was 2.56 seconds. This measures available data, without any claim about live processing speed.",
        bottom=309,
    )
    p.section(341, "Mean absolute error on the same pairs, microseconds")
    rows = [("Receiver and band", "Pairs", "Early", "Constant", "Folded", "Direct")]
    for key in (*HELD, None):
        q = SC["early"][key] if key else SC["primary"]
        rows.append(
            (
                named(key) if key else "All held files",
                str(q["paired"]),
                *(
                    fmt(q["comparisons"][m]["mae"])
                    for m in ("delay_us", "best_constant_us", "folded_us", "autocorrelation_us")
                ),
            )
        )
    p.grid(374, [136, 57, 78, 87, 84, 78], rows)
    p.note(
        498,
        "The constant is fitted to each group’s scored answers. Folded power and direct autocorrelation use the early samples. The primary rule required a 10% pooled improvement over the constant and wins in at least two groups.",
        531,
    )
    p.para(
        558,
        "Within 125 microseconds, the early method scored 46 hits and the fitted constants scored 38. Folded power scored 53. A rule can win more close calls and still have a larger average error. The registered metric and minimum coverage stay fixed even when the hit count looks encouraging.",
        bottom=613,
    )
    p.link(
        632,
        "Read the primary rule, minimum coverage and every planned control.",
        NOTES + "experiments/ECHO.md",
    )
    p.box(
        660,
        "The order matters",
        "On the paired files, every nonzero circular shift of the early estimates within a group increased the average error. Gaps and dependence over time prevent a simple significance interpretation.",
    )


def heights(p):
    p.start(
        "03   /   Independent instrument",
        "One spacing, three possible heights",
        "A path can reflect twice instead of once, or three times instead of once. Another possibility is one reflection in each of two layers. All can explain the original spacing.",
    )
    src = PLAN["austin"]
    observed = SC["austin"]["matched"]
    p.section(172, "Austin, Texas    /    8 April 2024")
    p.text(X, 195, "Two vs one prediction", 9.7, BOLD, ORANGE)
    p.text(X + 157, 195, "Austin ionosonde", 9.7, BOLD, TEAL)
    p.text(X + 293, 195, "Fixed height", 9.7, BOLD, GRAY)

    def x(i):
        return X + 35 + i * (WIDTH - 46) / 35

    def y(v):
        return 369 - (v - 235) * 1.50

    for v in (240, 260, 280, 300, 320):
        p.line(x(0), y(v), x(35), y(v))
        p.text(x(0) - 9, y(v) + 3, str(v), 9, REG, GRAY, "right")
    p.line(x(0), y(PLAN["fixed_km"]), x(35), y(PLAN["fixed_km"]), GRAY, 1, [4, 3])
    for i in (0, 7, 14, 21, 28, 35):
        p.text(x(i), 385, unit_time(sorted(src)[i]), 8.8, REG, GRAY, "middle")
    for col, values in [
        (ORANGE, [src[k]["heights_km"]["two_minus_one"] if src[k] else None for k in sorted(src)]),
        (TEAL, [observed[k]["hmF2_km"] if k in observed else None for k in sorted(src)]),
    ]:
        pts = [(x(i), y(v)) if v is not None else None for i, v in enumerate(values)]
        trace(p, pts, col)
        for pt in pts:
            if pt:
                p.dot(*pt, 1.95, col)
    p.note(
        406,
        "Height in kilometres at nominal UTC slots. The source is the latest supported 40 m file three to fifteen minutes earlier at AB5YO. The 20:10 slot had no source. The ionosonde measured the height of peak F2 electron density.",
        438,
    )
    rows = [("Prediction", "Mean absolute error, km", "Within 40 km")]
    for k, name in (
        ("fixed_km", "Fixed at 292.36 km"),
        ("two_minus_one", "Two versus one reflection"),
        ("F_minus_E", "F versus a 105 km E layer"),
        ("three_minus_one", "Three versus one reflection"),
    ):
        z = SC["austin"]["comparisons"][k]
        rows.append((name, fmt(z["mae"]), f"{z['hits']} / 35"))
    p.grid(470, [218, 177, 125], rows)
    p.para(
        600,
        "The two-versus-one interpretation stayed within 40 km on every available comparison. The fixed height had a smaller average error, so the independent test failed. A virtual reflection height and the height of peak electron density are different physical quantities.",
        bottom=638,
    )
    p.box(
        660,
        "The remote receivers did not jointly resolve the path",
        "The two-versus-one estimate beat copying the earlier measurement at N5DUP and N6RFM. N5DUP lacked coverage, and at N6RFM the static projection had smaller error.",
    )


def phases(p):
    p.start(
        "04   /   Weak signals",
        "A pattern that crossed two bands",
        "The strong pair predicts a phase for a weak line above it. Compare this with the observed phase. A common phase and a shift of the time origin cancel.",
    )
    p.section(172, "Phase of the high-frequency outer line")
    p.text(
        X,
        195,
        "Each dot represents one file. A lower position means a negative imaginary component.",
        10,
        REG,
        GRAY,
    )
    rows = [("Receiver", "Files", "Negative", "Protected at 1%", "Angle")]
    for i, (key, info) in enumerate(ANGLES.items()):
        left = X + 63 + i * 132
        top = 274
        col = [TEAL, TEAL, ORANGE, BLUE][i]
        radius = 58
        coords = [a["hi"] for a in info["files"].values()]
        circle = [
            (left + radius * math.cos(j * math.pi / 48), top - radius * math.sin(j * math.pi / 48))
            for j in range(97)
        ]
        trace(p, circle, MUTED, 0.7)
        p.line(left - radius, top, left + radius, top, FAINT, 0.65)
        p.line(left, top - radius, left, top + radius, MUTED, 0.65)
        for a, b in coords:
            p.dot(left + radius * a, top - radius * b, 1.75, col)
        p.line(
            left,
            top,
            left + radius * info["hi"]["real"],
            top - radius * info["hi"]["imag"],
            col,
            1.3,
        )
        p.text(left, 350, named(key), 9.4, BOLD, col, "middle")
        rows.append(
            (
                named(key),
                f"{info['accepted']} / {info['scheduled']}",
                info["negative"][0],
                info["negative"][1],
                fmt(math.degrees(info["hi"]["angle"]), 2) + "°",
            )
        )
    p.note(
        372,
        "Each circle has radius one. Right is zero degrees. The line from the centre gives the average over qualifying files. Each file averages unit phase products over at least four sweeps. The leftmost group supplied the original idea.",
        406,
    )
    p.grid(432, [138, 73, 83, 132, 94], rows, 22)
    p.para(
        561,
        "At AB5YO the mean angles were just 0.56° apart. None of the three held groups reached half its scheduled files. We cannot count this as confirmation. The protected column allows a complex change in each fitted line of 1% of the primary magnitude, keeping frequencies and selection fixed.",
        bottom=614,
    )
    p.link(
        635,
        "Change the fit window and inspect the signed measurements for all 75 files.",
        LAB + "#receiver",
    )
    p.box(
        660,
        "What if every missing sign favored the other receiver?",
        "The two 40 m schedules at AB5YO and N6RFM still differ by at least 29.77 percentage points in the fraction below the axis. At 1% assumed error the gap is at least 9.78 points. At 3% it can vanish.",
    )


def gain(p):
    p.start(
        "05   /   After reveal",
        "What can a receiver add?",
        "Take two ideal chirps. Let one gain multiply the pair. The answer depends on which gain changes are allowed and which measurements the model must explain.",
    )
    p.section(173, "Three different error budgets")
    p.para(
        195,
        "The tests below use different quantities. The first two use 576 selected sweeps with visible outer lines. The last one uses all 1,019 strong pairs, including those with weak or missing outer lines.",
        bottom=232,
    )
    models = load("gain")["series"]
    compatible = sum(r["summary"]["5000"]["compatible"] for r in models.values())
    exclude = sum(g["summary"]["frequency_rate"]["5"] for g in load("envelope")["series"].values())
    p.grid(
        265,
        [226, 90, 102, 102],
        [
            ("Test and relative allowance", "Fit shown", "Excluded", "Open"),
            ("Sinusoidal gain, four lines at 5%", compatible, 576 - compatible, 0),
            ("Complex correlations at 5%", "—", exclude, 576 - exclude),
            (
                "Real voltage at 10%",
                0,
                NATIVE["strong_excluded"],
                NATIVE["strong"] - NATIVE["strong_excluded"],
            ),
        ],
        24,
    )
    p.note(
        369,
        "A dash means that the lower-bound method cannot demonstrate a fit. The last two tests allow the pair to move by 0.25 Hz per component at the sweep centre and the slopes to change by 1 Hz per second.",
        405,
    )
    p.section(433, "A sign test on real voltage")
    p.para(
        455,
        "At one sample let x be the measured voltage and v the model voltage before applying gain. If they share a sign, gain x/v fits exactly. If they disagree, zero gain gives the closest possible value. The squared residual must then be at least x squared. Summing these costs gives a lower limit on the error.",
        bottom=508,
    )
    p.para(
        536,
        "The solver covers every direction of four real amplitude coordinates by subdividing eight cube faces. It counts a mismatch only if the sign is forced across the entire box and both allowed chirp ranges. A stopped search remains open. Each exclusion requires the full cover.",
        bottom=594,
    )
    p.link(
        616,
        "Review the voltage inequalities, integer rounding margins and all 1,019 decisions.",
        NOTES + "docs/voltage.md",
    )
    p.link(
        635,
        "See why a fast real gain alone can violate the complex correlation budget.",
        NOTES + "docs/envelope.md",
    )
    p.box(
        660,
        "Several effects can explain a waveform mismatch",
        "Dispersion, noise and a different frequency pair can all force a mismatch. The 982 exclusions are conditional signal measurements from one eclipse. The test cannot locate the source of the difference.",
    )


def controls(p):
    p.start(
        "06   /   Controlled experiment",
        "Change the phase. Keep the power.",
        "Construct two delayed copies of the archived transmit waveform. An all-pass filter preserves magnitude at every frequency while changing the alignment of those components.",
    )
    cases = load("dispersion")["scenarios"]
    p.section(171, "How often did the two-wave input fail the voltage test?")
    p.text(X, 194, "Number excluded out of 40 constructed sweeps per filter setting", 10, REG, GRAY)
    start = X + 128
    end = R - 29
    for n in (0, 10, 20, 30, 40):
        x = start + (end - start) * n / 40
        p.line(x, 221, x, 404, MUTED)
        p.text(x, 215, n, 8.6, REG, GRAY, "middle")
    for i, (k, name) in enumerate(
        (
            ("1", "One section"),
            ("2", "Two sections"),
            ("4", "Four sections"),
            ("8", "Eight sections"),
            ("restored", "Four, then inverse"),
        )
    ):
        y = 239 + 38 * i
        p.text(X, y + 4, name, 10, REG, INK)
        for j, a in enumerate(("0.54", "0.8")):
            cnt = sum(s[a + "/" + k]["status"] == "excluded" for s in cases.values())
            w = cnt * (end - start) / 40
            h = y - 11 + j * 12
            p.rect(start, h, max(0.9, w), 9, (TEAL, ORANGE)[j])
            p.text(start + w + 5, h + 8, cnt, 8.6, BOLD, (TEAL, ORANGE)[j])
    p.text(X, 427, "Pole 0.54", 9.8, BOLD, TEAL)
    p.text(X + 77, 427, "Pole 0.80", 9.8, BOLD, ORANGE)
    p.note(
        449,
        "The pole sets the phase response of one digital filter section. Each scenario starts from the same ten sweeps with four delays. The procedure refits timing and peaks, using a separate padded quantization for the inverse.",
        481,
    )
    p.section(506, "Hold the samples and the analysis rule fixed")
    size = NATIVE["controlled_transitions"]
    p.para(
        529,
        f"Freeze the crop and the two frequencies. Quantize the filtered recording once. Use this same recording for both scoring and the offline inverse. All {size} four-section trials switch from a feasible baseline to exclusion and back to a feasible fit. Corrected samples differ from the baseline by at most one digitizer count.",
        bottom=594,
    )
    p.link(
        615,
        "Open the fixed-sample comparison. The original archive supplies the input waveform.",
        NOTES + "evidence/pcm-pair.json",
    )
    p.link(
        634,
        "Inspect the filter implementation and the original timing search.",
        NOTES + "experiments/dispersion.py",
    )
    p.box(
        660,
        "The useful next observation is a phase reference",
        "A receiver can preserve a plausible delay yet change the waveform. Measure two aligned channels on a shared input, record the gain and filter settings, then swap the channels and repeat.",
    )


def calibration(p):
    p.start(
        "07   /   Experimental design",
        "Six frequencies can match nineteen",
        "Distinguish nine digital responses with unknown common phase and delay. A missing frequency is known to the observer. Each surviving phase may have a bounded error.",
    )
    p.section(172, "Smallest layouts attaining the full grid’s error limit")
    grid = CERT["grid_hz"]

    def xpos(v):
        return X + 96 + (v - 500) * (WIDTH - 126) / 2250

    for v in grid[::3]:
        p.text(xpos(v), 200, v, 8.5, REG, GRAY, "middle")
    for i in range(3):
        case = CERT["certificates"][str(i)]
        y = 225 + i * 47
        p.text(X, y + 3, ["No loss", "One loss", "Two losses"][i], 10, BOLD)
        p.line(xpos(500), y, xpos(2750), y, MUTED)
        for f in grid:
            selected = f in case["chosen_hz"]
            p.dot(xpos(f), y, 4.1 if selected else 1.9, TEAL if selected else FAINT)
        p.text(xpos(500), y + 18, ", ".join(map(str, case["chosen_hz"])) + " Hz", 8.7, REG, GRAY)
        radius = case["radius_lower_units"] / CERT["units_per_radian"]
        p.text(R - 5, y + 18, fmt(math.degrees(radius), 5) + "°", 9.5, BOLD, TEAL, "right")
    p.note(
        363,
        "Green marks show one optimal layout on the 125 Hz grid. Limits are rounded. Exact recovery needs a strict inequality. The instrument abstains on numerical ties within one trillionth of a radian.",
        401,
    )
    p.section(421, "The limiting case for one missing frequency")
    p.para(
        445,
        "Remove 2750 Hz. Compare the single-section filters with poles 0.54 and 0.80. Use the three phases at 625, 1500 and 2625 Hz. Their integer weights sum to zero. Their frequency-weighted sum also vanishes, so the combination cancels constant phase and delay even when angles wrap.",
        bottom=500,
    )
    p.rect(X, 514, WIDTH, 35, SEA)
    p.text(X + 16, 536, "9 × phase(625)  −  16 × phase(1500)  +  7 × phase(2625)", 11.5, REG, TEAL)
    p.para(
        574,
        "Weighted triples separate every model pair below the limit. At equality, align two phase curves by an allowed straight line. Their midpoint can come from either model across the entire surviving grid. The checker also constructs stricter ambiguities for all 11,628 five-bin layouts.",
        bottom=626,
    )
    p.link(
        640,
        "Remove frequencies and move the error allowance across the boundary.",
        LAB + "#calibrate",
    )
    p.box(
        660,
        "Scope of the proof",
        "The nine responses are flat or use one, two, four or eight all-pass sections at the stated poles. The result is exact for this finite problem. An unknown analog receiver may lie outside the family.",
    )


def provenance(p):
    p.start(
        "08   /   Verification",
        "Reproduce the result or challenge it",
        "We knew the event and the published findings. Two public records fixed predictions before scoring. No independent custodian controlled our access to the archive.",
    )
    p.section(173, "What was hidden at each stage")
    for i, (name, msg) in enumerate(
        [
            (
                "predictions-011",
                "49 AB5YO development files and two references were available. The 110 additional radio files and Austin table had yet to be acquired.",
            ),
            (
                "predictions-011a",
                "The complete radio files were on disk. Early decisions and a signed phase prediction were sealed before analyzing the later sweeps.",
            ),
            (
                "methods-011b",
                "File 87 exceeded 120 seconds. After processing 86 files, the run stopped before writing results or acquiring Austin. Both end crops were tested.",
            ),
        ]
    ):
        y = 205 + i * 58
        p.text(X, y, name, 10, BOLD, BLUE, href=URL + "/tree/" + name)
        p.para(y, msg, x=X + 120, width=WIDTH - 120, size=10.1, leading=13.6, bottom=y + 29)
        p.line(X, y + 40, R, y + 40)
    p.note(
        374,
        "The 121.371 s file stayed scheduled with no sweep label. Neither crop changed a verdict. Replaying all 159 decisions on recordings cut at the stored boundary reproduced every prediction and abstention.",
        406,
    )
    p.section(428, "Run from a source checkout")
    p.rect(X, 443, WIDTH, 81, ICE)
    for i, cmd in enumerate(
        [
            "python -I -S experiments/phase_certificate.py",
            "python -I -S experiments/echo_verify.py",
            "python -m experiments.reproduce --part echo",
            "python -m experiments.reproduce --part voltage",
        ]
    ):
        p.text(X + 10, 461 + 16 * i, cmd, 10, MONO)
    p.para(
        549,
        "The first two checks use only Python’s standard library. For waveform checks install the project and research dependencies. The stereo exercise uses the archived reference with nine simulated responses. All 405 combinations of response, layout and allowed losses were identified.",
        bottom=601,
    )
    p.section(625, "Sources and companion material")
    for i, (s, addr) in enumerate(
        [
            (
                "Cerwin and colleagues (2026). Original eclipse experiment and competing physical mechanisms.",
                "https://doi.org/10.3389/fspas.2026.1723511",
            ),
            (
                "HamSCI archive. WA5FRF, AB5YO, N5DUP, N6RFM and the Austin AU930 ionosonde.",
                "https://doi.org/10.5281/zenodo.17326808",
            ),
            (
                "Phase measurements, missing signs and assumptions behind the receiver tests.",
                NOTES + "docs/phase-selection.md",
            ),
            (
                "Minimum calibration layouts. Proof, numerical caveat and source for the finite verification.",
                NOTES + "docs/calibration.md",
            ),
            (
                "Two-channel exercise, digital reference and requirements for a physical calibration.",
                NOTES + "docs/calibration-bench.md",
            ),
        ]
    ):
        p.link(649 + 17 * i, s, addr)


def build(path):
    if path.exists():
        raise FileExistsError(path)
    p = Study(path)
    for page in (overview, results, heights, phases, gain, controls, calibration, provenance):
        page(p)
    p.c.save()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    build(cli.parse_args().out)
