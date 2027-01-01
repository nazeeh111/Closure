# One radio is missing. What frequency did it report?

Two receivers can hear the same transmission and disagree by 80 Hz. Without a trusted receiver, can the rest of the network predict the number one receiver wrote down?

**Yes, usually, on these links.** On 1,676 held readings where both methods used exactly the same comparison receivers, a recent calibration came within 1 Hz **1,628 times**. Keeping the first week's offsets fixed worked **1,221 times**. The gain appeared on all eight test dates. A separate test using only simultaneous readings missed its registered requirement for interval coverage.

[Protocol](../experiments/BURST.md) · [2,572 forecasts issued before the reveal](https://github.com/nazeeh111/Closure/blob/predictions-021a/evidence/burst-issued.json) · [All scores](../evidence/burst-outcome.json) · [Independent check](../experiments/burst_check.py) · [Reproduce](reproduce.md#repeat-the-wspr-test)

## Real transmissions and missing corners

The archive contains WSPR spots, short reports of successful reception. On 8–15 February 2023 we found 26,040 eligible 14 MHz reports in 4,869 UTC slots. At most one report was hidden per slot. The 2,572 slots with enough overlap yielded two separate experiments. We never trained a later prediction on a held reading. Transmitter, receiver and burst membership were known. We were predicting the value recorded on an existing report. Missing decodes and future arrivals were outside this test.

The [protocol commit](https://github.com/nazeeh111/Closure/commit/90a009403efff33c3093957e78f2356d2f670a7b) preceded interpretation of the later records. The [numerical issue](https://github.com/nazeeh111/Closure/commit/8625a461e58e9d32e8a2119b8330d16bb3933a21) preceded conversion of the target frequencies. See [first readback](../evidence/burst-readback.json) and [second readback](../evidence/burst-issued-readback.json). The public CSV was already on disk. The separation was enforced by software without independent custody. All method choices used the first seven days, including 29,774 training reports on this band.

## The calibration test passed

Call two listeners A and B. On a previous burst, subtract B's reading from A's. That difference includes whatever made A report higher or lower than B. If B hears a new burst, add the old difference to its new reading. The unknown transmitted frequencies of the two bursts may be completely different. Repeat across available peers and take the median.

The 1,874 cases below had no simultaneous four-corner measurement. The score counts errors of 1 Hz or less. The confidence one can put in each estimate depends on how recently the two receivers heard a common signal.

| Estimate | Hits | Hit rate |
|---|---:|---:|
| Uncorrected peer median | 524 | 28.0% |
| First-week pair medians | 1,290 | 68.8% |
| Latest calibration of each peer, all ages | 1,745 | 93.1% |
| Latest calibration, within six minutes of the freshest | **1,783** | **95.1%** |
| Just the freshest calibration time | **1,783** | **95.1%** |

The six-minute rule passed every registered comparison. It tied the simplest time selection. They disagreed on twelve hit decisions, six each way. There is no evidence here to favor the six-minute allowance over that simpler choice. When no contrast was available the predictor fell back to raw peers. That happened five times with the rolling history and 105 times with the training history.

### Same peers, different ages

To eliminate any advantage from adding calibration partners, use only peers present in both histories, with updated contrasts within three hours. Keep those within six minutes of the most recent such calibration. Compare fixed and updated on exactly these peers. This was a separate registered check.

| February | Eligible | First week | Updated | Additional hits |
|---|---:|---:|---:|---:|
| 8 | 192 | 146 | 186 | 40 |
| 9 | 139 | 96 | 134 | 38 |
| 10 | 177 | 122 | 172 | 50 |
| 11 | 226 | 144 | 221 | 77 |
| 12 | 231 | 154 | 226 | 72 |
| 13 | 261 | 212 | 256 | 44 |
| 14 | 258 | 216 | 253 | 37 |
| 15 | 192 | 131 | 180 | 49 |
| **Total** | **1,676** | **1,221** | **1,628** | **407** |

**434** misses became hits. **27** hits became misses. Both methods succeeded 1,194 times and both missed 21 times. The 24.3 percentage point gain is a finite-sample comparison. Repeated receivers and shared bursts make the rows dependent.

In an [after-reveal sensitivity check](../evidence/burst-details.json), 47 of 67 target labels gained hits, four lost hits, and 16 tied. Rank the labels by net gain. The largest contributes 56. Removing all targets for the first 41 still leaves a one-hit lead. Removing 42 can erase it. This filters the published scores while keeping forecasts fixed. It does not simulate a deployment in which those radios also disappear from the calibration network.

## The simultaneous interval test failed

When both A and B heard two transmitters X and Y at the same time, three reports predict the fourth. Estimate A's reading of X by taking B's reading of X and adding the simultaneous A-minus-B contrast on Y. An additive receiver error cancels, even if every radio changed its offset since the previous slot. For several possible paths use the median prediction.

This method came within 1 Hz on **686 of 698** held readings (98.3%). The raw peer median got 199 and the static control got 557. We separately predicted *every* integer reading compatible with the entire simultaneous graph when each observed frequency can differ by up to half a hertz from a sum of burst and receiver terms. The assumption models ideal rounding. The archive provides no such guarantee.

Only **689 of 698** held readings fell in those intervals. The registered 99% requirement needed 692. Four slots were inconsistent even before adding the target and five more became inconsistent when it was added. Empty predictions count against coverage. We keep all nine. The registered decision is a miss.

### What the nine exceptions tell us

Around any rectangle, take the difference between receiver contrasts for the two transmitters. In an additive model the result is zero before report error. Four errors of at most half a hertz can produce at most 2 Hz of disagreement. A 100 Hz discrepancy would require at least one error of 25 Hz, even if spread as evenly as possible. Potential assignments attain the bounds below on the complete graphs. These numbers describe the fitted model's error. They do not locate a defective radio.

| Absolute rectangle discrepancy | Slots | Smallest uniform per-report error |
|---|---:|---:|
| 3 Hz | 5 | 0.75 Hz |
| 4 Hz | 2 | 1 Hz |
| 50 Hz | 1 | 12.5 Hz |
| 100 Hz | 1 | 25 Hz |

[Each full graph](../evidence/burst-details.json) would admit a half-hertz explanation after omitting a single report. In every case at least two different omissions would work. An equipment change, frequency selection, messages from different transmitters using one identifier, propagation effects, or decoder behavior could each break the assumptions. The held data do not establish which happened.

## What was measured

The experiment measures the predictability of **relative reported frequency** despite large and changing offsets. A recent pair contrast can carry changing site bias, path Doppler, receiver behavior or shared processing. The link data alone cannot separate those effects. The receivers are real. Their price, models, calibration history and exact locations of reflection are unverified. A fixed reference tone recorded alongside the sky signal and synchronized raw voltages at several receivers would help test an oscillator explanation.

Credit [jnthek's WSPR analysis archive](https://github.com/jnthek/wspr-analysis/tree/69b326a5506dcff0c462e75aba1689b249e5be7c), WSPRNet and the contributing radio operators. [WSPR Live](https://wspr.live/) explains reporting caveats and the [WSJT-X guide](https://wsjt.sourceforge.io/wsjtx-doc/wsjtx-main-2.7.0.html) describes frequency calibration. We publish derived comparisons without station identifiers, positions or a list of individual target frequencies.
