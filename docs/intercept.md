# Can the same range correction travel twice?

A fixed receiver delay should leave a trace in **two different comparisons** of three echoes. We estimated that delay on other frequencies and the opposite polarization label. We then committed our forecasts for the next range window.

**Both tests failed.** From the first gate the correction beat no correction on 20 of 26 files. It beat the fixed alternative on 14. It needed 15. From the middle gate it beat the same fixed alternative on nine. No rule changed after the reveal.

[Experiment](../experiments/INTERCEPT.md) · [Forecasts](https://github.com/nazeeh111/Closure/tree/predictions-025a) · [Scores](../evidence/intercept-outcome.json) · [Independent recount](../experiments/intercept_check.py) · [Run it](reproduce.md#repeat-the-third-gate-test)

## What would a constant delay do?

Suppose one round trip contributes 350 km of apparent range and the receiver adds 5 km once. Three successive returns would appear at 355, 705 and 1,055 km. Twice the first measurement minus the second gives 5 km. Three times the second minus twice the third gives the same 5 km.

Call the measured locations $a,b,c$. The [earlier test](ladder.md) predicted the separation between two polarization labels. This one predicts the **absolute** position $c$ for one label. The gates are 180–440, 440–890 and 890–1,320 km, each excluding its right endpoint. These gates can pick up different layers or skip a reflection. We never use the forecast to choose the measured echo.

Estimate a correction $D$ by taking the median of $2a-b$ on at least ten eligible donor frequencies. Donors always have the other channel label and opposite rank parity. That means neither the target's exact frequency nor its label contributes a numerical calibration reading. The two forecasts are

$$
c_{\rm first}=3a-2D,\qquad c_{\rm middle}=(3b-D)/2.
$$

A single constant delay would enter the first formula four times as strongly as the second. Each also magnifies noise in its input. A stable error in locating only the first echo, for example, can affect $2a-b$ while leaving $3b-2c$ unchanged.

## What was known?

Files 32–132 were already on disk from [register 024](../experiments/LADDER.md). The first two windows had been used. Whole compressed arrays had been decoded, but measurements in the upper window had not been studied. After [publishing register 025](https://github.com/nazeeh111/Closure/tree/predictions-025) we checked [its public copy](../evidence/intercept-readback.json), produced [the forecast hashes](../evidence/intercept-issued.json), published those and verified [the second receipt](../evidence/intercept-issued-readback.json) before computing the upper locations. This is a software-separated retrospective test in known files. It has no independent data custodian.

Only 53 of 101 scheduled files yielded any forecast. Of 4,589 channel-frequency requests, 2,224 had a middle return within 22.5 km of twice the first. This selection uses middle-gate information even for the first predictor. We measured the upper return in 988 of those cases. Requiring six matches per file left **969 cases in 26 files**. No missing echo counts as correct.

## The two scorecards

The error column gives the median across files of the median absolute error in each file. Hits count channel-frequency cases. The last three columns compare the learned correction with each alternative by file. Ties did not count as wins. The learned rule needed at least 15 wins per registered rival and error at most 10 km.

| Input and correction | Error in km | Within 5 km | Learned wins | Ties | Learned losses |
|---|---:|---:|---:|---:|---:|
| First, learned | 6.875 | 492 | — | — | — |
| First, none | 10 | 290 | 20 | 0 | 6 |
| First, reverse sign | 17.5 | 66 | 24 | 0 | 2 |
| First, fixed −2.5 km | 6.25 | 480 | **14** | 7 | 5 |
| Middle, learned | 5.15625 | 542 | — | — | — |
| Middle, none | 5 | 559 | **13** | 2 | 11 |
| Middle, reverse sign | 5.3125 | 502 | 18 | 0 | 8 |
| Middle, fixed −2.5 km | 4.6875 | 541 | **9** | 10 | 7 |

The fixed value was the median correction across pilot requests. Giving every file one vote differs from counting hits across all cases, and the median of paired gains need not equal the difference between the two separate medians. For example, on the first gate the learned rule won more files than it lost against the fixed control, yet that control had the lower overall median error. The numerical grid comes from the source and exact median operations. It implies no sub-metre ranging accuracy.

### What did the extra measurement buy?

On the same cases, using the middle reading alone with no correction achieved **559** hits within 5 km. The first learned forecast achieved 492 and won nine files against that simple middle rule, tied two and lost fifteen. Taking half of the learned correction from the first gate gave 476 hits. Extrapolating the last spacing, $2b-a$, gave 529. These comparisons were specified as challenges with no decision threshold.

### How much did the selection matter?

| First-gate rule evaluated on | Requested | Measured | Scored | Files | Learned error | Raw error |
|---|---:|---:|---:|---:|---:|---:|
| Passed middle check | 2,224 | 988 | 969 | 26 | 6.875 km | 10 km |
| Outside check | 2,365 | 436 | 381 | 21 | 55 km | 67.5 km |
| All requests | 4,589 | 1,424 | 1,396 | 31 | 10 km | 11.25 km |

The six-match minimum was reapplied separately. The scored rows do not add up across groups. Very large errors outside the middle check make return identification a serious constraint. Even inside it, shared donors, frequency selection, missing echoes and reused sites limit interpretation. The two comparisons are statistically related. Their ingredients already satisfy $3(2a-b)+(3b-2c)=2(3a-c)$ at any one channel and frequency.

## What is left unresolved?

The data show a useful improvement over a simple tripling rule on the supported sample. They do not justify using a learned constant as a calibrated hardware delay. A strong alternative is to retain the middle measurement and predict one and a half times that value. A controlled delay inserted into the receiver on both polarization paths, together with an independent check of the echo order, could test the calibration interpretation directly.

Using multiple reflections to check the zero of an ionosonde is an established method. The [ionogram interpretation handbook](https://data.ngdc.noaa.gov/instruments/remote-sensing/active/profilers-sounders/ionosonde/documentation/UAG_23A_indexed.pdf#page=37) addresses equipment and amplitude effects. The [URSI guide](https://www.ursi.org/files/CommissionWebsites/INAG/uag_93/UAG_93_indexed.pdf#page=94) discusses the comparison of multiple reflections. We tested the transfer of an inferred correction to another channel, different frequencies and an unused return window.

The soundings come from the Lowell GIRO Data Center and participating observatories through Berngardt and Ponomarchuk's collection. [Data terms, source revision and full acknowledgments](../experiments/LADDER-CREDITS.md)
