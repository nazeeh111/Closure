"""Typeset the comparison of SuperDARN radar fields from the published evidence.

Run from a release checkout with python -m paper.transfer <new-output.pdf>.
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

from reportlab.lib.colors import HexColor

from paper.report import (
    BLUE,
    BOLD,
    GRAY,
    GRID,
    ICE,
    INK,
    MONO,
    REG,
    ROOT,
    SITE,
    URL,
    WIDTH,
    H,
    Paper,
    R,
    X,
    load,
)

TEAL, RUST, LIGHT = "#007061", "#a94f13", "#e4e9ef"
COLORS = (BLUE, RUST, TEAL)
CASES = ("fhe-fhw", "cve-cvw", "bks-wal")
NAMES = {"fhe-fhw": "Fort Hays", "cve-cvw": "Christmas Valley", "bks-wal": "Virginia"}
RELEASE = URL + "/blob/v0.2.0/"
REGIONS = load("radar-scores")["scores"]
CHECK = load("radar-check")
OREGON = load("oregon-scores")
LOSS = load("selection")
EXAMPLES = load("witnesses")


def stats(pair, lag=0):
    if pair == "cve-cvw":
        return OREGON[str(lag)]["summary"]
    key = f"{pair}/{lag}/0.10"
    return {**REGIONS[key]["summary"], "mode_power": CHECK[key]["summary"]["power_on_mode_pairs"]}


def percent(x, places=1):
    return f"{100 * x:.{places}f}%"


def points(x):
    return f"{100 * x:+.2f}"


def floor_points(x):
    return f"{(x // 100) / 100:+.2f}"


def read_examples():
    def rows(name):
        with (ROOT / f"evidence/oregon-{name}.csv").open() as f:
            return {
                q["utc"]: [
                    float(q[k])
                    for k in ("spectrum_per_cell", "period_min", "bearing_deg", "fraction")
                ]
                for q in csv.DictReader(f)
                if q["period_min"]
            }

    a, b = rows("issued"), rows("observed")
    dates = ("2011-11-17T20:00:00Z", "2011-11-20T20:00:00Z")
    obs = [(a[t], b[t]) for t in dates]

    def cos(i, j):
        return math.cos(math.radians(obs[i][0][2] - obs[j][1][2]))

    gain = (cos(0, 0) + cos(1, 1) - cos(0, 1) - cos(1, 0)) / 2
    if not all(abs(x[3] - y[3]) <= 0.1 and x[0] < y[0] for x, y in zip(*obs, strict=True)):
        raise ValueError("example does not demonstrate activity transfer")
    if gain >= 0 or not obs[0][0][1] > obs[1][0][1] or not obs[0][1][1] < obs[1][1][1]:
        raise ValueError("example no longer illustrates disagreement")
    return obs, gain


class Note(Paper):
    def __init__(self, path):
        super().__init__(path)
        self.c.setTitle("Closure | What do two radars agree on?")
        self.c.setSubject(
            "Activity, period, bearing and missing observations in three SuperDARN comparisons"
        )

    def start(self, sec, title, deck):
        if self.p:
            self.c.showPage()
        self.p += 1
        self.c.bookmarkPage(str(self.p))
        self.c.addOutlineEntry(title, str(self.p))
        self.text(X, 38, "Closure", 15, BOLD, BLUE, href=URL)
        self.text(X + 72, 38, "RADAR STUDY    /    0.2.0", 8.6, BOLD, GRAY)
        self.text(R, 38, sec.upper(), 8.8, BOLD, INK, "right")
        self.line(X, 50, R, 50, INK, 0.9)
        self.text(X, 88, title, 24.8, BOLD, w=WIDTH)
        self.para(115, deck, size=12.0, color=GRAY, leading=16, bottom=148)
        self.line(X, 745, R, 745)
        self.text(
            X, 762, "Closure contributors   /   SuperDARN observations", 8.8, REG, GRAY, href=URL
        )
        self.text(R - 95, 762, "28 DEC 2026", 8.2, BOLD, GRAY, "right")
        self.text(R, 762, f"{self.p:02}   /   07", 9.2, BOLD, INK, "right")

    def symbol(self, x, y, j):
        col = COLORS[j]
        if j == 0:
            self.dot(x, y, 3.6, col)
        elif j == 1:
            self.rect(x - 3.1, y - 3.1, 6.2, 6.2, col)
        else:
            p = self.c.beginPath()
            p.moveTo(x, H - y + 4)
            p.lineTo(x + 4, H - y - 3)
            p.lineTo(x - 4, H - y - 3)
            p.close()
            self.c.setFillColor(HexColor(col))
            self.c.drawPath(p, fill=1, stroke=0)

    def legend(self, y):
        for j, (dx, s) in enumerate(
            [(4, "Activity order"), (145, "Period order"), (285, "Direction assignment")]
        ):
            self.symbol(X + dx, y - 3, j)
            self.text(X + dx + 10, y, s, 10.2, REG, INK)

    def code(self, y, lines):
        self.rect(X, y - 15, WIDTH, 13 * len(lines) + 10, ICE)
        for i, line in enumerate(lines):
            self.text(X + 9, y + i * 13, line, 9.0, MONO, INK, w=WIDTH - 18)

    def caption(self, y, txt):
        self.para(y, txt, size=9.1, leading=12.3, color=GRAY)


def overview(p):
    p.start(
        "01   /   Finding",
        "What do two radars agree on?",
        "At two facilities, the radars often agreed on which day had stronger fluctuations. We found far less agreement on the period and direction of the leading wave.",
    )
    p.text(X, 169, "SAME TWO DATES, SAME FOUR RECORDINGS", 9.3, BOLD, BLUE)
    p.legend(193)

    def xp(q):
        return X + 155 + (q - 0.4) / 0.4 * 306

    for q in (0.4, 0.5, 0.6, 0.7, 0.8):
        x = xp(q)
        p.line(
            x,
            219,
            x,
            410,
            GRAY if q == 0.5 else LIGHT,
            0.85 if q == 0.5 else 0.55,
            [3, 2] if q == 0.5 else None,
        )
        p.text(x, 214, percent(q, 0), 8.7, REG, GRAY, "middle")
    for i, pair in enumerate(CASES):
        r = stats(pair)
        y = 247 + i * 67
        p.text(X, y - 3, NAMES[pair], 12, BOLD)
        p.text(
            X,
            y + 13,
            f"{r['eligible_mode_pairs']:,} pairs, {r['mode_winters']} winters",
            9.2,
            REG,
            GRAY,
        )
        for j, k in enumerate(["mode_power", "period_concordance", "direction_concordance"]):
            h = y + 14 * (j - 1)
            p.line(xp(0.5), h, xp(r[k]), h, COLORS[j], 1.35)
            p.symbol(xp(r[k]), h, j)
            p.text(R, h + 3, percent(r[k], 2), 9.4, REG, COLORS[j], "right")
        if i < 2:
            p.line(X, y + 33, R, y + 33, LIGHT)
    p.caption(
        429,
        "Each score is the mean of the eligible winter scores. Ties earn half. Groups often reuse dates. The vertical reference at 50% represents equal credit for an order and its reverse.",
    )
    p.section(479, "What was predicted?")
    p.para(
        501,
        "We compared the same UTC hours on two dates, within one month and with similar radar coverage on each instrument. One radar predicted the ordering at another. Only pairs with a reported leading wave on both dates at both radars enter the figure. The activity and period tests order the dates. The direction test asks which pairing of bearings fits better.",
        bottom=559,
    )
    p.section(590, "What changed at the second facility?")
    p.para(
        612,
        "We saw the contrast first at Fort Hays and specified the replication criteria before acquiring the Oregon files. At Christmas Valley, activity scored higher than either wave measure in all nine eligible winters. Virginia provided an important exception. There, activity and period order scored almost identically.",
        bottom=665,
    )
    p.para(
        689,
        "High-frequency radio waves bend in the ionosphere. Their ground echoes change with ionization, viewing geometry and hardware. A shared signal alone cannot identify one traveling disturbance.",
        size=10.2,
        leading=13.2,
        color=GRAY,
        bottom=722,
    )
    p.text(
        X,
        731,
        "Explore individual comparisons in the field lab",
        9.6,
        REG,
        BLUE,
        href=SITE + "lab.html#radar",
    )


def compass(p, x, y, angles):
    radius = 50
    c = p.c
    for s in (1.0, 0.60):
        c.setStrokeColor(HexColor("#abb9c9" if s == 1 else LIGHT))
        c.setLineWidth(0.65)
        c.circle(x, H - y, radius * s, fill=0, stroke=1)
    for k, (dx, dy) in enumerate([(0, -1), (1, 0), (0, 1), (-1, 0)]):
        p.line(x, y, x + dx * radius, y + dy * radius, LIGHT)
        p.text(x + dx * 61, y + dy * 61 + 3, "NESW"[k], 8.5, BOLD, GRAY, "middle")
    for length, angle, col in zip((47, 37), angles, (BLUE, RUST), strict=True):
        u, v = math.sin(math.radians(angle)), -math.cos(math.radians(angle))
        tip = (x + u * length, y + v * length)
        p.line(x, y, *tip, col, 1.95)
        for side in [-1, 1]:
            p.line(*tip, tip[0] - u * 7 + side * v * 3.6, tip[1] - v * 7 - side * u * 3.6, col, 1.8)
    p.dot(x, y, 2.7, INK)


def example(p):
    rows, gain = read_examples()
    p.start(
        "02   /   An example",
        "Two dates in Christmas Valley",
        "The east and west radars both saw more activity on November 20. They disagreed on which date had the longer period. Swapping the dates brought their bearings closer.",
    )
    p.text(X, 169, "OREGON    /    NOVEMBER 2011    /    20:00-22:00 UTC", 9.2, BOLD, BLUE)
    for j, (label, color) in enumerate((("East radar", BLUE), ("West radar", RUST))):
        x = X + 337 + j * 94
        p.line(x, 166, x + 13, 166, color, 1.9)
        p.text(x + 18, 169, label, 9.1, REG, GRAY)
    for i, (a, b) in enumerate(rows):
        x = X + 128 + i * 264
        p.text(x, 200, "November " + str(17 + i * 3), 12.6, BOLD, INK, "middle")
        compass(p, x, 280, [a[2], b[2]])
    p.line(X + 260, 189, X + 260, 346)
    p.caption(
        364,
        "Arrows show reported propagation bearings clockwise from geographic north. Length separates the two instruments visually. It does not encode speed or signal strength.",
    )
    data = [("Observation", "Activity", "Period, min", "Bearing", "Coverage")]
    for i, obs in enumerate(rows):
        for name, r in zip(["East", "West"], obs, strict=True):
            data.append(
                (
                    f"Nov {17 + i * 3}    {name}",
                    f"{r[0]:.5f}",
                    f"{r[1]:.2f}",
                    f"{r[2]:.1f}°",
                    percent(r[3]),
                )
            )
    p.table(
        409,
        [
            (X, 117, "left"),
            (X + 204, 75, "right"),
            (X + 315, 75, "right"),
            (X + 421, 65, "right"),
            (R, 75, "right"),
        ],
        data,
        22,
    )
    p.section(544, "Why a directional miss?")
    p.para(
        566,
        "For each date, take the cosine of the bearing difference. It is one for identical headings and minus one for opposite headings. Compare the mean for the actual dates with the mean after exchanging the two west observations. The actual mean minus the swapped mean is "
        + f"{gain:.3f}. The negative value gives a miss. A constant bearing at either radar always gives a tie.",
        bottom=625,
    )
    p.para(
        652,
        "Activity is the integrated filtered spectrum divided by the observed cell count, in archive units. Coverage is the fraction of cells observed. A period is the time for one cycle of the leading reported mode.",
        size=10.1,
        leading=13.5,
        bottom=694,
    )
    p.caption(
        711,
        "This example was selected after scoring to illustrate one activity match and two wave-specific misses. All eligible comparisons, including those with the opposite pattern, are available in the lab.",
    )


def replication(p):
    p.start(
        "03   /   Replication",
        "The Oregon test",
        "The activity advantage held across nine eligible winters on the same measurements. The first winter, starting in 2010, had only ten usable pairs. It was excluded from the wave score.",
    )
    p.legend(173)
    left, right = X + 32, R - 8
    top, bot = 197, 382

    def dotx(i):
        return left + (right - left) * (i + 0.5) / 10

    def doty(q):
        return bot - (bot - top) * (q - 0.3) / 0.5

    p.rect(left, top, (right - left) / 10, bot - top, ICE)
    for j in range(3, 9):
        a = j / 10
        y = doty(a)
        p.line(left, y, right, y, GRAY if j == 5 else LIGHT, 0.75, [3, 2] if j == 5 else None)
        p.text(left - 8, y + 3, percent(a, 0), 8.9, REG, GRAY, "right")
    for i, (year, row) in enumerate(OREGON["0"]["seasons"].items()):
        x = dotx(i)
        p.text(x, 399, year, 9.1, REG, INK, "middle")
        p.text(x, 415, row["mode_pairs"], 8.6, REG, GRAY, "middle")
        if row["mode_pairs"] < 20 or row["mode_days"] < 8:
            p.text(x, 267, "Too few", 8.9, REG, GRAY, "middle")
            p.text(x, 279, "pairs", 8.9, REG, GRAY, "middle")
            continue
        for j, k in enumerate(["mode_power", "period_concordance", "direction_concordance"]):
            y = doty(row[k])
            p.symbol(x + (j - 1) * 5, y, j)
    p.text(X, 415, "Pairs", 8.6, REG, GRAY)
    p.caption(
        436,
        "Years denote November starts. Each season runs through April of the following year. Within a winter, all three scores use exactly the number of date pairs printed below its start year.",
    )
    p.section(484, "Two tests were specified in advance")
    p.para(
        506,
        "Across all accepted activity comparisons, the east radar scored 71.49% against the strongest rival at 58.10%. The test required at least 55%, a three-point advantage and a score above half in at least two thirds of eligible winters. It cleared half in all ten.",
        bottom=555,
    )
    p.para(
        569,
        "On the wave subset the minimum activity score was set to 65%, with at least ten points over the higher wave score. A strict advantage over both was required in at least two thirds of eligible winters. The observed margin was 15.86 points. Both tests passed.",
        bottom=617,
    )
    p.section(647, "Changing the source")
    p.para(
        669,
        "On 10,076 comparisons with the same target dates and both predictors available, the local east radar scored 71.54%. A distant source at Fort Hays scored 56.80%. Local equipment, pointing, propagation and geography changed together, so this comparison cannot isolate distance.",
        bottom=725,
    )


def horizons(p):
    p.start(
        "04   /   Time and coverage",
        "What survives a delay?",
        "A two-hour gap separates the end of the earlier source window from the start of the later target window. The two sets of eligible dates can differ.",
    )
    p.text(X, 170, "UTC WINDOW STARTS    /    ONE EXAMPLE", 9.1, BOLD, BLUE)
    x0 = X + 113
    for j in range(7):
        x = x0 + j * 63
        p.text(x, 193, f"{14 + j:02}", 9.1, REG, GRAY, "middle")
        p.line(x, 201, x, 264, LIGHT)
    for k, (s, j, l, col) in enumerate(
        [("Source", 0, 2, BLUE), ("Same start", 0, 2, TEAL), ("Later target", 4, 6, RUST)]
    ):
        y = 211 + k * 22
        p.text(X, y + 3, s, 9.5, REG)
        p.rect(x0 + j * 63, y - 5, (l - j) * 63, 10, col)
    p.line(x0 + 2 * 63, 255, x0 + 4 * 63, 255, GRAY, 0.8, [4, 3])
    p.text(x0 + 3 * 63, 246, "2 h gap", 8.6, REG, GRAY, "middle")
    p.section(302, "Activity on all eligible comparisons")
    rows = [("Location", "Start", "Pairs", "Activity", "Control", "Gain", "Rule")]
    for pair in CASES:
        for lag in (0, 4):
            r = stats(pair, lag)
            rows.append(
                (
                    NAMES[pair] if not lag else "",
                    "Same" if not lag else "+4 h",
                    f"{r['eligible_pairs']:,}",
                    percent(r["concordance"], 2),
                    percent(r["control"], 2),
                    points(r["concordance"] - r["control"]),
                    "Pass" if r["criterion"] else "Miss",
                )
            )
    p.table(
        337,
        [
            (X, 102, "left"),
            (X + 121, 45, "left"),
            (X + 231, 52, "right"),
            (X + 308, 58, "right"),
            (X + 386, 61, "right"),
            (X + 460, 55, "right"),
            (R, 45, "right"),
        ],
        rows,
        21,
    )
    p.caption(
        500,
        "Gain in percentage points. At least 100 comparisons across 30 dates per winter and six eligible winters were required. Only Virginia missed the later-window rule, by less than 0.15 points on the gain threshold.",
    )
    p.section(553, "A different sample changes the answer")
    p.para(
        575,
        "On Oregon's later wave subset, 694 comparisons remained across six winters. Activity scored 52.38%, period order 51.28% and direction assignment 50.19%. The earlier activity advantage on the more specific sample did not persist here. We treated this as a descriptive check.",
        bottom=628,
    )
    p.para(
        649,
        "The registered controls were coverage, mean echo level, distance from half coverage and a quadratic fit to earlier source dates using coverage and mean level. Each could reverse sign with hindsight. In Oregon a separate echo variability test scored 52.63% at equal starts.",
        bottom=695,
    )
    p.caption(
        718,
        "The later test orders two dates using derived records. Processing may use context outside nominal windows. Neither real-time availability nor a forecast of the next crest follows from this result.",
    )


def bounds(p):
    p.start(
        "05   /   Missing data",
        "Can a gap change the winner?",
        "Yes in Oregon and Virginia under a broad hypothetical repair model. At Fort Hays, activity stays ahead by at least 12.82 points, even under unfavorable target outcomes.",
    )
    p.text(X, 172, "GAIN OVER THE BEST RIVAL    /    PERCENTAGE POINTS", 9.2, BOLD, BLUE)

    def px(v):
        return X + 126 + (v + 0.2) * 700

    for t in (-0.2, -0.1, 0, 0.1, 0.2, 0.3):
        x = px(t)
        p.line(x, 200, x, 377, GRAY if t == 0 else LIGHT, 0.8)
        p.text(x, 195, f"{100 * t:+.0f}" if t else "0", 8.9, REG, GRAY, "middle")
    for j, k in enumerate(CASES):
        y = 231 + 57 * j
        cur = stats(k)
        a = LOSS[k]["shared_floor_ppm"] / 1e6
        u, v = (EXAMPLES[k][o]["gain"] for o in ("low", "high"))
        z = cur["concordance"] - cur["control"]
        p.text(X, y + 3, NAMES[k], 10.0, BOLD)
        p.line(px(a), y, px(v), y, GRID, 2)
        p.line(px(a), y - 7, px(a), y + 7, INK, 1.5)
        p.symbol(px(u), y, 1)
        p.symbol(px(v), y, 2)
        p.symbol(px(z), y, 0)
        p.text(px(z), y - 11, points(z), 9.4, BOLD, BLUE, "middle")
        p.text(px(a), y + 20, floor_points(LOSS[k]["shared_floor_ppm"]), 9.1, REG, INK, "middle")
    for j, (pos, txt) in enumerate(
        [(X + 6, "Observed"), (X + 115, "Low example"), (X + 241, "High example")]
    ):
        p.symbol(pos, 396, j)
        p.text(pos + 10, 399, txt, 9.4, REG)
    p.line(X + 393, 390, X + 393, 402, INK, 1.6)
    p.text(X + 403, 399, "Lower bound", 9.4, REG)
    p.caption(
        425,
        "Each line connects a lower bound to one feasible example. The line is not a confidence interval. All hypothetical examples preserve every accepted target measurement.",
    )
    p.section(483, "Constructing an explicit reversal")
    p.para(
        505,
        "For each missing target with a usable source we borrowed coverage and activity together from an accepted record of the same target at the same UTC hour. Donors could be reused. We changed one donor at a time to favor either activity or mean echo level, then checked both outcomes against every registered control.",
        bottom=562,
    )
    p.para(
        591,
        "In Oregon 908 unavailable windows were assigned hypothetical values. The two resulting gains were -2.08 and +20.59 points. The lower bound and the adverse example bracket the smallest possible gain between -2.72 and -2.08 points in this mathematical model.",
        bottom=642,
    )
    p.para(
        669,
        "The borrowed observations may be physically impossible on the missing day. The bounds concern the observed source windows and eligible winters only. We left the original data and registered verdicts unchanged.",
        size=10.2,
        leading=14,
        bottom=714,
    )
    p.text(
        X,
        732,
        "Inspect every donor assignment",
        9.5,
        REG,
        BLUE,
        href=RELEASE + "evidence/hypothetical-donors.csv",
    )


def proof(p):
    p.start(
        "06   /   Derivation",
        "One value for each missing window",
        "One missing observation can appear in many date pairs. Any proposed measurement must have a consistent rank and coverage in all its comparisons with known observations.",
    )
    p.section(178, "The score difference")
    p.para(
        201,
        "Use -1, 0 or +1 for each predicted order. Let a be the activity order, b the rival order and s the measured order. A tie gets half a point. The difference between their two scores is (a - b)s / 2. Agreement adds zero to the gain numerator. Including that pair can still dilute the average.",
        bottom=252,
    )
    p.section(279, "A finite search")
    p.para(
        302,
        "For a missing target, a comparison enters only if its coverage is within 0.10 of the observed neighbor. Within 0 to 100% coverage the set changes only at interval boundaries. For each possible set, try each possible rank among the known values, including ties. Retain the least doubled gain for each number of admitted pairs. Also allow the measurement to stay missing.",
        bottom=367,
    )
    p.para(
        390,
        "Let D be the sum of the observed doubled gains and N the observed count. To check a proposed lower bound t, subtract twice t times the final count from the final doubled gain. The denominator is positive. We need the smallest possible difference to be nonnegative.",
        bottom=444,
    )
    p.code(
        476,
        [
            "observed contribution      D - 2tN",
            "each missing group         min over k of [L(k) - 2tk]",
            "each two-missing pair      min of 0 and [-abs(a - b) - 2t]",
        ],
    )
    p.para(
        542,
        "Here L(k) is the least doubled gain for k admissions in one group. Add the contributions. The minimum decreases as t increases, so integer bisection finds a safe lower bound to a millionth. Compute each rival and sign separately, average over eligible winters, then take the smallest bound. Two-missing pairs are allowed independent assignments, making the result conservative.",
        size=10.2,
        leading=14,
        bottom=611,
    )
    p.section(639, "What counts as recoverable?")
    p.para(
        660,
        "In Oregon, 650 of 908 gaps corresponded to a day-night boundary rejection. Permanently excluding those windows raises the gain floor to +9.23 points. That changes the population. It does not rescue the original prediction of a positive lower bound over every gap, which failed.",
        bottom=712,
    )
    p.text(
        X,
        731,
        "Read the full derivation and independent checks",
        9.5,
        REG,
        BLUE,
        href=RELEASE + "docs/gaps.md",
    )


def record(p):
    p.start(
        "07   /   Research record",
        "How to test the result",
        "The public commits establish the order of recorded methods and predictions. The local readbacks document our procedure. Neither proves exclusive access to public data.",
    )
    p.section(172, "A verifiable sequence")
    marks = [
        (
            "17891dc",
            "Seven",
            "Issued two radar comparisons before 20 held files.",
            "predictions-007",
        ),
        ("16dc70d", "Eight", "Fixed Oregon tests before either radar.", "methods-008"),
        (
            "28e566a",
            "Amendment",
            "Marked absent starts after the east import failed.",
            "methods-008a",
        ),
        ("94bea19", "Issue", "Published east values before the west files.", "predictions-008"),
    ]
    for i, (rev, name, desc, tag) in enumerate(marks):
        y = 197 + 21 * i
        p.text(X, y, rev, 9.6, MONO, BLUE, href=URL + "/tree/" + tag)
        p.text(X + 67, y, name, 9.4, BOLD, w=77)
        p.text(X + 153, y, desc, 9.5, REG, w=364)
        p.line(X, y + 7, R, y + 7)
    p.para(
        288,
        "Christmas Valley East had no 14 UTC row on 121 dates per winter. The first implementation stopped without a prediction. The amendment marks absent starts. We verified the east prediction record online before fetching the west measurements.",
        size=9.5,
        leading=12.7,
        bottom=329,
    )
    p.code(
        343,
        [
            "python -m experiments.reproduce --part radar",
            "python -m experiments.reproduce --part oregon",
            "python -m experiments.reproduce --offline --part gaps",
        ],
    )
    p.para(
        409,
        "Run inside the source checkout. The first two commands need 60 original files. The third uses released tables. Activity comparisons on the four-mode subset were exploratory in Kansas and Virginia. The Oregon rules were fixed before acquiring either beam. The shared-value bound and donor examples came later.",
        size=9.4,
        leading=12.6,
        bottom=451,
    )
    p.section(475, "Sources and credits")
    p.text(
        X,
        496,
        "Frissell (2026). SuperDARN MSTID Index, North American sector, 2010-2022. v1.0.0.",
        9.6,
        REG,
        INK,
    )
    p.text(
        X,
        511,
        "doi.org/10.5281/zenodo.22697960",
        9.3,
        REG,
        BLUE,
        href="https://doi.org/10.5281/zenodo.22697960",
    )
    p.text(
        X + 180,
        511,
        "CC BY 4.0. Rows selected, rounded and compared.",
        9.2,
        REG,
        BLUE,
        href="https://creativecommons.org/licenses/by/4.0/",
    )
    p.text(
        X,
        530,
        "Frissell et al. (2016). North American radar observations of traveling ionospheric disturbances.",
        9.4,
    )
    p.text(
        X,
        545,
        "doi.org/10.1002/2015JA022168",
        9.3,
        REG,
        BLUE,
        href="https://doi.org/10.1002/2015JA022168",
    )
    p.text(
        X + 180,
        545,
        "DARNtids analysis toolkit",
        9.3,
        REG,
        BLUE,
        href="https://github.com/w2naf-academia/DARNtids",
    )
    body = " ".join(
        line[2:] for line in (ROOT / "NOTICE.md").read_text().splitlines() if line.startswith("> ")
    )
    if not body.startswith("The authors acknowledge") or "AGS-2426201" not in body:
        raise ValueError("check radar funding statement")
    p.line(X, 560, R, 560)
    p.para(578, body, size=8.9, leading=11.8, color=GRAY, bottom=730)


def build(path):
    if path.exists():
        raise FileExistsError(path)
    p = Note(path)
    for f in (overview, example, replication, horizons, bounds, proof, record):
        f(p)
    p.c.save()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    build(cli.parse_args().out)
