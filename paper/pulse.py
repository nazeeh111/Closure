"""Build the pulse and travel-time study from released summaries and minute traces."""

from __future__ import annotations

import argparse
import csv
import math
from decimal import ROUND_HALF_UP, Decimal
from itertools import pairwise, product
from pathlib import Path
from statistics import median

from paper.report import (
    BLUE,
    BOLD,
    GRAY,
    ICE,
    INK,
    MONO,
    REG,
    ROOT,
    SITE,
    SKY,
    URL,
    WIDTH,
    Paper,
    R,
    X,
    load,
)

RUST = "#ab4e10"
TEAL = "#056f60"
TINT = "#e1f3ed"
FAINT = "#94a5b9"
PAPER = URL + "/blob/v0.3.0/"
PULSE = SITE + "pulse.html"
SCORES = load("flash-scores")
LABELS = SCORES["labels"]["925"]
RINGS = load("circles")
START = load("launch")


def hm(minute):
    return f"{minute // 60:02d}:{minute % 60:02d}" if minute is not None else "Unknown"


def label(x, places=2):
    if x is None:
        return "—"
    digits = Decimal(str(x)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return f"{digits:.{places}f}".replace("-", "−")


class Note(Paper):
    def __init__(self, path):
        super().__init__(path)
        self.c.setTitle("Closure | Can one wave reach eight paths in the same minute?")
        self.c.setSubject(
            "HamSCI radio and GOES-17 observations on 28 October 2021. A timing test and spherical counterexamples."
        )

    def start(self, sec, title, deck):
        if self.p:
            self.c.showPage()
        self.p += 1
        self.c.bookmarkPage(str(self.p))
        self.c.addOutlineEntry(title, str(self.p))
        self.text(X, 38, "Closure", 15, BOLD, BLUE, href=URL)
        self.text(X + 72, 38, "PULSE STUDY    /    0.3.0", 8.6, BOLD, GRAY)
        self.text(R, 38, sec.upper(), 8.8, BOLD, INK, "right")
        self.line(X, 50, R, 50, INK, 0.9)
        self.text(X, 88, title, 24.5, BOLD, w=WIDTH)
        self.para(115, deck, size=12.0, color=GRAY, leading=16, bottom=148)
        self.line(X, 745, R, 745)
        self.text(
            X,
            762,
            "Closure contributors    /    HamSCI and GOES-17 observations",
            8.8,
            REG,
            GRAY,
            href=URL,
        )
        self.text(R - 95, 762, "29 DEC 2026", 8.2, BOLD, GRAY, "right")
        self.text(R, 762, f"{self.p:02}   /   07", 9.2, BOLD, INK, "right")

    def cap(self, y, s, bottom):
        self.para(y, s, size=9.4, leading=12.5, color=GRAY, bottom=bottom)

    def summary(self, y, title, text, *, height=66):
        self.rect(X, y, WIDTH, height, SKY)
        self.text(X + 12, y + 19, title, 11, BOLD, BLUE, w=WIDTH - 24)
        self.para(
            y + 36, text, x=X + 12, width=WIDTH - 24, size=10.3, leading=13.3, bottom=y + height - 9
        )


def traces(p):
    with (ROOT / "evidence/flash-measurements.csv").open() as file:
        table = list(csv.DictReader(file))
    times = range(910, 946)

    def series(k, feature):
        field = f"node{k}_{feature}"
        base = median(float(t[field]) for t in table[915:925])
        return [float(table[j][field]) - base for j in times]

    cols = {}
    for key in ("offset_hz", "level_db"):
        cols[key] = [series(i, key) for i in (29, 34, 36, 14)]
    cols["xrsb"] = [[1e6 * float(table[j]["xrsb_w_m2"]) for j in times]]
    if (
        not math.isclose(max(cols["offset_hz"][-1]), LABELS["14"]["peak_rise_hz"])
        or max(range(1, len(times)), key=lambda i: cols["xrsb"][0][i] - cols["xrsb"][0][i - 1])
        + 910
        != 930
    ):
        raise ValueError("unexpected trace")

    def x(t):
        return X + 39 + (t - 910) * (WIDTH - 48) / 36

    for i, (name, key, ticks, at, col, desc) in enumerate(
        [
            (
                "Frequency change, Hz",
                "offset_hz",
                (-1, 0, 1, 2, 3, 4),
                927.5,
                BLUE,
                "15:27:30   ·   node 14 peak",
            ),
            (
                "Level change, dB",
                "level_db",
                (-24, -16, -8, 0, 8),
                None,
                TEAL,
                "15:32–15:41   ·   fade test",
            ),
            (
                "GOES-17 XRS-B flux, microwatts per square metre",
                "xrsb",
                (0, 35, 70, 105),
                930,
                RUST,
                "15:30   ·   largest step",
            ),
        ]
    ):
        top = 193 + i * 109
        h = 75

        def y(value, ticks=ticks, top=top, h=h):
            return top + h * (ticks[-1] - value) / (ticks[-1] - ticks[0])

        p.text(X, top - 10, name, 10.1, BOLD, w=325)
        p.text(R, top - 10, desc, 9.5, REG, col, "right")
        if i == 0:
            p.rect(x(927), top, x(929) - x(927), h, SKY)
        if i == 1:
            p.rect(x(932), top, x(941) - x(932), h, TINT)
        for tick in ticks:
            p.text(x(910) - 7, y(tick) + 3, label(tick, 0), 8.4, REG, GRAY, "right")
            p.line(x(910), y(tick), x(946), y(tick))
        for j in range(910, 946, 5):
            p.line(x(j), top, x(j), top + h)
            if i == 2:
                p.text(x(j), top + h + 14, hm(j), 8.5, REG, GRAY, "middle")
        p.line(x(927.5), top, x(927.5), top + h, BLUE, 0.8, [2, 2])
        if at == 930:
            p.line(x(at), top, x(at), top + h, col, 0.85, [2, 2])
        for idx, values in enumerate(cols[key]):
            strong = idx == len(cols[key]) - 1
            points = [(x(t + 0.5), y(v)) for t, v in zip(times, values, strict=True)]
            for a, b in pairwise(points):
                p.line(*a, *b, col if strong else FAINT, 1.65 if strong else 0.8)
            if strong:
                for a, b in points:
                    p.dot(a, b, 1.5, col)
                if i == 0:
                    p.dot(*points[17], 3.1, BLUE)
                if i == 2:
                    for j in (19, 20):
                        p.dot(*points[j], 3.1, RUST)


def overview(p):
    p.start(
        "01    /    The observation",
        "Eight radio paths peaked in one minute",
        "Could one moving disturbance reach all eight? On 28 October 2021, a group of amateur receivers recorded a sudden change in frequency and a later fade. The satellite timing error exceeded its allowance by 30 seconds.",
    )
    traces(p)
    p.cap(
        523,
        "Figure 1. UTC minute centres. Node 14 is in color. Thin lines show the other three primary paths with prompt peaks and fades. Radio values are relative to 15:15–15:24. The dashed blue line marks the prediction. The orange line is the boundary between the two adjacent minutes with the largest X-ray increase.",
        559,
    )
    p.section(588, "The two measurements ask different questions")
    p.para(
        609,
        "The radios measured a change in signals that traversed the ionosphere. GOES-17 measured solar X-ray flux. The prediction put the largest one-minute increase at 15:27:30 UTC, within two minutes. The observed boundary was 15:30. That 150-second difference failed the joint test.",
        bottom=649,
    )
    p.summary(
        661,
        "The same minute has more than one explanation",
        "The timing does constrain how early one wave must have started. For one set of path limits, the latest possible launch is about 14:37 UTC. This study shows how that conclusion changes as the assumed paths change.",
        height=72,
    )


def labels(p):
    p.start(
        "02    /    Held receivers",
        "Every withheld path counts",
        "Ohio supplied the trigger. Six other US paths were the primary test. A receiver near the Colorado transmitter and a Canadian time signal heard across the Atlantic were separate checks.",
    )
    stations = [
        (9, "FN20ge"),
        (14, "FN21ei"),
        (15, "FN20mp"),
        (29, "DM45dc"),
        (34, "FN13wd"),
        (36, "FN42hp"),
        (13, "DN70ln"),
        (35, "JO33lg"),
    ]
    rows = [("Node", "Grid", "MHz", "Peak UTC", "Rise, Hz", "Loss, dB", "Interpretation")]
    for (i, grid), status in zip(
        stations,
        ("Miss", "Hit", "Peak unknown", "Hit", "Hit", "Hit", "Near source", "Transatlantic"),
        strict=True,
    ):
        d = LABELS[str(i)]
        rows.append(
            (
                i,
                grid,
                "14.67" if i == 35 else "10",
                hm(d["peak_minute"]),
                label(d["peak_rise_hz"], 3),
                label(d["loss_db"]),
                status,
            )
        )
    p.table(
        181,
        [
            (X + 9, 36, "left"),
            (X + 57, 54, "left"),
            (X + 157, 47, "right"),
            (X + 238, 72, "right"),
            (X + 309, 61, "right"),
            (X + 385, 64, "right"),
            (X + 408, 108, "left"),
        ],
        rows,
        25,
    )
    p.line(X, 341, R, 341, GRAY, 1)
    p.cap(
        412,
        "Table 1. The first six rows are the primary stations. Grid names identify approximate locations. The peak is labelled by minute start. Positive loss indicates a lower voltage. The frequency rise and loss each use their own valid samples. The receiver channel alone cannot identify the transmitting station.",
        447,
    )
    p.section(476, "One clock went backward")
    p.para(
        498,
        "The first scoring run stopped at node 15. The timestamps ran from 13:19:30 back to 13:17:16 UTC. After access to the files, we published a handling rule before computing scores. We grouped records by UTC and removed 129 conflicting seconds. No receiver was aligned to the satellite.",
        bottom=542,
    )
    p.para(
        562,
        "Node 15 had 64 usable frequency minutes out of 81, one short. Its level still supported a 26.93 dB loss. Dropping the entire receiver reduces the fade count from five to four and leaves every pass, fail and insufficient decision unchanged.",
        bottom=608,
    )
    p.summary(
        626,
        "Four links passed both radio tests",
        "At the confirmed watch, four primary links showed a prompt peak and a later loss of at least 8 dB. All four peak minutes started at 15:27. The distant CHU path passed its own check. The near-source path showed no strong peak.",
        height=80,
    )
    p.link(
        727,
        "Read the clock amendment and original scoring interruption",
        URL + "/tree/methods-010a",
    )


def detector(p):
    p.start(
        "03    /    Protocol",
        "The watch preceded the strongest minute",
        "The flare day was known. We developed the detector on the Ohio records, then published its predictions before retrieving eight target station files and the event-day satellite file. This was a retrospective test.",
    )
    p.section(181, "A drift-resistant trigger")
    p.para(
        203,
        "For each of three Ohio paths, take a minute frequency, subtract twice the value k minutes earlier and add the value 2k minutes earlier. A constant and a linear drift cancel. Oscillator jumps, signal mixing and nonlinear drift can remain.",
        bottom=247,
    )
    p.rect(X, 258, WIDTH, 36, ICE)
    p.text(X + 12, 281, "D(k,t) = f(t) - 2 f(t-k) + f(t-2k)", 11.2, MONO)
    p.text(R - 12, 281, "k = 2, 3, 4, 5 or 6 minutes", 10.1, REG, BLUE, "right")
    p.para(
        318,
        "Use the median of at least four differences on each path. Issue a watch at the end of the first minute when all three reach 0.15 Hz. Wait 20 minutes before another trigger. Confirm if both 10 MHz paths reach 0.75 Hz within the trigger minute or the next three minutes.",
        bottom=362,
    )
    p.table(
        392,
        [
            (X + 10, 85, "left"),
            (X + 188, 99, "right"),
            (X + 308, 105, "right"),
            (X + 414, 96, "right"),
            (X + 510, 83, "right"),
        ],
        [("Watch UTC", "Prediction UTC", "Guarded hits", "Unknown", "Confirmed")]
        + [
            (
                hm(t + 1),
                hm(t + 2) + ":30",
                f"{SCORES['triggered'][str(t)]['after_guard']['hits']} of 6",
                SCORES["triggered"][str(t)]["after_guard"]["unknown"],
                "15:27" if t == 925 else "No",
            )
            for t in (845, 925, 1057)
        ],
        23,
    )
    p.cap(
        491,
        "Table 2. The strongest minute must exceed the baseline by at least 0.50 Hz. Search 40 minutes either side of the trigger. For advance credit it must start one or two minutes after the watch. The confirmation at 15:27 concerned the subsequent fade. We did not measure operating latency.",
        531,
    )
    p.section(562, "Results against controls")
    p.para(
        584,
        "The detector scored 4 of 18 guarded hits. It needed six. Looking three minutes later gave zero, or at most two with both unknowns. Shifting the confirmed trial by 30, 60 or 90 minutes in either direction gave at most one joint hit per shift, counting every unknown as a hit. The same held without the overlapping 30-minute shifts.",
        bottom=636,
    )
    p.para(
        658,
        "Only five of six required low-X-ray control windows qualified. They had no joint hits and one unknown in 30 attempts. This control remains inconclusive. The six stations share one event and are not independent replications.",
        bottom=705,
    )
    p.link(
        727,
        "Read the predictions, thresholds and missing-data rules",
        URL + "/tree/predictions-010",
    )


def identities(p):
    p.start(
        "04    /    Competing models",
        "Which transmitter carried the peak?",
        "Eight paths peaked strongly at 15:27, including three used to develop the detector. Two paths used CHU. Each of the six 10 MHz paths could have heard WWV in Colorado or WWVH in Hawaii. That gives 64 assignments.",
    )
    p.section(182, "What if a single circular wave carried the feature?")
    p.para(
        204,
        "Allow one source anywhere on Earth, one launch time and a constant speed up to 1 km/s. A path samples one point between 40% and 60% of its shorter arc. Permit 10 km of displacement and 60 seconds total timing uncertainty at each receiver. The model assumes a single dominant transmitter per peak.",
        bottom=251,
    )
    digits = list(product("CH", repeat=3))
    x0, y0, cell = X + 37, 309, 25
    p.text(x0 + 4 * cell, 275, "Nodes 29, 34, 36", 10, BOLD, INK, "middle")
    data = RINGS["survey"]["assignments"]
    if len(data) != 64:
        raise ValueError("missing an assignment")
    for j, code in enumerate(digits):
        p.text(x0 + (j + 0.5) * cell, y0 - 9, "".join(code), 9.3, MONO, INK, "middle")
        p.text(x0 - 8, y0 + (j + 0.5) * cell + 3, "".join(code), 9.3, MONO, INK, "right")
        for i, tail in enumerate(digits):
            item = data[8 * j + i]
            if (
                tuple(
                    "H" if item["transmitters"][k] == "WWVH" else "C"
                    for k in ["7", "8", "14", "29", "34", "36"]
                )
                != code + tail
            ):
                raise ValueError("wrong transmitter order")
            good = item["decision"] == "fits"
            x, y = x0 + i * cell, y0 + j * cell
            p.rect(x, y, cell - 2, cell - 2, TEAL if good else ICE)
            if good:
                p.dot(x + 11.5, y + 11.5, 2.6, "#ffffff")
            else:
                p.line(x + 8, y + 11.5, x + 15, y + 11.5, FAINT, 1)
    p.text(x0 + 4 * cell, 525, "Rows give nodes 7, 8, 14", 9.8, REG, GRAY, "middle")
    x = X + 275
    p.text(x, 294, "16 of 64", 23, BOLD, TEAL)
    p.text(x, 313, "assignments admit the wave", 11.4, BOLD, INK)
    p.para(
        341,
        "A dot marks a fit. A dash excludes it. C means Colorado. H means Hawaii. Join a row to a column to label all six paths.",
        x=x,
        width=243,
        size=10.5,
        bottom=389,
    )
    p.para(
        417,
        "Only columns CHC and CHH survive. Both require Colorado at 29 and Hawaii at 34. The other four labels can change the shape of the fitted circle without changing this decision.",
        x=x,
        width=243,
        size=10.5,
        bottom=494,
    )
    p.text(x, 525, "These counts are not probabilities.", 9.7, BOLD, GRAY)
    p.section(567, "A two-observation decision")
    p.para(
        589,
        "Record both sites simultaneously. Identify the component at 29 or 34 first. Hawaii at 29 or Colorado at 34 rules out the wave immediately. Otherwise check the other site on the same feature. With perfect identifications and equally weighted assignments this takes 1.5 checks on average and at most two.",
        bottom=640,
    )
    p.para(
        662,
        "A common response time still fits all eight. Multiple simultaneous signals or independent path changes break the one-feature model. The archive channel names cannot identify which transmitter produced the peak.",
        bottom=701,
    )
    p.link(727, "Choose an assignment and view one fitted circle on the map", PULSE + "#wave")


def sensitivity(p):
    p.start(
        "05    /    Inverse problem",
        "The assumed path can change the answer",
        "A receiver records the combined effect of propagation along a route. We do not know which part of that route responded. Here we allow each effective point to move independently along its own path.",
    )
    p.text(X, 180, "Best possible worst error, seconds", 11, BOLD)
    p.text(R, 180, "All six labels set to Colorado   /   1 km/s", 9.3, REG, GRAY, "right")

    def px(h):
        return X + 34 + h * 4 * (WIDTH - 52)

    def py(k):
        return 366 - k * 1.35

    for tick in (0, 30, 60, 90, 120):
        p.text(X + 25, py(tick) + 3, str(tick), 8.7, REG, GRAY, "right")
        p.line(
            px(0),
            py(tick),
            px(0.25),
            py(tick),
            RUST if tick == 60 else "#d0d7e0",
            0.96 if tick == 60 else 0.65,
            [4, 3] if tick == 60 else None,
        )
    for j in range(0, 26, 5):
        x = px(j / 100)
        p.line(x, py(0), x, py(120))
        p.text(x, 383, f"{j}%", 9, REG, GRAY, "middle")
    vals = RINGS["nominal"]
    dots = [(px(r["half_span"]), py(r["upper_km"])) for r in vals]
    for a, b in pairwise(dots):
        p.line(*a, *b, BLUE, 1.7)
    for x, y in dots:
        p.dot(x, y, 2.45, BLUE)
    p.text(px(0.248), py(60) - 7, "60 s allowance", 9.7, BOLD, RUST, "right")
    p.text(px(0.135), py(74), "13.0% fails", 9.7, BOLD, BLUE)
    p.text(px(0.126), py(40), "13.1% fits", 9.7, BOLD, TEAL, "right")
    p.text(
        X + WIDTH / 2,
        403,
        "Allowed distance from halfway, as a percentage of each path",
        10.1,
        REG,
        INK,
        "middle",
    )
    p.cap(
        427,
        "Figure 2. Grid centres with no extra displacement. Dots show constructive upper bounds. Connecting lines guide the eye. Brackets span at most 0.021 s. At 13% the error exceeds 60.30 s. At 13.1% a solution needs only 59.89 s. The transition describes the model, not a measured reflection point.",
        466,
    )
    p.section(493, "Searching the whole sphere")
    p.para(
        515,
        "Fix a possible source. Along segment i the possible distances fill an interval from a(i) to b(i). The smallest radial discrepancy is half the gap between the largest near distance and the smallest far distance, or zero if the intervals overlap.",
        bottom=561,
    )
    p.rect(X, 568, WIDTH, 32, ICE)
    p.text(X + 12, 589, "error = max(0, largest a(i) - smallest b(i)) / 2", 11.4, MONO)
    p.para(
        623,
        "Moving the source by a kilometre changes this error by at most a kilometre. Subdivide spherical triangles and discard any cell whose lower bound cannot improve the fit. Four core paths suffice to exclude the losing groups. One fit to twelve arcs covers all sixteen successful assignments at 40–60%.",
        bottom=681,
    )
    p.cap(
        699,
        "Double precision with a 1 m numerical guard. A second implementation covers the sphere with rectangles. The numbers are numerical bounds without formal directed rounding.",
        725,
    )


def launch(p):
    p.start(
        "06    /    Source timing",
        "A launch at the watch time is too late",
        "Even if a wave can pass all eight locations at nearly the same time, it must first reach them. Fitting the onset and the pole together gives the latest compatible launch. The data do not identify a unique source.",
    )
    rows = [("Sampling", "Timing", "Shift", "Speed cap", "Latest launch bracket, UTC")]
    for key in ("default", "wide", "perfect", "slow"):
        d = START["cases"][key]
        a = d["assumptions"]
        lo, hi = d["latest_launch_interval_utc"]
        rows.append(
            (
                "25–75%" if key == "wide" else "40–60%",
                f"±{a['timing_s']:.0f} s" if a["timing_s"] else "Exact",
                f"{a['position_km']:.0f} km",
                f"{a['fastest_m_s']:,.0f} m/s",
                lo[11:19] + " to " + hi[11:19],
            )
        )
    p.table(
        183,
        [
            (X + 9, 74, "left"),
            (X + 141, 62, "right"),
            (X + 214, 61, "right"),
            (X + 314, 86, "right"),
            (X + 509, 173, "right"),
        ],
        rows,
        24,
    )
    p.cap(
        320,
        "Table 3. The label is 15:27:30 UTC. These brackets enclose the mathematical optimum for each model. They allow the most favorable locations and round out to whole seconds. They are not measured onset times.",
        351,
    )
    p.para(
        374,
        "For fixed points the youngest age is the farthest distance divided by speed, less the timing allowance. The span of travel times must also fit twice that allowance. Increasing speed helps both conditions. At each pole we intersect the allowed intervals, keeping transmitter choices separate.",
        bottom=426,
    )
    p.section(450, "Why exact clocks do not suffice")
    p.para(
        472,
        "Use WWV at 29 and WWVH on the other five 10 MHz paths. Try a pole at 71.86° N, 117.41° W. Each line below spans the two endpoint distances at 40% and 60% of its path. All eight lines contain the same 46 km interval.",
        bottom=514,
    )
    left = X + 41

    def x(d):
        return left + (d - 3100) / 1100 * (WIDTH - 63)

    y0 = 531
    p.rect(x(3750), y0 - 7, x(3796) - x(3750), 104, TINT)
    for v in range(3200, 4201, 200):
        p.line(x(v), y0 - 7, x(v), y0 + 98)
        p.text(x(v), y0 + 111, f"{v:,}", 8.3, REG, GRAY, "middle")
    for i, r in enumerate(START["common_interval"]["paths"]):
        y = y0 + i * 13
        u, v = sorted(r["endpoints_km"])
        p.text(X + 25, y + 3, r["node"], 8.8, BOLD, GRAY, "right")
        p.line(x(u), y, x(v), y, BLUE, 1.6)
        for z in (u, v):
            p.dot(x(z), y, 2.1, BLUE)
    p.text(X + 15, 518, "Node", 8.7, BOLD, GRAY, "middle")
    p.text(R, 518, "Distance from the proposed pole, km", 8.7, BOLD, GRAY, "right")
    p.line(x(3773), y0 - 7, x(3773), y0 + 97, TEAL, 1, [2, 2])
    p.cap(
        664,
        "Figure 3. The shaded interval spans 3,750–3,796 km. Connected paths that still reach within 10 km of each endpoint must span 3,760–3,786 km. At 1 km/s, choose a radius for each desired arrival. Any pattern spanning 26 s then fits. At 200 m/s the span grows to 130 s.",
        703,
    )
    p.link(
        727,
        "Check the endpoint distances, timing proof and all 64 alternatives",
        PAPER + "docs/launch.md",
    )


def record(p):
    p.start(
        "07    /    Replication",
        "An observation that could settle the test",
        "In a repeat using this geometry, suppose all eight arrivals lie within eight seconds of one common time, including timing and association errors. The candidate wave would then require a very specific transmitter pattern.",
    )
    p.summary(
        168,
        "A falsifiable condition",
        "At 40–60% sampling, 10 km of position allowance and a maximum speed of 1 km/s, only one of 64 assignments remains. It requires Colorado at 29 and Hawaii on the five other 10 MHz paths. Identifying even one different source for the same peak rules out that model.",
        height=81,
    )
    p.section(281, "How sensitive is this prediction?")
    p.para(
        304,
        "One extra second or one extra kilometre of displacement lets node 14 use Colorado instead. The minute averages in the archive cannot test this narrow distinction. A repeat needs an independent constraint on the sampling regions and calibrated timing through each fade.",
        bottom=358,
    )
    p.para(
        377,
        "Record both sites simultaneously. Preserve the carrier and sidebands. WWV and WWVH use different second markers. Hearing a marker supports reception. Tying it to a specific change in frequency requires tracking that component. Register association rules in advance and report mixtures and gaps.",
        bottom=433,
    )
    p.section(466, "Repeat the analysis")
    p.rect(X, 480, WIDTH, 71, ICE)
    for j, s in enumerate(
        (
            "python -m experiments.reproduce --part flash",
            "python -m experiments.reproduce --offline --part circles",
            "closure launch examples/rings.json --out my-launch.json",
        )
    ):
        p.text(X + 10, 499 + j * 19, s, 10.2, MONO, w=WIDTH - 20)
    p.cap(
        572,
        "Run from the 0.3.0 source checkout after installation. The first command retrieves and verifies the input files. The next two use local tables and geometry. The public Git tags document the sequence. The original archives were public and the experiment had no independent custodian.",
        609,
    )
    p.text(X, 635, "Records, sources and credit", 11.1, BOLD)
    for j, (s, url) in enumerate(
        (
            (
                "Collins et al. (2023), Earth System Science Data 15, 1403. Grape network and known Doppler flash.",
                "https://doi.org/10.5194/essd-15-1403-2023",
            ),
            (
                "Shibaji Chakraborty, Geomagnetic Crochet archive. HamSCI volunteers and NOAA NCEI GOES-17 EXIS.",
                PAPER + "NOTICE.md#radio-and-satellite-observations",
            ),
            (
                "NIST. WWV and WWVH digital time code and broadcast format.",
                "https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv/wwv-and-wwvh-digital-time-code",
            ),
            (
                "Closure 0.3.0 source, protocols, numerical evidence and mathematical details.",
                URL + "/tree/v0.3.0",
            ),
            (
                "Interactive replay with all fifteen radios, three watches and satellite measurements.",
                PULSE,
            ),
        )
    ):
        p.link(655 + j * 17, s, url)


def build(path):
    if path.exists():
        raise FileExistsError(path)
    p = Note(path)
    for page in (overview, labels, detector, identities, sensitivity, launch, record):
        page(p)
    p.c.save()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    build(cli.parse_args().out)
