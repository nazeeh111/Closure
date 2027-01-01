# Register 022 · Does an 84 Hz difference become 42 Hz on a lower band?

A pair of radios can disagree because of a fixed offset in hertz or a fractional frequency error that grows with the tuned frequency. A single narrow band cannot separate the possibilities. Here a 14 MHz measurement selects a **different** band and two actual receivers for which those explanations and zero offset all predict disjoint sets of integer answers.

A linear calibration with both intercept and slope is standard in [WSJT-X, section 14.1](https://wsjt.sourceforge.io/wsjtx-doc/wsjtx-main-2.7.0.html). We test the pure limits and zero on archived amateur reports. These are effective frequency laws. Even a scaled answer could be due to propagation, shared software or a combination of effects. Without hardware records and a physical reference we cannot attribute it to a crystal.

## Public separation

Use [the same WSPR archive](burst.json) as [021](BURST.md). Its structure and counts by date, development observations from 1–7 February 2023, and the 14 MHz records of 8–15 February are known. We hold the other bands' frequency values from **8–15 February**. This is field-level software separation in an already downloaded CSV. Frequencies were public upstream. There is no external custodian.

On development days we used 1–2 February for initial history. We tried age windows of 20, 60, 180 and 1,440 minutes, preference for largest or freshest contrast, error allowances of one and two hertz on differences, selection with and without a zero alternative, and several ways to count distinct pairs. The score for the first observation of each pair across all bands was 26 of 36 for the scaled law. This sample informed design.

* Publish the plan, implementation and pilot at `predictions-022` and read them back before extracting the held topology for the trial.
* Use target time, band, reporting labels and availability only. Use the 14 MHz donor including prior observations from 021. Issue the three numerical answer sets for every selected case at `predictions-022a` before interpreting any new target frequency. Check the annotated tags, trees, hashes and public prediction bytes.
* Convert only the selected two frequencies for each issued burst and score their difference. Do not use signal strength, station coordinates, drift fields, or any measurements for 16 February. No callsigns, locations or fine timestamps in the published results.

## The competing laws

Work in hertz. Require band code 14 for the donor and report code 1 on all bands. The following fixed representative frequencies in units of 100 Hz define the test. They are computational reference values, not recommended dial settings. Donor 140971. Alternatives for band codes 3, 7, 10, 18, 21, 24, 28 and 50 respectively are 35701, 70401, 101402, 181061, 210961, 249261, 281261 and 502945.

Take the most recent strictly earlier slot where the same receivers heard the same 14 MHz transmitter. Use their signed difference in reported frequency. With several common bursts in that slot take the median. Orient the pair so this difference $d$ is positive. Require age at most 60 minutes. Let $s$ be the new reference frequency divided by the donor reference frequency. Assume each **difference** has up to 1 Hz of error, the combined allowance for two readings each reported to the nearest hertz. Allow no other change for these idealized explanations.

| Hypothesis | Integer answers allowed for the new same-burst difference |
|---|---|
| Scaled | Integers in $[s(d-1)-1,s(d+1)+1]$ |
| Fixed | Integers in $[d-2,d+2]$ |
| Zero | Integers from −1 to 1 |

These are feasibility sets. They have unequal widths. This is not a likelihood test. Downward transfer gives the scaled law a narrower window. An answer outside all sets counts against every model. There is no replacement measurement.

## Which comparisons count

Use exact UTC even minutes. One burst means one time, band and transmitter label. Drop every repeated receiver key within such a burst. Process times in increasing order, then bands numerically, then transmitter labels lexicographically. For every available target burst with at least two receivers, enumerate all unordered receiver pairs with recent donor data.

Only allow pairs whose three integer sets are pairwise disjoint. Prefer the largest absolute donor difference, then the freshest donor slot and finally the lexicographically largest sorted receiver pair. Issue at most one comparison per target burst. Selection never uses the new frequency. The issued positive donor contrast is stored doubled, allowing exact half-integer medians.

The **primary analysis** uses only the first selected observation of each unordered receiver pair across all dates, bands and transmitters. Repeated observations of a popular pair supply no further primary votes. Also show the first per pair per band per day, and every issued case, descriptively.

## Decision

Require 16 distinct primary pairs, nine distinct receiver labels and at least two target bands with three or more primary pairs each. Otherwise label the result insufficient. To pass, all of the following must hold.

1. At least 60% of primary results fall in the scaled set.
2. That fraction exceeds each competitor by at least 20 percentage points.
3. Delete every primary comparison incident on any **one** receiver label, keeping the selection fixed. For each such deletion there must remain at least one comparison. At least half the answers must still favor scaling, and scaling must strictly beat both alternatives.

Score everything even if the test fails. Distinct pairs may share an endpoint, transmitting station, clock, time or path. This experiment concerns deliberately selected cases with large disagreements. It is not a prevalence survey, a test of a universal oscillator law, or a demonstration of atmospheric Doppler.

## Reproduction

Run `python -m experiments.transfer_study pilot`, `plan`, `issue` and `reveal` using the same module. Each accepts `--offline`. Source, upstream credit and exposure for the donor experiment are in [021](BURST.md) and [NOTICE](../NOTICE.md#wspr-spots). Forecast input hashes and timestamps accompany the two public stages.
