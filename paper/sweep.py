"""Eight-page measurement study from the public register 017 and 018 records."""

from __future__ import annotations

import argparse
from datetime import datetime
from itertools import pairwise
from pathlib import Path

from paper.echo import FAINT, MUTED, ORANGE, TEAL, Study
from paper.report import BLUE, BOLD, GRAY, ICE, INK, REG, SITE, URL, WIDTH, R, X, load

NOTES = URL + "/blob/v0.7.0/"
LAB = SITE + "trace.html"
M = load("trace-outcome")["local"]
A = load("arctic-outcome")["local"]
REMOTE = load("trace-outcome")["remote"]
ORDER = load("arctic-outcome")["orientation"]
TEST = load("trace-sensitivity")
SW = load("trace-panels")["sites"]
PLAN = load("arctic-design")
NAMES = {"MHJ45": "Millstone Hill", "AL945": "Alpena", "TR169": "Tromsø"}
PAPER = "#f0f3f5"
WARM = "#f9eae1"


class Report(Study):
    def __init__(self, path):
        super().__init__(path)
        self.c.setTitle("Closure | The next 15 minutes")
        self.c.setSubject(
            "Ionosonde direction forecasts, missing frequencies and an Arctic recovery test"
        )

    def start(self, section, title, subtitle):
        if self.p:
            self.c.showPage()
        self.p += 1
        self.c.bookmarkPage(str(self.p))
        self.c.addOutlineEntry(title, str(self.p))
        self.text(X, 38, "Closure", 15, BOLD, TEAL, href=URL)
        self.text(X + 72, 38, "SWEEP STUDY    /    0.7.0", 8.6, BOLD, GRAY)
        self.text(R, 38, section.upper(), 8.8, BOLD, INK, "right")
        self.line(X, 50, R, 50, INK, 0.9)
        self.text(X, 88, title, 23.6, BOLD, w=WIDTH)
        self.para(115, subtitle, size=11.7, color=GRAY, leading=16, bottom=149)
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
        self.text(R - 74, 762, "REGISTERS 017 + 018", 8.2, BOLD, GRAY, "right")
        self.text(R, 762, f"{self.p:02}   /   08", 9.2, BOLD, INK, "right")

    def tag(self, x, y, s, c=TEAL):
        self.text(x, y, s.upper(), 8.7, BOLD, c)

    def refs(self, label, url, other, target):
        self.text(X, 725, label, 9.5, REG, BLUE, w=245, href=url)
        self.text(R, 725, other, 9.5, REG, BLUE, "right", w=260, href=target)


def label(r):
    return datetime.fromisoformat(r["utc"]).strftime("%d %b    %H:%M")


def signed(v):
    return f"{v:+g}".replace("-", "−")


def front(p):
    p.start(
        "The measurement",
        "The next 15 minutes",
        "A sweep of radio frequencies contains a clue to how long the next echo will take to return. At one station, the positions of the Doppler signs carried more information than their vote.",
    )
    row = M["rows"][108]
    item = next(r for r in SW["MHJ45"]["rows"] if r["slot"] == 108)
    assert row["delta"] == -20_000_000 and item["shortest"] == 21
    p.tag(X, 167, "Millstone Hill    /    3 September 2025    /    03:00 UTC")
    p.text(X, 191, "A single sweep, grouped into twelve frequency bands", 13, BOLD)
    p.text(X, 211, "Number of signs", 9, REG, GRAY)
    p.dot(R - 138, 208, 3, TEAL)
    p.text(R - 130, 211, "Positive", 9, REG, GRAY)
    p.dot(R - 64, 208, 3, ORANGE)
    p.text(R - 56, 211, "Negative", 9, REG, GRAY)
    y = 286
    step = 10
    base = X + 24
    dx = (WIDTH - 24) / 12
    for n in (-8, -4, 0, 4):
        z = y - n * step
        p.line(base, z, R, z, FAINT if n == 0 else MUTED, 0.7)
        p.text(base - 8, z + 3, abs(n), 9, REG, GRAY, "right")
    for j, (neg, pos, _) in enumerate(item["bins"]):
        x = base + j * dx + 5
        p.rect(x, y - pos * step, dx - 10, pos * step, TEAL)
        p.rect(x, y + 1, dx - 10, neg * step, ORANGE)
    for i in (0, 3, 6, 9, 12):
        f = (item["lo"] + i * (item["hi"] - item["lo"]) / 12) / 1e6
        p.text(base + i * dx, 395, f"{f:.3f}", 9, REG, GRAY, "middle")
    p.text((X + R) / 2, 413, "Frequency in MHz", 9, REG, GRAY, "middle")
    for k, (name, answer, colour) in enumerate(
        [
            ("Vote alone", "Longer", ORANGE),
            ("Frequency order", "Shorter", TEAL),
            ("Measured at 03:15", "10 km shorter", INK),
        ]
    ):
        x = X + k * 178
        p.line(x, 438, x + 161, 438, colour, 1.4)
        p.text(x, 457, name, 9.7, REG, GRAY)
        p.text(x, 484, answer, 17.5, BOLD, colour, w=166)
    p.para(
        516,
        "There were 50 negative and 23 positive signs. Negative signs at the low end of the sweep pulled the frequency comparison toward a shorter range. The forecast used the individual frequencies. The bars group them for display.",
        bottom=565,
    )
    p.box(
        587,
        "Did that advantage survive beyond this example?",
        "On four days the rule got 241 of 341 changes right. The best control got 204. A separate forecast from a distant station failed. A high-latitude test lacked enough data. These are historical measurements of apparent range. They do not establish a traveling wave or a live warning.",
        height=92,
    )
    p.refs(
        "Reveal this sweep in the browser",
        LAB,
        "Inspect both scores and original predictions",
        NOTES + "docs/trace-results.md",
    )


def measure(p):
    p.start(
        "Physical model",
        "What does a moving echo measure?",
        "An ionosonde sweeps through radio frequencies. At each one it times a returning echo. Half the delay times the speed of light is called group range. It is an apparent distance.",
    )
    p.tag(X, 168, "Schematic    /    one mode, two sweeps")
    x0 = X + 42
    for j, (tag, col, yy) in enumerate([("Earlier", TEAL, 206), ("Later", ORANGE, 225)]):
        p.line(R - 78, yy - 3, R - 56, yy - 3, col, 2.5)
        p.text(R - 50, yy, tag, 9.5, REG, GRAY)
        pts = []
        for i in range(12):
            x = x0 + i * 29
            y = 310 - 0.46 * i * i - 0.024 * i**3 - j * (34 - 0.6 * i)

            if i in ([4, 11] if j else [1, 6]):
                continue
            pts.append((x, y))
        for (x1, y1), (x2, y2) in pairwise(pts):
            if x2 - x1 == 29:
                p.line(x1, y1, x2, y2, col, 1.45)
        for x, y in pts:
            p.dot(x, y, 3.4, col)
    for i in [0, 2, 3, 5, 7, 8, 9, 10]:
        y = 310 - 0.46 * i * i - 0.024 * i**3
        p.line(x0 + i * 29, y - 5, x0 + i * 29, y - (34 - 0.6 * i) + 5, FAINT, 0.8, [2, 2])
    p.line(x0 - 16, 332, R - 110, 332)
    p.line(x0 - 16, 332, x0 - 16, 191)
    p.text(x0 - 22, 203, "Far", 9, REG, GRAY, "right")
    p.text(x0 - 22, 327, "Near", 9, REG, GRAY, "right")
    p.text(x0 - 16, 352, "Lower frequency", 9, REG, GRAY)
    p.text(R - 110, 352, "Higher frequency", 9, REG, GRAY, "right")
    p.note(
        376,
        "Compare the same frequencies across two scans. Dotted lines join matching echoes. A gap in a trace is left empty. This illustrative shape is not a reconstruction of the electron-density profile.",
        408,
    )
    p.section(431, "Why use the slope across frequency?")
    p.para(
        454,
        "For a smooth phase on one two-way propagation mode, Doppler measures the time derivative of phase and group delay measures its negative frequency derivative. Exchanging the order of differentiation relates the rate of range change to the negative frequency slope of Doppler.",
        bottom=504,
    )
    p.para(
        525,
        "So when positive signs sit at lower frequencies than negative signs, predict a lengthening path. Reverse the forecast for the opposite ordering. If their mean frequencies tie or only one sign occurs, use the opposite of the sign majority. Abstain on a double tie.",
        bottom=574,
    )
    p.box(
        597,
        "What could mimic motion?",
        "A change in density can alter the group delay. Traces can switch between paths. The automatic scaler has already selected the echoes. A sweep is sequential. An instantaneous identity for a single mode cannot guarantee a change a quarter hour later.",
        height=85,
    )
    p.refs(
        "See the phase convention and derivation",
        NOTES + "docs/trace-method.md",
        "Check the URSI trace fields",
        "https://ulcar.uml.edu/SAOXML/SAO.XML%205.0%20specification%20v1.0.pdf#page=19",
    )


def transfer(p):
    p.start(
        "Register 017",
        "A rule held out at a second station",
        "We developed the rule on Alpena. We published its timing predictions and the sign rule before acquiring the September Millstone Hill archive. Then we published its local forecasts before measuring its range changes.",
    )
    p.tag(X, 171, "Millstone Hill    /    2–5 September 2025")
    names = [
        "Frequency order",
        "Sign vote",
        "Previous or reversed",
        "Best constant",
        "Shifted predictions",
    ]
    scores = [M["paired"]["hits"], M["paired"]["vote_half"] / 2, M["history_half"] / 2, 185, 168]
    for j, (name, score) in enumerate(zip(names, scores, strict=True)):
        y = 202 + j * 31
        p.text(X, y + 4, name, 10, REG)
        p.rect(X + 128, y - 7, 280, 14, ICE)
        p.rect(X + 128, y - 7, 280 * score / 341, 14, TEAL if not j else FAINT)
        p.text(R - 51, y + 4, f"{score:g}", 10.4, BOLD, INK, "right")
        p.text(R, y + 4, f"{100 * score / 341:.1f}%", 10, REG, GRAY, "right")
    p.note(
        359,
        "All methods face the same 341 measured outcomes. A control tie or unavailable history receives half credit. The shift control takes the median score across six rotations within days.",
        388,
    )
    p.grid(
        416,
        (137, 83, 78, 96, 126),
        [("September", "Scored", "Hits", "Accuracy", "Vote hits")]
        + [
            (
                f"{j + 2} September",
                r["n"],
                r["hits"],
                f"{100 * r['hits'] / r['n']:.1f}%",
                f"{r['vote_half'] / 2:g}",
            )
            for j, r in enumerate(M["days"])
        ],
        step=21,
    )
    p.para(
        545,
        "Of 380 opportunities, 363 received forecasts. Fourteen lacked a measurable change and eight had exactly zero change. On the 134 cases in which the two rules pointed in opposite directions, frequency order won 85.",
        bottom=583,
    )
    p.box(
        602,
        "The local test passed",
        "The rule needed at least 60% accuracy and a five percentage point advantage over each control. Its narrowest lead was 10.85 points. The four days are linked and adjacent intervals share a scan. These are not 341 independent trials.",
        height=80,
    )
    p.refs(
        "Read the rules before acquisition",
        URL + "/tree/predictions-017",
        "Open the sign record before range scoring",
        URL + "/tree/predictions-017a",
    )


def loss(p):
    p.start(
        "Adversarial checks",
        "How much error can the result take?",
        "Keep the issued forecasts fixed. Let every missing or zero outcome take either direction or remain unscored. Now allow a few measured directions to be reversed as well.",
    )
    p.tag(X, 173, "Surplus over the required lead against the previous-change control")
    origin = X + 90
    for j, r in enumerate(TEST["label_budget"]["bounds"]):
        y = 211 + 34 * j
        val = r["repeat"] / 20
        p.text(X, y + 4, f"{j} reversal" + ("" if j == 1 else "s"), 10.2, REG)
        p.line(origin + 38, y - 18, origin + 38, y + 16, GRAY, 0.8)
        p.rect(
            origin + 38 + min(0, val * 28), y - 7, abs(val * 28), 14, TEAL if val >= 0 else ORANGE
        )
        p.text(R, y + 4, signed(val), 11, BOLD, TEAL if val >= 0 else ORANGE, "right")
    p.note(
        385,
        "One unit is one more correct comparison than the five-point lead requires. This control depends on adjacent labels. A single changed outcome can affect two consecutive comparisons.",
        414,
    )
    p.section(448, "Three reversals survive. A fourth can matter.")
    p.para(
        472,
        "The worst repeat-history surplus before reversals is 10.85 hits. One change can cost two hits locally and one through the next comparison. Even the crude bound leaves 1.85 hits at three reversals. The other controls and the accuracy threshold still pass.",
        bottom=516,
    )
    p.para(
        542,
        "A specific adverse completion flips 09:15, 10:30, 12:30 and 16:15 UTC on 2 September. Frequency order then scores 244 of 363 against 227 for persistence. That 4.68-point lead falls below the required five. The prediction still has more correct answers.",
        bottom=590,
    )
    p.box(
        607,
        "An exact sensitivity limit under stated assumptions",
        "The original measured score is unchanged. These hypothetical changes act on direction labels. One corrupted physical scan could affect several labels as well as the predictor itself.",
        height=75,
    )
    p.refs(
        "Read the two independent calculations",
        NOTES + "docs/trace-method.md#how-many-answers-have-to-change",
        "Inspect the exact failing assignment",
        NOTES + "evidence/trace-sensitivity.json",
    )


def panels(p):
    p.start(
        "Design",
        "A proof with fewer signs",
        "A missing channel shifts the center of the measured frequencies. Even with that shift, a subset of readings can prove the forecast if it covers enough frequencies on its own.",
    )
    p.tag(X, 167, "Signs required across all scored intervals")
    for i, key in enumerate(("MHJ45", "AL945", "TR169")):
        s = SW[key]["totals"]
        y = 200 + i * 61
        p.text(X, y, NAMES[key], 11, BOLD)
        p.text(
            R,
            y,
            f"{s['shortest']:,}   /   {s['ordered']:,}   /   {s['available']:,}",
            10.5,
            REG,
            INK,
            "right",
        )
        for name, col in (("available", MUTED), ("ordered", BLUE), ("shortest", TEAL)):
            p.rect(X, y + 9, WIDTH * s[name] / s["available"], 14, col)
    for x, k, c in [
        (X, "Chosen after the scan", TEAL),
        (X + 183, "Fixed reading order", BLUE),
        (X + 367, "All measured signs", MUTED),
    ]:
        p.rect(x, 369, 9, 9, c)
        p.text(x + 14, 377, k, 9.5, REG, GRAY)
    p.para(
        405,
        "All bars use the full list of available frequencies as their starting panel. They count signs only, excluding the frequency indices and metadata. A fixed order checks the largest remaining influence first. At Tromsø, many sweeps had little room above the 20-sign minimum.",
        bottom=454,
    )
    p.section(479, "Why the unseen frequencies can be left open")
    p.para(
        503,
        "Suppose an opposing answer is possible with some channels absent. Add any missing frequency back. At or above the center, choose a positive sign to oppose an increase. Below the center, choose a negative one. The opposition survives. Reverse signs to oppose a decrease.",
        bottom=548,
    )
    p.para(
        575,
        "This turns a search over signs and absences into a test on the full panel. Confirm at least 20 signs across 800 kHz. Then allow each unread sign to work against the decision and the strongest confirmed signs to be wrong up to the error budget.",
        bottom=618,
    )
    p.note(
        649,
        "Finding the usable frequencies costs extra. Starting with the full nominal grid at Millstone Hill required 189,632 queries out of 213,180 possible positions across all 380 intervals. No airtime saving is implied.",
        687,
    )
    p.refs(
        "Try an incomplete sweep",
        LAB + "#sweep",
        "See the proof and numerical calibration test",
        NOTES + "docs/trace-panel.md",
    )


def high(p):
    p.start(
        "Register 018",
        "Where did the Arctic data go?",
        "The same Doppler rule went to Tromsø, a high-latitude station with a different archive format. Both tests fell below their required observation counts.",
    )
    p.tag(X, 168, "Tromsø    /    4–8 April 2020    /    475 opportunities")
    runs = [
        ("No scan", 4, FAINT),
        ("No usable signs", 141, MUTED),
        ("Too few signs", 189, "#7494a5"),
        ("Issued", 141, TEAL),
    ]

    def bar(items, y):
        n = sum(v for _, v, _ in items)
        current = X
        for _, v, col in items:
            w = v * WIDTH / n
            p.rect(current, y, w, 25, col)
            current += w
        for i, (name, v, col) in enumerate(items):
            x = X + 132 * i
            p.rect(x, y + 38, 8, 8, col)
            p.text(x + 14, y + 46, f"{name}  {v}", 9.6, REG, INK, w=117)

    bar(runs, 190)
    p.tag(X, 274, "Of 141 issued directions")
    bar(
        [
            ("Empty endpoint", 12, FAINT),
            ("Too few pairs", 31, MUTED),
            ("Zero change", 9, ORANGE),
            ("Scored", 89, TEAL),
        ],
        294,
    )
    p.grid(
        393,
        (133, 86, 85, 97, 119),
        [("April", "Issued", "Scored", "Correct", "Triples")]
        + [
            (f"{4 + i} April", n, r["n"], r["hits"], ORDER["counts"][i])
            for i, (r, n) in enumerate(zip(A["days"], (27, 29, 34, 33, 18), strict=True))
        ],
        step=21,
    )
    p.para(
        541,
        "Frequency order scored 58 of 89 against 51 for voting. The requirement was 100 and at least 24 on each of two days. Even the busiest day fell short. The apparent percentage advantage cannot establish replication.",
        bottom=587,
    )
    p.box(
        607,
        "Does the sweep say more about the next change than the previous one?",
        "With exactly the same frequencies in three consecutive scans, the prediction matched 35 next changes and 29 previous ones. Only 52 usable triples were available. This needed 80 and at least two days with 20 each.",
        height=78,
    )
    p.refs(
        "Read the Arctic prediction",
        URL + "/tree/predictions-018",
        "See the issued signs and abstentions",
        URL + "/tree/predictions-018a",
    )


def recovery(p):
    p.start(
        "Conditional design",
        "The same 65 hits can pass or miss",
        "What if a second record supplied missing measurements? Thirteen intervals would have a known direction at exactly 16 matched frequencies, whatever values the new readings took between 100 and 900 km.",
    )
    p.tag(X, 171, "Guaranteed range change after hypothetical completion    /    km")
    axis = X + 150

    def pos(val):
        return axis + 3.4 * (val + 65)

    for value in (-60, -40, -20, 0, 20):
        p.text(pos(value), 195, str(value).replace("-", "−"), 9, REG, GRAY, "middle")
        p.line(
            pos(value),
            202,
            pos(value),
            434,
            GRAY if value == 0 else MUTED,
            0.8 if not value else 0.45,
        )
    p.text(R, 195, "Need", 9, BOLD, GRAY, "right")
    i = 0
    for r in PLAN["candidates"]:
        if not r["direction"]:
            continue
        y = 214 + i * 17.6
        t = A["rows"][r["slot"]]
        x1, x2 = [pos(v / 2e6) for v in r["outer"]]
        emph = r["slot"] in (150, 312)
        c = BLUE if emph else TEAL
        p.text(X, y + 3, label(t), 9.6, BOLD if emph else REG, INK)
        p.line(x1, y, x2, y, c, 2.2)
        p.dot(x1, y, 2.6, c)
        p.dot(x2, y, 2.6, c)
        p.text(R, y + 3, "+" + str(r["cost"]), 9.6, REG, GRAY, "right")
        i += 1
    p.note(
        459,
        "Start times are UTC. The last column counts additional readings. Blue marks the two intervals exchanged below. The other 30 missing comparisons can take either direction.",
        489,
    )
    p.grid(
        519,
        (190, 84, 76, 80, 90),
        [
            ("Recovery choice", "Readings", "Cases", "Hits", "Control"),
            ("Cheapest sufficient", 28, 100, 65, 61),
            ("Exchange one interval", 30, 100, 65, 60),
            ("All thirteen intervals", 39, 102, 66, 62),
        ],
        step=21,
    )
    p.box(
        616,
        "A one-point difference decides the test",
        "Both highlighted intervals favor the forecast. Only one favors the vote too. Of 86 eligible choices, 35 would pass. Taking all thirteen would miss. Select the schedule before seeing outcomes. The actual test remains inconclusive.",
        height=77,
    )
    p.refs(
        "Swap one interval in the lab",
        LAB + "#recover",
        "Verify the limits and all 86 choices",
        NOTES + "docs/arctic.md",
    )


def remote(p):
    p.start(
        "Interpretation",
        "Can a station warn its neighbor?",
        "Alpena selected the largest change among three intervals. Would the same position win an hour later at Millstone Hill? The remote prediction missed. No lead time for a live warning has been demonstrated.",
    )
    p.tag(X, 170, "Correct time windows    /    31 paired blocks")
    assert REMOTE["fixed_bins"] == [6, 10, 15] and REMOTE["hits"] == 11
    for i, (name, n) in enumerate(
        zip(
            ("Always first", "Always middle", "Always last", "Alpena forecast"),
            [*REMOTE["fixed_bins"], REMOTE["hits"]],
            strict=True,
        )
    ):
        y = 201 + 27 * i
        p.text(X, y + 3, name, 10.5, REG)
        for j in range(31):
            p.rect(X + 117 + j * 11.3, y - 6, 9, 12, (TEAL if i == 3 else FAINT) if j < n else ICE)
        p.text(R, y + 4, f"{n} / 31", 10.5, BOLD, INK, "right")
    p.note(
        318,
        "One filled mark is a correct window. Both sites needed a clear peak. There were 48 scheduled blocks, 34 predictions and 31 comparisons. Only five matched both timing and direction.",
        351,
    )
    p.section(377, "A test another station can run")
    p.para(
        402,
        "Keep the rule and time grid fixed. Record the Doppler signs and the list of possible channels before the next sounding. Publish the prediction digest. Ask an independent custodian to preserve the ranges and the scan-end times. Count all gaps and include quiet days. Repeat on separate receivers before claiming transfer.",
        bottom=460,
    )
    p.section(487, "Inputs and scope")
    p.para(
        512,
        "These historical tests used public data without an independent custodian. The archived bytes contained the ranges during local issue. The sign reader skipped their numerical interpretation. Automatic trace selection can couple the signals. Independent code checked the same recordings.",
        bottom=562,
    )
    p.note(
        594,
        "Credit Shibaji Chakraborty, the Alpena and Millstone Hill teams, USSF SSC NEXION and program manager Annette Parsons, the Lowell GIRO Data Center, pi-tgo and Tromsø Geophysical Observatory at UiT. The project has not received observatory endorsement.",
        638,
    )
    p.link(
        660,
        "Reinisch and Galkin (2011), Global ionospheric radio observatory, doi 10.5047/eps.2011.03.001",
        "https://doi.org/10.5047/eps.2011.03.001",
    )
    p.link(
        681,
        "GIRO resource record    /    SPASE SMWG Observatory GIRO",
        "http://spase.info/SMWG/Observatory/GIRO",
    )
    p.refs(
        "Record and reveal your own predictions",
        NOTES + "docs/trace-reader.md",
        "Reproduce the study and check data credits",
        NOTES + "docs/reproduce.md",
    )


def build(path):
    if path.exists():
        raise FileExistsError(path)
    p = Report(path)
    for page in (front, measure, transfer, loss, panels, high, recovery, remote):
        page(p)
    p.c.save()


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("out", type=Path)
    build(cmd.parse_args().out)
