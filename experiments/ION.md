# Register 012 · Does a low-cost sounder predict an independent station?

**Question.** When a Scranton measurement leads to a higher clipped forecast for a given overnight UTC slot than on another date, will the next Digisonde measurements at Millstone Hill also tend to be higher? We make numerical predictions before acquiring either held reference station. The primary statistic compares forecasts made at the same clock time on different dates. A separate timing test asks which of three upcoming windows will have the highest reading.

**Scope.** This is a retrospective test of transfer across sites and equipment. All upstream files were public. The test measures the order and size of the next ionosonde readings. Regional changes in electron density, changes in actual height, mode switches and changing detection probability can affect the result. A correct order or peak does not establish a traveling ionospheric disturbance. There is no outside data custodian.

[Model and bounds](../docs/ion-method.md) · [Pinned inputs](ion.json) · [Issue procedure](ion.py) · [Reader](../src/closure/soundings.py) · [Scoring](ion_score.py)

## What was available

Use the [HamSCI archive at f522da8](https://github.com/HamSCI/hamsci_ionosonde/tree/f522da801f468718447d0d2e17d73c7445779013) from **6 February through 6 March 2026** inclusive. The two data products are the Scranton chirp result files and GIRO summaries containing Alpena (AL945) and Millstone Hill (MHJ45). These are processed measurements. Closure has no raw voltage for this experiment. The upstream [instrument description](https://www.hamsci.org/publications/2026/a-low-cost-low-power-chirp-ionosonde-for-studying-the-ionospheric-impacts-of), file formats, code, file names, sizes and identifiers were available. The transmitter operation belongs to the original experiment. Closure is a receive-only analysis.

1. Develop on all nine common dates from 6 to 14 February, with all three instruments available. The earlier GIRO-only file on 5 February is outside the common calendar. No subsequent data rows were examined at this stage. File sizes were visible, including indications of missing days or duplicated rows.
2. Publish the rules, code, calendar, clock template, training summaries, hashes and practice scores as `methods-012` before obtaining either product on 15 February through 6 March. Verify the public commit, tag, tree and method identity. Keep the 20 later station days in the denominator even if files are empty.
3. Obtain only the 20 later Scranton files. Generate every numerical prediction and abstention including all daily gaps. Publish `predictions-012` before downloading the 20 later GIRO files. Verify the public predictions, receipt, tree and absence of those files in the local source directory.
4. Recompute all issued records and the CSV and check the two SHA-256 receipts before fetching any held reference. Only then acquire and score the two independent stations. Report every primary and named secondary result. Preserve the original tags if any method needs amendment. The prediction clock in a row concerns source sample times. The publications are batch historical replays.

## What we tried during development

On development days the two products contained duplicate timestamps. We compared 30, 60 and 90 minute windows, one or multiple detections, a range of leads from 7.5 through 37.5 minutes, low and high bands, specific channels, echo availability, proximity to the lower cutoff, numerical height and three target quantities. We looked at same-UTC ranks, ordinary and time-centred correlations, several shrinkage factors and errors with a training day omitted. No development statistic is confirmatory.

The final in-sample calculation uses one reference for all nine development days. At Millstone Hill the low-band estimate gave 185 correct, 92 reversed and two tied orders among 279 pairs. Inverse detection fraction scored 66.85%, close to the height score of 66.67%. At Alpena the height score was 66.79%, against 52.61% for inverse occurrence. The 90-minute change comparisons scored about 60.85% and 68.26%. The timing method placed the highest of three blocks correctly 37 of 69 times at Millstone Hill. Multiple searches informed these choices.

## Fixed acquisition and reduction

Use the two original headers. Interpret times without offsets as UTC. Convert offset-aware times to UTC. Reject malformed rows. Ignore records belonging to a different date. The unit of the Scranton file is a whole second and frequency. Collapse exact copies and copies that decode to the same integer delay. A false detection flag requires a blank height. A true flag requires a finite height consistent to within one millionth of a delay tick with a tick from 300 through 585. Withhold conflicting or inconsistent keys and report counts. A blank day is an absence of measurements. The [sampling argument](../docs/ion-method.md) explains these limits. Any observation outside this lattice challenges the acquisition model and must be reported.

* The primary low band runs from 3.500 to 3.600 MHz inclusive. Issue at 01:00, 01:30, …, 12:00 UTC, 23 times per day. The second band runs from 7.000 to 7.100 MHz, with 21 issues per day from 13:00 through 23:00 at half-hour steps. Use these labels irrespective of actual illumination.
* For each slot use only the preceding hour, including its left endpoint and excluding the issue time. Require two valid echoes separated by at least 150 seconds. Take the median delay over all detections in that band, in km. Count the fraction of attempts returning an echo as a competing predictor. Missing observations contribute to neither count. A reported non-detection is an attempt.
* GIRO rows must be at an exact UTC multiple of 450 seconds after midnight. Collapse duplicates of the same selected data. Withhold conflicts, incomplete triples and unknown stations. Use finite `hF2` and `hmF2` from 100 to 650 km and `fof2` from 1 to 25 MHz. Require a confidence score from 60 through 100. Repeat the low-band rank at minimum scores of zero and 80. These are sensitivity checks, with no guarantee of error-free scaling.
* The target at a slot is the componentwise median of at least two complete, eligible profiles at **+450, +900 and +1,350 seconds**. This enforces a nominal source lead above 7.5 minutes. The data products cannot establish processing latency, instrument clocks or whether a source row would actually have been available by issue. The two target series are scored separately.

## Predictions and rivals

For each slot, centre both the source and the three targets on their own development-day median. With fewer than three supported days use the median of daily medians within one half-hour on either side, stopping at the band boundary. Use one vote per development date. No reference on any later date enters a forecast.

Clip the source departure to ±60 km. Add 0.30 times that departure to the clock value of `hF2`, 0.40 times to `hmF2` and subtract 0.0075 MHz per km from the `fof2` reference. This mixed model allows a real displacement and additional group retardation closer to cutoff. Coefficients were chosen using development results. Keep both stations' predictions, even on days with little reference support. Round published values to nine places after the decimal before scoring. Compare forecast peak heights and decimal target medians at that same precision, rounding halfway cases to even. Apply the 15 km and rival thresholds in integer units. The extra digits enable exact replay of ties.

## Primary decision

Use **MHJ45, low band, hF2**. For each UTC slot compare every unordered pair of distinct held dates with two issued forecasts and two supported targets. Count one point for matching order, half for a tie on either side, zero for reversed order. Sum over all slots and divide by the total number of scored pairs. A fixed UTC clock model always scores 1/2. Clipping can tie genuinely different Scranton heights. Report the corresponding order from the unclipped heights separately, with the same sign convention and support. The 460 issue slots represent 20 days, with overlapping hour windows. The pair count is not an independent sample size.

For each circular shift from 1 through 19, reassign complete source dates to target dates, keeping time of day fixed. For shift $j$ on target day $i$ use the forecast on day $(i+j)$ modulo 20. Compare true and shifted ordering on the **same date pairs**, requiring eligible observations and both source assignments at each endpoint. Use shifts with at least 100 common pairs.

Adequate support requires at least 110 scored slots, 300 scored pairs, 12 dates with at least four scored slots each, 40 within-half pairs in each consecutive ten-day half, and 12 eligible shifts. If any requirement fails, report insufficient support. Otherwise require all three conditions.

1. Overall order score at least 0.58.
2. Each ten-day half scores strictly above 0.50 when pairs are formed only within that half.
3. The true assignment beats the shifted score by more than $10^{-10}$ on at least four fifths of eligible rotations.

Rotation checks diagnose timing dependence. They are not randomization probabilities. No time-exchangeability assumption, significance claim or independent weather replication is implied.

## Detector prediction

With the prepared source schedule the development data showed 36 unique detections at exactly 300 samples. On the held Scranton records predict zero finite positive detections outside the 300 to 585 integer lattice at the stated tolerance, at least 500 unique detections in all, and at least one at the exact lower floor. This concerns the stored height encoding and the selection rule. If either missing-flag inconsistencies or ambiguous keys occur report them separately. Outside-grid heights falsify the exact lattice prediction even when withheld by the height estimator. If fewer than 500 supported echoes remain the frequency of floor hits is inconclusive.

## Separately reported checks

* **Remote replication.** Apply the entire primary rule at AL945. A positive result on the primary alone cannot imply replication. Compare the higher band and all three target quantities descriptively. Keep the signs and fitted coefficients fixed.
* **Information in measured heights.** On the primary and replication pairs, require the height score to exceed the score of inverse detection fraction by more than two percentage points for a claim of improvement on occurrence. Greater detection fraction predicts higher `fof2` in its descriptive comparison. For a claim of absolute benefit over the clock, require over 5% lower mean absolute error on paired slots. Both require at least 110 scored slots and 300 pairs. Give the errors after falling back to clock on non-issues and on the subset with target history at −1,350, −900 and −450 seconds, using the same two-of-three rule. The latter comparator has extra data.
* **Change over 90 minutes.** Within each date subtract the earlier raw Scranton low-band median from its value 90 minutes later. Round changes to six decimal places. Compare their order across dates for each fixed pair of times. Do the same for changes of the corresponding later `hF2` measurements. This cancels both a constant offset by day and a repeatable daily curve. Require 100 complete comparisons across at least ten dates with changes, and a score strictly above 0.55. The changes are formed from two earlier-issued estimates. This is a separate observable from a single-issue 90-minute forecast.
* **Time of a high reading.** For the first 21 low-band slots, forecast which of the next three nonoverlapping target blocks will have the greatest `hF2` value. Use the corresponding clock predictions, adding the **current** clipped departure times 0.30, 0.15 and 0.075. Never use a later Scranton sample. Break forecast ties earlier. All three observed blocks must qualify. Require a unique maximum and a range of at least 15 km. Predict the slot correctly on at least five percentage points more cases than the best of the clock-only peak, the middle block and the best fixed slot chosen on the answers. Require 70 paired cases per station. This is timing of a profile maximum, without assigning a source or a traveling front.
* **Selection.** Recount after every deletion of one and two dates. Compute sharp order limits over missing target values at issued slots and name a missing target whose recovery gives the best guaranteed reduction in range. [The calculation](../docs/ion-method.md) allows any rank, including ties. The per-slot limits for the 90-minute changes do not enforce joint consistency across overlapping differences. Their sum is an outer bound.

[Provider references and terms](../docs/ion-method.md#sources-and-scope) · [Pinned manifest](ion.json)
