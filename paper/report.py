"""Typeset the research note from published summaries. Run from the source checkout."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/nazeeh111/Closure"
SITE = "https://nazeeh111.github.io/Closure/"
INK, BLUE, GRAY = "#141c26", "#2753a8", "#495665"
GRID, SKY, ICE = "#d0d7e0", "#e9f0fb", "#f3f5f8"
REG, BOLD, MONO = "Geist", "Helvetica-Bold", "Courier"
W, H = letter
X, R = 46, W - 46
WIDTH = R - X


def load(name):
    return json.loads((ROOT / "evidence" / (name + ".json")).read_text())


class Paper:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        pdfmetrics.registerFont(TTFont(REG, str(ROOT / "src/closure/view/Geist.ttf")))
        self.c = Canvas(str(path), pagesize=letter, invariant=1, pageCompression=1)
        self.c.setCreator("Closure research tools")
        self.c.setAuthor("Closure contributors")
        self.c.setTitle("Closure | Separating receiver drift from sky motion")
        self.c.setSubject("Paired HF recordings, disturbance forecasts and observation design")
        self.p = 0

    def line(self, x, y, x2, y2, color=GRID, weight=0.65, dash=None):
        c = self.c
        c.setLineWidth(weight)
        c.setStrokeColor(HexColor(color))
        c.setDash(dash or [])
        c.line(x, H - y, x2, H - y2)
        c.setDash([])

    def rect(self, x, y, w, h, color=ICE):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H - y - h, w, h, stroke=0, fill=1)

    def dot(self, x, y, r=2.6, col=BLUE):
        self.c.setFillColor(HexColor(col))
        self.c.circle(x, H - y, r, stroke=0, fill=1)

    def text(self, x, y, s, size=10, face=REG, color=INK, pos="left", w=None, href=None):
        c = self.c
        s = str(s)
        if face == REG:
            widths = pdfmetrics.getFont(REG).face.charWidths
            missing = {ch for ch in s if ord(ch) not in widths}
            if missing:
                raise ValueError(f"Missing font characters {missing}")
        width = pdfmetrics.stringWidth(s, face, size)
        x -= width * {"left": 0, "middle": 0.5, "right": 1}[pos]
        if x < 24 or x + width > W - 24 or (w and width > w + 0.1) or y >= H - 15:
            raise ValueError((self.p, x, y, s, width, w))
        c.setFont(face, size)
        c.setFillColor(HexColor(color))
        c.drawString(x, H - y, s)
        if href:
            c.linkURL(href, (x, H - y - 2, x + width, H - y + size), relative=0, thickness=0)

    def para(self, y, s, x=X, width=WIDTH, size=10.6, leading=15, color=INK, bottom=735):
        row = ""
        for word in s.split():
            trial = f"{row} {word}".strip()
            if pdfmetrics.stringWidth(trial, REG, size) > width:
                self.text(x, y, row, size, REG, color, w=width)
                y += leading
                row = word
            else:
                row = trial
        if y > bottom:
            raise ValueError(f"page {self.p}, {y} > {bottom} for {s}")
        self.text(x, y, row, size, REG, color, w=width)
        return y + leading

    def start(self, sec, title, deck):
        if self.p:
            self.c.showPage()
        self.p += 1
        self.c.bookmarkPage(str(self.p))
        self.c.addOutlineEntry(title, str(self.p))
        self.text(X, 38, "Closure", 15, BOLD, BLUE, href=URL)
        self.text(X + 72, 38, "RESEARCH NOTE    /    0.1.0", 8.6, BOLD, GRAY)
        self.text(R, 38, sec.upper(), 8.8, BOLD, INK, "right")
        self.line(X, 50, R, 50, INK, 0.9)
        self.text(X, 92, title, 26.5, BOLD, w=WIDTH)
        self.para(120, deck, size=12.5, color=GRAY, leading=17, bottom=158)
        self.line(X, 745, R, 745)
        self.text(X, 762, "github.com/nazeeh111/Closure", 9, REG, BLUE, href=URL)
        self.text(R - 98, 762, "27 DEC 2026", 8.2, BOLD, GRAY, "right")
        self.text(R, 762, f"{self.p:02}   /   07", 9.2, BOLD, INK, "right")

    def section(self, y, s):
        self.text(X, y, s, 14.4, BOLD)

    def table(self, y, cols, rows, step=23):
        self.rect(X, y - 15, WIDTH, step, SKY)
        for i, row in enumerate(rows):
            for (x, width, pos), value in zip(cols, row, strict=True):
                self.text(
                    x, y, value, 9.3 if not i else 10.1, BOLD if not i else REG, INK, pos, w=width
                )
            self.line(X, y + step - 15, R, y + step - 15)
            y += step

    def link(self, y, s, href):
        self.text(X, y, s, 9.5, REG, BLUE, w=WIDTH, href=href)


def lag_plot(p, x, y, day, offset):
    d = load(day)
    p.text(x, y, "May " + day[-2:], 12, BOLD)
    p.text(x + 246, y, f"{d['envelope_blocks']} / 48 blocks supported", 9.1, REG, GRAY, "right")
    x += 24
    y += 17
    width, height = 211, 118

    def pt(h, lag):
        return x + h * width / 24, y - lag / 16 * height

    p.rect(x, y, width / 12, height, SKY)
    for v in (0, -4, -8, -12, -16):
        u, b = pt(0, v)
        p.text(u - 7, b + 3, str(v), 8.7, REG, GRAY, "right")
        p.line(u, b, u + width, b)
    for h in (0, 6, 12, 18, 24):
        u, b = pt(h, -16)
        p.text(u, b + 14, str(h), 8.7, REG, GRAY, "middle")
    a, b = d["if_initial_lag_s"], d["fixed_initial_lag_s"]
    p.line(*pt(0, b), *pt(24, b), GRAY, 1, [3, 3])
    p.line(*pt(0, a), *pt(24, a - offset * 86400 / (1000 + offset)), INK, 1.35)
    for j, lag in enumerate(d["lag_s"]):
        if lag is not None:
            p.dot(*pt((j + 0.5) / 2, lag), 2.15)


def overview(p):
    p.start(
        "01   /   Receiver timing",
        "Separating receiver drift from sky motion",
        "Two archived 10 MHz recordings share enough fading to test a relative clock law. "
        "Forecasting when a disturbance would reach another station proved much harder.",
    )
    pred = load("forecast")["receiver_transfer"]["prediction_hz"]
    held = [load(f"2024-05-{i}") for i in (10, 11)]
    p.section(182, "The clock prediction for May 2024")
    p.para(
        203,
        f"A +{pred:.3f} Hz difference estimated from April 8 predicts a lag change of "
        f"{-86400 * pred / (1000 + pred):.2f} s per day for a 1 kHz audio intermediate frequency. "
        "We fixed that slope before opening the May data and fitted only a starting lag on each "
        "day. The dots below come from amplitude fluctuations, independently of the phase fit.",
        bottom=252,
    )
    p.text(X, 273, "Lag of the single-band stream relative to the multiband stream (s)", 10, BOLD)
    p.dot(X + 3, 291)
    p.text(X + 12, 294, "Envelope measurement", 9.1)
    p.line(X + 145, 291, X + 163, 291, INK, 1.3)
    p.text(X + 169, 294, "Transferred clock law", 9.1)
    p.line(X + 291, 291, X + 309, 291, GRAY, 1, [3, 3])
    p.text(X + 315, 294, "Constant lag", 9.1)
    p.rect(X + 397, 286, 13, 9, SKY)
    p.text(X + 416, 294, "Calibration", 9.1)
    for j, day in enumerate(held):
        lag_plot(p, X + j * 273, 322, day["day"], pred)
    p.para(
        498,
        "Hours in UTC, 2024. Points mark supported half-hours only. Lines continue through "
        "gaps to show the two predictions. The shaded first two hours fix each intercept.",
        size=9.3,
        leading=12,
        color=GRAY,
        bottom=512,
    )
    p.section(550, "Held observations at W2NAF")
    rows = [("UTC date", "Later blocks", "Clock error*", "Fixed error*", "Split beats", "Control")]
    for d in held:
        rows.append(
            (
                "May " + d["day"][-2:],
                f"{sum(v is not None for v in d['lag_s'][4:])} / 44",
                f"{d['if_test_mad_s']:.3f} s",
                f"{d['fixed_test_mad_s']:.2f} s",
                f"{d['split_near']} / {d['split_eligible']}",
                str(d["split_shifted_near"]),
            )
        )
    p.table(
        580,
        [
            (52, 70, "left"),
            (188, 74, "right"),
            (286, 89, "right"),
            (377, 85, "right"),
            (480, 92, "right"),
            (558, 67, "right"),
        ],
        rows,
    )
    p.para(
        651,
        "* Median absolute lag error on supported blocks. The lag grid is 0.1 s. A smaller "
        "median residual does not imply finer absolute accuracy. Split counts use matched "
        "minutes with multiple carrier peaks. The control shifts one recording by seven minutes.",
        size=9.1,
        leading=12,
        color=GRAY,
        bottom=677,
    )
    p.para(
        706,
        "Both held days belong to the same storm. This evidence supports a relative timing "
        "correction. It cannot identify which clock was wrong or establish a new atmospheric effect.",
        size=10.5,
        bottom=725,
    )


def method(p):
    p.start(
        "02   /   Observability",
        "Which errors can a network remove?",
        "A shift on one path can come from a changing phase path or from either endpoint. "
        "Redundancy determines which combinations survive arbitrary clock errors.",
    )
    p.section(182, "A four-link observation")
    p.para(
        204,
        "For a carrier at frequency f, measure its shift d in the same units. Multiply -d / f by "
        "the speed of light to get an equivalent path rate in metres per second. A positive rate "
        "means a longer phase path for an isolated signal. Refraction changes this rate too.",
        bottom=242,
    )
    p.rect(X, 253, WIDTH, 137)
    x0, x1 = X + 78, X + 216
    for y, label in [(287, "Site A"), (359, "Site B")]:
        p.text(x0 - 14, y + 3, label, 10, BOLD, INK, "right")
        for h in (287, 359):
            p.line(x0, y, x1, h, BLUE if y == h else GRAY, 1.3, None if y == h else [4, 3])
        p.dot(x0, y, 4.5, INK)
    for h, label in [(287, "Radio 1"), (359, "Radio 2")]:
        p.dot(x1, h, 4.5)
        p.text(x1 + 14, h + 3, label, 10, BOLD)
    p.line(X + 307, 271, X + 307, 372)
    p.text(X + 326, 284, "Signed sum", 11, BOLD)
    p.text(X + 326, 309, "A1 - A2 - B1 + B2", 12, MONO, BLUE)
    p.para(
        334,
        "Each site and each transmitter occurs once with each sign. Their fractional "
        "clock errors cancel.",
        X + 326,
        175,
        9.9,
        13.5,
        INK,
        376,
    )
    p.para(
        410,
        "A1 means the rate measured by site A on the first carrier. Add the two solid links and "
        "subtract the dashed ones. Both channels at each site must share a receiver reference. "
        "An error proportional to frequency cancels. A fixed offset in Hz can remain.",
        size=9.3,
        leading=12.5,
        color=GRAY,
        bottom=440,
    )
    p.section(471, "When a receiver drops out")
    p.para(
        492,
        "For each time step, keep the available links. Find all independent combinations "
        "that give zero for every possible set of clock errors. Weight them by measurement "
        "uncertainty, accounting for shared links. Fitting the wave to these combinations gives "
        "the same minimum weighted error as fitting all the unknown clocks alongside it.",
        bottom=545,
    )
    p.para(
        570,
        "With fractional errors, m links, v active endpoints and k connected components, "
        "there are m - v + k independent contrasts. Five actual Grape stations watching WWV "
        "at 10 MHz give five links and six endpoints. Even with 600 valid station-minutes across the "
        "five receivers, the number of simultaneous clock-free contrasts is zero.",
        bottom=620,
    )
    p.para(
        651,
        "If two proposed waves give the same combinations, changing the clocks can make "
        "their original measurements identical. Closure computes the clock changes that "
        "would hide the difference. It then asks which extra observations would make the "
        "two waves easiest to tell apart.",
        bottom=701,
    )
    p.link(
        727,
        "Projection proof, clock variants, ray assumptions and noise model",
        URL + "/blob/v0.1.0/docs/theory.md",
    )


def timing(p):
    p.start(
        "03   /   Falsification",
        "A forecast needs a lead time",
        "A feature can land close to a predicted time and still provide no warning. "
        "Separate spatial interpolation from forecasts issued before the event.",
    )
    stations = load("scores")["station"]
    p.section(182, "A held station in Pennsylvania")
    p.para(
        203,
        "On 15 January 2022, the predictor saw Ohio data only up to 13:10 UTC. A 315 m/s "
        "circular front from Tonga was a preselected hypothesis. The time predicted for node 14 "
        "was nearly 33 minutes after the selected peak in the withheld recording.",
        bottom=243,
    )
    a = stations["2022-01-15 N0000014"]

    def x(t):
        return X + (t - 750) * WIDTH / 60

    p.rect(x(790), 266, R - x(790), 58, SKY)
    p.line(X, 302, R, 302, INK)
    for t in range(750, 811, 10):
        p.line(x(t), 298, x(t), 306, INK)
        p.text(x(t), 322, f"{t // 60:02}:{t % 60:02}", 8.9, REG, GRAY, "middle")
    for minute, label, y, col in (
        (a["observed"]["minute"] + 0.5, "Measured", 282, INK),
        (790, "Issued", 256, GRAY),
        (a["forecast_min"], "Predicted", 282, BLUE),
    ):
        p.line(x(minute), y + 4, x(minute), 302, col, 0.9)
        p.dot(x(minute), 302, 4, col)
        p.text(x(minute), y, label, 10.3, BOLD, col, "middle")
    p.para(
        348,
        "The shaded part is the future at the historical issue time. The forecast was "
        "issued retrospectively against archived inputs. A public digest records the values "
        "before the target was opened for scoring.",
        size=9.3,
        leading=12.5,
        color=GRAY,
        bottom=375,
    )
    p.section(403, "All four daily Grape holdouts")
    rows = [("Day and node", "Error", "Peak vs issue", "Alerts", "Hits", "Midpoint")]
    pulse = load("pulse-scores")
    totals = [0] * 5
    for k, v in stations.items():
        if " N" not in k:
            continue
        day, station = k.split(" N")
        key = f"{day}/{int(station)}"
        meas = pulse[key]["summary"]["solar" if day == "2021-04-07" else "radial"]
        for j, field in enumerate(
            ("alerts", "hits", "midpoint_hits_same_alerts", "events", "blocks")
        ):
            totals[j] += meas[field]
        lead = v["issued_before_label_min"]
        rows.append(
            (
                f"{day}    /    {int(station)}",
                f"{v['forecast_ae_min']:.1f} min",
                f"{abs(lead):.1f} min early" if lead < 0 else f"{lead:.1f} min later",
                str(meas["alerts"]),
                str(meas["hits"]),
                str(meas["midpoint_hits_same_alerts"]),
            )
        )
    p.table(
        434,
        [
            (52, 115, "left"),
            (248, 74, "right"),
            (346, 93, "right"),
            (419, 60, "right"),
            (476, 52, "right"),
            (558, 73, "right"),
        ],
        rows,
        22,
    )
    p.para(
        553,
        "All four measured crests preceded issue. The last three columns "
        "describe a separate test of future peaks. Each of 44 blocks per path used a "
        "90-minute Ohio prefix, followed by a five-minute gap. A hit required a measured event "
        "and a peak within five minutes. The same alerts were timed at the midpoint.",
        size=9.4,
        leading=12.5,
        color=GRAY,
        bottom=596,
    )
    alerts, hits, base, events, blocks = totals
    p.text(X, 630, f"{hits} hits from {alerts} alerts", 17, BOLD, BLUE)
    p.text(R, 630, f"{base} hits at the midpoint", 17, BOLD, INK, "right")
    p.para(
        655,
        f"The event rule fired on {events} of {blocks} blocks. It often picks ordinary "
        "fluctuations. Neither this test nor a 13.7 minute error on a separate N6RFM derived "
        "track in January 2026 supports an early warning claim. These are receiver peaks. "
        "Identifying their source requires independent information.",
        bottom=708,
    )
    p.link(
        728,
        "Issue files, target definitions and individual window scores",
        URL + "/tree/v0.1.0/evidence",
    )


def geometry(p):
    p.start(
        "04   /   Observation design",
        "One period, several directions",
        "Three sites can fit several moving fronts exactly. A receiver chosen for its effect "
        "on that ambiguity can be more useful than one chosen for distance alone.",
    )
    d = load("design")
    worlds = [w for w in d["result"]["worlds"] if w["fraction"] == 0.5]
    p.section(181, "A conditional reconstruction over North America")
    p.para(
        202,
        "The shared harmonic on 15 January 2022 at 18–20 UTC had a period of 56 minutes, "
        "the longest period tested. It explained 24.5% of robust residual variation after "
        "detrending. Assume a single flat wavefront and a reflection point halfway along each "
        "path. Each of these four solutions gives the same three fitted phases.",
        bottom=252,
    )
    p.rect(X, 273, WIDTH, 141, ICE)
    for j, w in enumerate(worlds):
        x = X + (j + 0.5) * WIDTH / 4
        y = 321
        a = math.radians(w["azimuth_deg"])
        dx, dy = math.sin(a), -math.cos(a)
        for i in (0, 1):
            p.line(x - 31 * i, y - 31 * (1 - i), x + 31 * i, y + 31 * (1 - i), GRID)
        p.text(x, 285, "N", 8, REG, GRAY, "middle")
        u, v = x + 30 * dx, y + 30 * dy
        p.line(x - 24 * dx, y - 24 * dy, u, v, BLUE, 1.7)
        for sign in (-1, 1):
            p.line(u, v, u - 8 * dx + sign * 4 * dy, v - 8 * dy - sign * 4 * dx, BLUE, 1.7)
        p.text(x, 372, f"{w['azimuth_deg']:.1f}°", 13.8, BOLD, INK, "middle")
        p.text(x, 389, f"{w['speed_m_s']:.1f} m/s", 10, REG, INK, "middle")
        a, b = w["winding"]
        p.text(x, 405, f"Cycles ({a}, {b})", 8.8, REG, GRAY, "middle")
    p.para(
        433,
        "Bearings are clockwise from geographic north. Arrows show direction only. "
        "Speeds are restricted to 80–1,200 m/s. Adding quarter-path and three-quarter-path "
        f"locations yields {len(d['result']['worlds'])} solutions across three geometries.",
        size=9.3,
        leading=12.5,
        color=GRAY,
        bottom=460,
    )
    p.section(487, "Which sites best separate the cycle counts?")
    p.para(
        508,
        "A measured delay can change by a whole period without changing phase. For two "
        "independent baselines, each integer pair gives a unique horizontal slowness. Speed "
        "limits bound these integers. We enumerate them and test each proposed set of sites "
        "against the hardest pair with different counts, allowing for alternative paths.",
        bottom=555,
    )
    rows = [("Receiver grids", "Receivers", "Worst separation", "Score / site")]
    for b in d["bundles"]:
        rows.append(
            (
                "  +  ".join(b["sites"]),
                len(b["sites"]),
                f"{b['worst_alias_sigma']:.2f} SD",
                f"{b['score']:.2f}",
            )
        )
    p.table(
        594,
        [(52, 193, "left"), (315, 65, "right"), (447, 118, "right"), (559, 100, "right")],
        rows,
        21,
    )
    p.para(
        681,
        "Eleven grids, equal costs and independent 120 s timing scatter per site. Predictions "
        "share uncertainty from the original picks. SD denotes standard deviations. The score is squared separation per site. "
        "The design assumes known timing errors. Routes with the same cycle count may "
        "still need an independent height or direction measurement.",
        size=9.4,
        leading=13,
        color=GRAY,
        bottom=723,
    )


def comparison(p):
    p.start(
        "05   /   Independent checks",
        "Where the explanation breaks down",
        "Agreement in one observable need not extend to another. Missing data can also "
        "remove the very hours that would put a model under pressure.",
    )
    p.section(181, "A radar observed a similar period and a different direction")
    p.para(
        202,
        "Of 80 comparison windows, 16 supported both instruments and seven included a "
        "dominant radar period. During the 18–20 UTC example, SuperDARN Blackstone gave "
        "56.2 minutes and a bearing of 137.1°. The gridded HF fit gave 56 minutes and 205°. "
        "The 68° disagreement, different sampled volumes and HF search boundary prevent "
        "identification of the same front. Only one regional window had two qualifying radars.",
        bottom=269,
    )
    p.section(303, "Activity at a withheld interferometer")
    s = load("external-scores")["sopron"]
    all_s, case = s["period"], s["case_total"]
    p.para(
        325,
        f"From July 2023 through July 2024 the Sopron target was usable for "
        f"{all_s['issued'] - all_s['censored']} of {all_s['issued']:,} predictions. Balanced "
        f"accuracy reached {100 * all_s['balanced_accuracy']:.1f}%, versus a median of 53.3% "
        "under day shifts. Of 39 selected storm hours, only "
        f"{case['issued'] - case['censored']} were usable. None covered May 10–11. "
        "An activity association cannot validate an individual wave’s arrival.",
        bottom=391,
    )
    p.section(421, "Withhold the entire 15 MHz channel")
    p.para(
        443,
        "We predicted simultaneous shifts at 15 MHz from other bands using a response "
        "with constant, linear and inverse-frequency terms. Linear interpolation between "
        "10 and 20 MHz beat both Ohio estimates. Neither G4HZX estimate reached the "
        "registered minimum of 60 paired minutes.",
        bottom=493,
    )
    rows = [("Station", "Input bands (MHz)", "Issued", "Paired", "Model", "Linear")]
    scores = load("band-scores")
    for k in ("N8GA", "G4HZX"):
        for name, label in (("low", "5, 10, 20"), ("high", "10, 20, 25")):
            r = scores[k]["scores"][name]
            rows.append(
                (
                    k,
                    label,
                    r["issued"],
                    r["paired"],
                    f"{r['mae_hz']:.3f} Hz",
                    f"{r['affine_mae_hz']:.3f} Hz",
                )
            )
    p.table(
        524,
        [
            (52, 75, "left"),
            (139, 119, "left"),
            (306, 45, "right"),
            (382, 64, "right"),
            (473, 77, "right"),
            (558, 77, "right"),
        ],
        rows,
        20,
    )
    p.para(
        634,
        "Mean absolute error on the same matched minutes. Ohio data are from 26 July "
        "2024 and G4HZX data from 29 March 2025. Interference and different propagation "
        "paths can masquerade as dispersion.",
        size=9.3,
        leading=12.5,
        color=GRAY,
        bottom=661,
    )
    p.para(
        687,
        "A separate seven-day reference set at W2NAF gives context. From 17 to 24 UTC "
        "median absolute 15 MHz Doppler shifted from 0.204 Hz on quiet May 9 to 1.226 Hz "
        "on May 10. Local magnetic activity also increased. Storm timing alone can explain "
        "their association.",
        size=10.2,
        leading=13.6,
        bottom=730,
    )


def intensity(p):
    p.start(
        "06   /   An intensity measurement",
        "What survives when phase is lost?",
        "Two components can make the received power rise and fall at their frequency "
        "difference. We used that oscillation to predict the spacing of two spectral peaks.",
    )
    score = load("power-scores")
    forecasts = load("power-forecast")["predictions"]
    p.section(181, "Ohio at 3.33 MHz on 26 July 2024")
    p.para(
        202,
        "For each minute, the predictor saw only the power in seconds 0–20. "
        "We published its estimates before calculating either comparison spectrum. "
        "We could score a candidate only when the complex voltage showed two strong peaks. "
        "The left plot checks the same 20 seconds. The right plot checks seconds 40–60.",
        bottom=249,
    )
    case = score["N8GA"]["3.33"]
    for column, name in enumerate(("same", "later")):
        raw = case[name]
        x0 = X + column * 270
        p.text(x0, 275, "Same window" if column == 0 else "Final window", 11.5, BOLD)
        p.text(x0 + 248, 275, f"{raw['hits']} / {raw['paired']} hits", 10.4, BOLD, BLUE, "right")

        def plot(u, i=column):
            return 0.0 + X + i * 270 + 32 + 204 * math.log(u / 0.12) / math.log(4.4 / 0.12)

        def level(v):
            return 410 - 117 * math.log(v / 0.12) / math.log(4.4 / 0.12)

        for v in (0.15, 0.3, 0.6, 1.2, 2.4, 4):
            p.line(plot(v), 293, plot(v), 410, GRID, 0.5)
            p.line(plot(0.12), level(v), plot(4.4), level(v), GRID, 0.5)
            p.text(plot(v), 424, v, 8.4, REG, GRAY, "middle")
            p.text(x0 + 25, level(v) + 2.5, v, 8.4, REG, GRAY, "right")
        p.line(plot(0.12), 410, plot(4.4), 293, INK, 0.8, [3, 2])
        hits = matched = 0
        for pred, y in zip(forecasts["N8GA"]["3.33"], case["labels"], strict=True):
            if "difference_hz" not in (pred or {}) or not (y and y[column]):
                continue
            a, b = pred["difference_hz"], y[column][0]
            good = abs(a - b) <= 0.0375 + 1e-12
            matched += 1
            hits += good
            p.dot(plot(a), level(b), 1.64, BLUE if good else "#9ca4b0")
        assert (hits, matched) == (raw["hits"], raw["paired"])
    p.para(
        447,
        "Horizontal axis, predicted spacing in Hz. Vertical axis, measured spacing in Hz. "
        "Both use logarithmic scales. Dots within 0.0375 Hz are blue. The dashed diagonal "
        "marks exact agreement. The best constant chosen after reveal had 53 and 57 hits.",
        size=9.3,
        leading=12.5,
        color=GRAY,
        bottom=477,
    )
    p.section(508, "A useful signal in a selected subset")
    series = [q for site in score.values() for q in site.values()]
    issued = sum(q["same"]["issued"] for q in series)
    matched = sum(q["same"]["paired"] for q in series)
    p.para(
        529,
        f"Of {issued:,} candidates at two sites and four frequencies, {matched:,} "
        "had a same-window comparison. All six sufficiently supported combinations beat "
        "a constant and a shifted control by at least ten percentage points. Only one passed "
        "the later test. In Ohio an hour-specific constant chosen after reveal scored 95 later "
        "hits, more than the 85 shown above.",
        bottom=596,
    )
    p.para(
        625,
        "In a separate exploratory check at W2NAF on April 8, power in one stream "
        "predicted spectral spacing in the other. For 324 minutes where both timing choices "
        "could be scored, correcting the sample clock raised hits from 134 to 228. "
        "Gain changes, transmitter modulation and interference can mimic the effect. "
        "Power alone cannot assign a sign or a propagation mode.",
        bottom=698,
    )
    p.link(
        727, "Interactive comparison, including bands with too few measurements", SITE + "#spacing"
    )


def last(p):
    p.start(
        "07   /   Replication",
        "A test another team can run",
        "A small group can test a physical distinction even when no individual receiver "
        "can recover the absolute signal. Archive the misses and every missing interval.",
    )
    p.section(180, "Test the clock law with separate equipment")
    p.para(
        202,
        "Record the same time-standard signal at 10 complex samples/s on two chains "
        "sharing variable fading. Obtain a separate calibration interval and publish a signed "
        "frequency difference d in Hz. For a known low intermediate frequency F, the lag "
        "of the second stream in seconds should change at -d / (F + d) seconds per second. "
        "Check the sign convention using a known offset before opening the test interval.",
        bottom=269,
    )
    p.para(
        289,
        "Challenge the prediction with constant delay, carrier-frequency scaling, an "
        "independent local oscillator offset and a seven-minute displacement of one stream. "
        "Preserve firmware, sample-loss indicators and a separate clock reference. The "
        "same fading can reveal time scaling even when the spectral peak is split.",
        bottom=338,
    )
    p.section(368, "Withhold a complete site")
    p.para(
        389,
        "Use simultaneous shared carriers. Deposit a plan, method and numerical forecast "
        "before a second operator reveals the site. Keep samples at and after issue from all "
        "stations out of training. Compare the four-link contrast with common and zero models. "
        "Report positive lead, every abstention, time uncertainty and independent checks.",
        bottom=441,
    )
    links = [
        (
            "Prospective tests for 13 February 2027 and instructions for independent scorers",
            URL + "/blob/predictions-005/experiments/REPLICATION.md",
        ),
        (
            "Historical and prospective forecasts     /     predictions-001 through 005",
            URL + "/tags",
        ),
        ("Theory, source papers and exact acquisition instructions", URL + "/tree/v0.1.0/docs"),
        ("Data identifiers, licensing and source acknowledgments", URL + "/blob/v0.1.0/NOTICE.md"),
    ]
    for i, (s, href) in enumerate(links):
        p.link(466 + 17 * i, s, href)
    p.line(X, 534, R, 534)
    p.para(
        553,
        "Data credit    HamSCI and Grape volunteers, W2NAF, N8GA, G4HZX, the PSWS teams, "
        "Mattaliano and Griffiths, Potter and colleagues, T-FORS and its instrument providers. "
        "Radar comparison derived from Frissell’s SuperDARN MSTID index v1.0.0, CC BY 4.0, "
        "doi.org/10.5281/zenodo.22697960. Code and derived summaries are available via GitHub.",
        size=9.2,
        leading=12.3,
        bottom=594,
    )
    notice = (ROOT / "NOTICE.md").read_text().splitlines()
    credit = " ".join(a[2:] for a in notice if a.startswith("> "))
    assert "SuperDARN" in credit and "AGS-2426201" in credit
    p.para(619, credit, size=8.5, leading=11.6, color=GRAY, bottom=730)


def build(path):
    note = Paper(path)
    for section in (overview, method, timing, geometry, comparison, intensity, last):
        section(note)
    note.c.save()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "output", type=Path, nargs="?", default=ROOT / "output/pdf/closure-research-note.pdf"
    )
    build(cli.parse_args().output)
