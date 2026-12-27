# Register 005 · a prospective test for independent receivers

**Status.** Predictions issued before the proposed observations. No station has committed to take part. The existing 2024 and 2025 results do not count toward this test. It is possible for a prediction to remain untested.

## Fixed predictions

On 13 February 2027, from 00:00 to 24:00 UTC, use the following receive-only trials. The locations are four-character Maidenhead squares, not individual operators. Record 10 complex samples/s on the stated centre frequency in a phase-preserving linear chain. Use at most one predesignated chain or pair per team and case. Publish the trial ID, a pseudonym, equipment type, timing characterization and a no-substitution rule before collection. Include every preregistered team separately, including unusable attempts.

| ID | Location | Nominal channel | Verification | Prediction |
|---|---|---|---|---|
| `ohio` | EN80 | 3.33 MHz | Same voltage stream | Both simultaneous reconstruction and later persistence meet the rule below |
| `england` | IO91 | 14.67 MHz | Same voltage stream | Simultaneous reconstruction meets the rule. Later persistence does not |
| `pair` | FN21 | 10 MHz | Distinct receiver chains observing the same field | Simultaneous recovery meets the rule. No directional prediction for persistence |

These are tests of frequency spacing, separate from station arrival forecasting. We chose them because the retrospective tests showed [strong simultaneous recovery and inconsistent persistence](../docs/spacing.md). For the two-stream case, use the same safe receive feed through an appropriate splitter and independent, aligned digitizers. Verify relative timing within 0.1 s through the whole capture against a separate reference. If timing cannot be bounded, exclude the attempt from that comparison and report why. Use fixed gain and identical passbands. Report dropouts, retained bandwidth, hardware, sample rate and tuning offsets. No assumption is made that a transmitter can be identified from a receiver setting.

## What would count

Lock the same rules as [register 004](POWER.md), including the discrete peak separation gate before interpolation. Each minute contributes at most one prediction. Use only power in seconds 0–20. Compare the predicted spacing to the complex spectrum of those seconds and, separately, seconds 40–60. The hit tolerance is 0.0375 Hz. A comparison meets the rule if there are at least 60 paired windows, at least three hours with ten or more pairs each, and the hit fraction exceeds both controls by at least ten percentage points. The controls are the best single constant chosen with hindsight and the median over matched-order shifts. Report the direction of every prediction. Inadequate coverage is untested even for a predicted failure. Do not pool across chains or move the window after inspection. The 20-second gap is a within-record time test. Issuance after a whole day of collection cannot establish live warning lead.

A simultaneous failure with adequate support challenges transfer of the power method. A later failure in Ohio would weaken the persistence result. A pass in England for the later interval would contradict that prediction. A coordinated storm, common electronics, changing mode mixtures, co-channel interference or transmitter modulation could all change performance. Even perfect agreement would leave the atmospheric origin open.

## Keep custody separate

The custodian retains the full QuartzLab-compatible SigMF file. The analyst receives only the first 200 linear power samples of each recorded minute and a file commitment. Run from a release source checkout with the [replay dependencies](../docs/reproduce.md) installed. Supply an empty output path for each action. The files remain local unless the operators explicitly exchange them.

```sh
python -m experiments.replication redact ohio voltage.sigmf-meta first-power.json
python -m experiments.replication issue first-power.json predictions.json
```

Publish the printed SHA-256 digest of `predictions.json` in a timestamped record before obtaining target labels. This binds the predictions, trial, power file digest and original capture identity. For `pair`, commit the identity of the second chain as well by adding `--second reference.sigmf-meta` to the custodian's `redact` command. Only the scorer should possess the underlying voltage recordings. Use the first recording for a same-stream test or the second recording for `pair`.

```sh
python -m experiments.replication score predictions.json voltage.sigmf-meta scores.json \
  --sha256 PUBLISHED_DIGEST
```

The scorer verifies the digest and method before reading any target. A metadata or sample change breaks the capture commitment. Provide only aggregate scores and receipt hashes publicly unless all operators agree to release more. These checks prevent accidental file substitution. They cannot verify independent custody or the quality of an operator’s equipment.

**Practice.** `practice` uses the W2NAF multiband 10 MHz stream of 10 May 2024 as a development example. It has no prospective result. A missing minute in one file does not authorize replacing it from another recording. For the different task of issuing a forecast at a withheld site, see the [network rehearsal](../docs/practice.md).

The [public prediction file](../evidence/future.json) records the hypotheses and the identities of the programs. The frozen schedule is neither an observing reservation nor an instruction to transmit.
