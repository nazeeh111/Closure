# When 80 Hz becomes 40 Hz

Two receivers disagreed by **80 Hz** on a 14 MHz transmission. Eight minutes later both heard a 7 MHz signal. Before reading the new frequencies we predicted three disjoint sets of possible differences.

| Assumption | Difference allowed on the new band |
|---|---:|
| Error scales with tuned frequency | 39–41 Hz |
| Error stays fixed in Hz | 78–82 Hz |
| No residual difference | −1 to 1 Hz |

The measured difference was **40 Hz**. That is [the first forecast](https://github.com/nazeeh111/Closure/blob/predictions-022a/evidence/transfer-issued.json). We went on to ask if a whole network could share a calibration. A contradiction emerged that required five different radio comparisons to expose the sharp error limit.

[Protocol](../experiments/TRANSFER.md) · [Results](../evidence/transfer-outcome.json) · [Network mathematics](mesh-method.md) · [Independent verification](../experiments/repair_check.py) · [Try the tool](#try-a-different-reading)

## A prediction on a different band

The [single-band experiment](bursts.md) established that recent relative offsets were useful. But a 14 MHz offset alone cannot tell a fixed frequency error from a fractional one. To separate them, find two receivers that have heard a common burst on 14 MHz within the previous hour. At a new simultaneous transmission on a different band, choose the pair only if the three predicted answer sets are disjoint. Use a one-hertz tolerance on each difference, corresponding to at most half a hertz on each component reading. The algorithm chooses large differences on purpose.

The [public protocol](https://github.com/nazeeh111/Closure/commit/1914e5d8c9045315c11c3517a139cdfe5b02f1cb) preceded access to the new bands' participation. The [numerical forecasts](https://github.com/nazeeh111/Closure/commit/4d4bb61aa2fa63be4b7949fd695317bf8c530468) preceded interpreting the selected frequency values. See the [first](../evidence/transfer-readback.json) and [second](../evidence/transfer-issued-readback.json) checks of the GitHub copies. The same CSV as register 021 was already on disk. Separation was by field in software. The file was public throughout. We used 1–7 February 2023 in development and 8–15 February for scoring.

Each unordered receiver pair contributes **one** primary result, at its first selected burst. The score includes cases that match no model.

| New band | Scaled | Fixed | Zero | Outside all | Total |
|---|---:|---:|---:|---:|---:|
| 7 MHz | 12 | 1 | 1 | 6 | 20 |
| 10 MHz | 21 | 4 | 0 | 10 | 35 |
| 18 MHz | 3 | 0 | 0 | 1 | 4 |
| 21 MHz | 13 | 0 | 0 | 2 | 15 |
| 28 MHz | 1 | 0 | 0 | 0 | 1 |
| **All** | **50** | **5** | **1** | **19** | **75** |

**The registered comparison passed.** Scaling explained 66.7% of the primary answers under this tolerance. After deleting any one of 35 receiver labels and all of its primary comparisons, the smallest fraction was 36 of 59. Scaling always led both alternatives. The first per pair, band and day yielded 153 of 202 scaled matches. Counting all 1,117 selected comparisons would give 1,000 matches. Frequent repeats of the same links make that last figure especially unrepresentative.

These answer sets have different widths. Scaling has a narrower window than fixed offsets when transferring downward, and a wider window upward. We make no claim that a random pair would have the same probability of agreement. Many receivers share a path, time, radio or software. No inference about a specific operator or component is justified.

There is an important limit on the combined interpretation. The following comparison-level model relaxes equality of reused report errors. [Requiring one error per report](shared-errors.md) tightens both initial repairs to exactly half a hertz. A strict error below 0.5 Hz rejects both. Our closed interval is a permissive error envelope. It does not simulate a specific decoder's rounding convention.

## What breaks when we put the network together?

The following analysis was designed **after** the prediction reveal. It tests a more permissive explanation. Allow an unknown fixed offset for each of the 35 receiver labels. Also give *each comparison* its own arbitrary frequency-proportional error, shared only between its two observations. Do these freedoms explain every primary report at the nominal half-hertz allowance?

**No.** Even this model needs at least **0.627848 Hz** per reading in the worst case. This is a sharp bound in the relaxed model. A loop through comparisons 701, 184, 251, 501 and 936 proves the minimum. The [upper solution](../evidence/transfer-proof.json) assigns offsets that attain it. Equivalently, if errors are fixed at half a hertz and slopes can change between the two observations, the relaxed per-pair model needs a drift allowance of **0.011262 Hz per minute per receiver** at the reference frequency. These are two separate calculations. Neither is a measurement of the drift of a particular oscillator.

The average hides substantial heterogeneity. When we include repeated pair measurements the uniform error requirement reaches 9.326214 Hz. Two observations of the same pair, 954 and 990, suffice for that lower bound. Their contrast histories, receivers and propagation conditions warrant further scrutiny.

### Two ways to reconcile the primary network

Give up the fewest possible comparisons completely and retain the half-hertz allowance. There are exactly **two** minimum choices.

| Repair | Comparisons omitted | Predicted fixed offset of R25 relative to R09 |
|---|---|---:|
| A | 33 and 501 | −2.6361 to −2.5627 Hz |
| B | 33 and 936 | −16.6266 to −10.1867 Hz |

All values above are rounded for display. The [standalone verifier](../experiments/repair_check.py) checks all 2,851 ways to omit zero, one or two comparisons and every one of the 595 possible direct checks. Only 17 pair measurements have disjoint predictions under the two repairs. The four strongest are R25 relative to R09, R11, R12 or R16. Each has a gap of about **7.551 Hz**. An independently bounded error strictly smaller than half that gap guarantees the two predicted intervals remain disjoint.

A direct check means measuring the *constant term* in a two-frequency calibration. One ordinary off-air observation does not supply that term. Use a common frequency reference at multiple known frequencies, estimate the frequency-proportional term separately, and account for uncertainty on the fixed difference. Conditions must match the campaign. A bench measurement today cannot certify historical radio settings. A new observation can reject both repairs.

[See the three new observations](bridge.md). The last one discriminated between the two repairs, but neither could explain the wider network.

## Try a different reading

Install from [source](reproduce.md#install). The default example uses the [75 derived differences](../src/closure/meshview/transfer.csv). The three `--check` commands below are **hypothetical** trusted bench measurements in hertz. They each start with the same observations.

```sh
closure mesh --out certificate.json
closure mesh --check R09,R25,-2.6,0.2
closure mesh --check R09,R25,-12,0.2
closure mesh --check R09,R25,0,0.2
```

The first check leaves A. The second leaves B. The third precludes either repair with two omissions. A trusted check is never eligible for deletion. Increase `--faults` to search deeper or change `--error` for a different per-reading error bound. No source files are edited.

For your own data run `closure mesh comparisons.csv` with the [example header](../src/closure/meshview/transfer.csv). Use distinct short comparison IDs, consistent radio aliases, two different positive reference frequencies in Hz, and the time gap in minutes. For **both** measurements subtract the receiver named `minus` from that named `plus`. Each difference must use a burst common to its two receivers. Use fixed aliases only while hardware settings are held constant. Keep callsigns and coordinates local.

## What the result does and does not imply

A frequency-proportional contribution is consistent with a clock-scale error. Time-varying path phase, retuning, calibration software, quantized readings, a changed receiver behind one label and other mechanisms can give similar patterns. The [WSJT-X guide](https://wsjt.sourceforge.io/wsjtx-doc/wsjtx-main-2.7.0.html) describes conventional intercept and slope calibration. This experiment asks a different question about how those laws transfer among paired reports without a trusted carrier. We have no evidence that the contradictions alone identify ionospheric motion.

Thanks to the contributing operators, WSPRNet and [jnthek's archive](https://github.com/jnthek/wspr-analysis/tree/69b326a5506dcff0c462e75aba1689b249e5be7c). See [reproduction](reproduce.md#repeat-the-cross-band-comparison) and [credits](../NOTICE.md#wspr-spots).
