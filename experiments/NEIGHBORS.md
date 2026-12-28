# Register 006 · the missing quarter hour

Could a radio with a damaged timestamp recover the timing of its recording from the sky? Can it also predict its neighbor's next crest? These are different tests.

## Which data will be withheld?

The source is the [HamSCI Grape analysis demonstration](https://github.com/HamSCI/grape_analysis_demo/tree/9fccf34e76ebc1dea72dcf0b26b7c2fe6aaf0041). We add six public files from 15 January 2022. Two are reserved for scoring. The source files, the date and unrelated data from this archive are known. File names and blob identifiers of all six are known. No exclusive custody is asserted. In this experiment do not fetch the two target files until the method and issued values have been published and verified.

| Case | Source | Reserved | Nominal channel | Comparison from another channel |
|---|---|---|---|---|
| Ohio | Node 2 · EN91fl | Node 3 · EN91fh | WWV 2.5 MHz | Node 1 · WWV 5 MHz |
| Netherlands | Node 24 · JO33kg | Node 35 · JO33lg | CHU 14.67 MHz | Node 4 · CHU 7.85 MHz received in Ohio |

These locators come from the file names. Their grid centres are approximately 18.5 and 5.5 km apart within the respective pairs. The distances are not precise antenna baselines. Confirm the channel and grid metadata when the target is opened. An unresolved mismatch makes a case uninterpretable. Source node 2 and the radios at 10 MHz already used for development are from a familiar archive, date and region. The validation is across files and receivers, not an unseen storm.

## Predictions

For **each** pair, predict that the shape of the Doppler trace will identify the correct quarter hour by the following fixed rule. Treat the two pairs separately. Score the shape of received level separately as a competing observable. No post hoc choice between features. No claim of propagation speed follows from a successful match.

- Read the frequency in Hz relative to the nominal carrier and the natural log of the positive recorded peak voltage. Require finite data and frequency within 5 Hz of the nominal carrier. Drop conflicting repeated seconds. Take medians of nonoverlapping 10 s bins with at least six valid seconds. Round to seven decimals.
- The four candidates are 00, 15, 30 and 45 minutes after the start of the same UTC hour. Each candidate has 90 bins. Hide the target’s within-hour origin. Require at least 72 common bins for each comparison. Fit and remove a separate line in each trace on those common bins. Subtract the residual median, clip at three times 1.4826 times the median absolute deviation, remove the mean, and normalize each vector to length one. Reject near-constant residuals as specified in [the matcher](../src/closure/recovery.py).
- Pick the unique maximum dot product after rounding the scores to eight decimals. Neither the time label nor the query position is a feature. A missing candidate comparison or a tie is an abstention. For a second test, take four fragments known to cover the entire hour once each. Choose the unique one-to-one assignment maximizing the sum over all four rows, checking all 24 possibilities. Abstain on a tie or invalid comparison. Report both tests over the full day, including the counts behind any rates.
- Controls compare the original Doppler template with a time-reversed query, and the other channel in the table with the original query. The second control changes geography as well as frequency in the Dutch case. Compare all four independent-trace methods, including level, on the intersection of their scoreable queries. A random quarter has a 25% chance of being right on an unselected balanced set. The criterion uses actual control results and does not assume independent trials.
- Require at least 60 of 96 queries on common support and 15 of 24 complete hours for joint Doppler matching. Otherwise leave the claim untested. Require at least 40% independent Doppler matches on common support, at least ten percentage points over **each** of the two controls there, and at least 40% of the four individual labels per complete hour pooled in the joint assignment. Report the number of whole hours correctly ordered. A margin of at least 0.20 between the best and next score is a separate descriptive subset. The margin is not a probability.

### What is invariant?

Adding any line in time separately to the two binned records, or multiplying either by a positive constant, leaves their normalized residuals unchanged in exact arithmetic if both remain above the numerical floor. Let $P$ subtract the fitted line on common indices. Then $P(a x + b + ct)=aPx$ for positive $a$. The median, deviation scale and clipped residual all scale by the same $a$. Normalization cancels it. This proof applies after binning, with fixed masks. It does not remove rapid oscillator wander, repair arbitrary sampling stretch or prove UTC accuracy. A shared broadcast modulation, interference, filtering or the same local conditions could all help identify the time.

## Separate prediction of a future peak

Use only the first station to issue 44 half-hour forecasts per site using the [earlier prefix-only harmonic model](PULSES.md). One minute now contains a median of at least four valid ten-second bins. At each issue fit the preceding 90 minutes only, with the zero spatial-lag assumption for these nearby receivers. Leave a five-minute guard, then score seconds corresponding to minutes 5 through 35, excluding 35. Require a positive residual event of at least 0.05 Hz and a prediction meeting the same threshold. A hit is within five minutes. Compare with the fixed centre of the verification window on the same alerts. The designated hypothesis is more hits than this baseline with at least ten alerts and 30 scoreable windows per pair. Otherwise report failure given sufficient support, or untested on insufficient support. These are retrospective predictions at withheld stations. The issue digest includes source-only records and predicted peak times. Reidentifying a simultaneous fragment gives no advance warning.

### How to falsify the results

Use the [manifest](neighbors.json), [driver](matching.py) and an independent copy of the digest. Check that the first published tag has the forecast, protocol and program but no target labels. On a fresh machine run `python -m experiments.matching inputs`, then `python -m experiments.matching targets`, and finally `python -m experiments.matching check`. Append `--gh` to a download command to use the authenticated GitHub CLI. The raw recordings remain with their providers. Credit the amateur observers and the [Grape data paper](https://doi.org/10.5194/essd-15-1403-2023).
