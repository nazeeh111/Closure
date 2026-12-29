# Register 011 · Can noise predict the next echo?

## What would count as a measurement?

A receiver hears a short burst of known noise and later ten rising tones, called chirps. We predict the separation of two lines in those later sweeps using only the beginning of the recording. The same calculation is tested at another frequency and at two receivers whose samples were held back. Separate predictions use only the first receiver to estimate the later separation at the others, and to predict a quantity for comparison with an ionosonde.

The primary outcome is a **delay difference in receiver audio**. The transmitted frequency changes at 10,000 Hz/s, so a separation of 18 Hz corresponds to 1.8 ms of apparent delay. A change in propagation, Doppler, a radio's frequency response or nonlinear mixing could affect it. The target is not the travel time of a disturbance between stations.

[Mathematical model](../docs/echo-method.md) · [Manifest](echo.json) · [Development observations](../evidence/echo-training.json) · [Processing and sequence](echo.py) · [Scoring](echo_score.py)

## Prior information and custody

This is a retrospective experiment using the [HamSCI archive](https://github.com/HamSCI/HF-TDOA-Frontiers-2025/tree/9466da06373a72e7c431eecc7589f47f90f875a8) for 8 April 2024. The eclipse and the broad published findings were known. [Cerwin et al. (2026)](https://doi.org/10.3389/fspas.2026.1723511) already report multipath, differences among frequencies, alternative hop counts and comparison with Austin. No claim is made to have discovered the effect or the event. The Closure team could read the paper, directory listing, file sizes, documentation and public software including the names of the ionosonde columns. No target audio, manual delay labels, other analysts' per-file results or Austin rows were used in development.

The input roles and complete file lists were set before fitting. WA5FRF is the transmitter. The 40 m and 60 m labels are amateur bands. The unit of analysis is a WAV file, even when two were recorded close together. They are repeated measurements over one event, with shared hardware and paths. There is no independent archive custodian.

| Role | Files | Access at first issue |
|---|---:|---|
| AB5YO, 40 m | 49 | All development recordings |
| Reference | 2 | Transmit waveform and example sweep |
| AB5YO, 60 m | 39 | File metadata only |
| N5DUP, 40 m | 32 | File metadata only |
| N6RFM, 40 m | 39 | File metadata only |
| AU930 Austin | 1 | Metadata and parser documentation only |

1. Publish `predictions-011` before acquiring the 110 remaining WAVs or the Austin table. Commit the spatial and height predictions, method hashes, decision rules, input identifiers and all 49 development records. Confirm the public tag, tree, receipt and method identities before the next step.
2. Acquire the 110 WAVs and verify file bytes. The files are now locally available in full. The predictor reads successive blocks up to its issue boundary. Publish the individual outputs including abstentions as `predictions-011a` before running the target sweep picker. Confirm the second public tag, receipt, all prefix results and absence of the Austin table. Byte validation has access to the whole file. This second split is enforced by processing order, without physical custody.
3. Recheck both receipts. Recompute the entire set of prefix predictions and abstentions. Require exact agreement on the first scoring run. Verify the recorded rate, channel layout, sample count and exact prefix bytes for **all** recordings before the first target sweep is measured. Now measure the sweeps and acquire the separate Austin file. Preserve the two tags if any input or parser fails. Publish any change before using results from a changed rule. A replay cannot recreate the original withholding.

The same receiver on the second band tests transfer across frequency. Two other sites on the original band test transfer across receiving chains and geometry. Apparent delay predictions, the sample guard and every threshold below apply before scoring. No forecast is an operational warning.

## Development record

We inspected the structure and actual signals on the development path. A first attempt to locate the reference noise using its distance from the sweep train failed. A wider comparison found offsets near half a second. A tone just before the first burst makes it possible to locate that burst without observing the chirps. Trials included using both bursts, comparing parts of one burst, using uncorrected power, alternative spectral weights, several peak and quality thresholds, and resampling changes. The earlier burst alone is used for the primary study. The second burst and all chirps are outside a successful forecast's data window.

On the development files the initial estimator without a contrast test hit 42 of 48 available labels within 125 microseconds. A fitted constant hit 43. A reference-only input exposed an arbitrary lag from numerical noise. The final method requires both a phase residual and a peak amplitude. It issues 47 forecasts and yields 46 comparisons. On these pairs it has 41 hits, tied with the best fixed value for mean absolute error. Their mean absolute errors are 58.66 and 72.76 microseconds, respectively. The development path was used for tuning. These numbers do not count as confirmation.

## First-burst procedure

The [reader](../src/closure/sounder.py) accepts uncompressed mono or stereo PCM at 8–96 kHz, 16, 24 or 32 bits. It uses channel one. A full sweep recording may be at most 120 s. No input is played. The nominal issue time is the count of leading audio frames consumed divided by the stated sample rate. No live computation or network latency has been measured.

- Search up to 45 s from the start, in 100 ms blocks. Identify the end of the first sustained reference tone near 1,000 Hz. Require 15 of 18 blocks above the strength threshold and within 21 Hz of the window median, followed by two weak blocks. Refine the edge using a 10 ms sliding window. Stop 2.75 s after the coarse edge. A missing marker or truncated prefix yields no prediction.
- Estimate a local frequency offset from a 1.2 s pilot segment. Resample the prefix to 8 kHz. Beginning 0.538 s after the refined edge use ten consecutive 192 ms frames. Match the reference beginning 13.3545 s into the pinned transmit file. The first seconds of the record have different purposes. We do not assume a shared recording start or a shared absolute timebase.
- Apply the [paired phase and reflected-lag calculation](../src/closure/echoes.py). Require a reference match with amplitude at least eight times the median floor and a lag within 56 ms. Reject an unstable pair peak at or beyond 3.75 ms in magnitude. Require reflected amplitude at least 0.05 and lower bound on the mean squared phase residual at least 0.0025. Choose the greatest reflected amplitude over lags 71 through 179 in steps of 15.625 microseconds. That is a numerical grid, finer than the instrument bandwidth would resolve two nearby components. A zero-contrast case abstains.
- Retain the shape at 687.5 microseconds for every reference match. For cases with stable pair lag also retain the folded-power peak, the direct received-power autocorrelation peak on the same grid and the phase residual interval. The reference-only control must abstain. A stable two-path response can also yield zero contrast.

## What the later sweeps must contain

Search the [recording](../src/closure/sweeps.py) independently of the prediction. A 250 ms template starts at 400 Hz and rises at 10,000 Hz/s. Suppress nearby peaks within 400 ms. Keep the strongest 48 above the 0.185 normalized matching limit. Match the nominal two groups of five spaced 750 ms apart, with group starts separated by 4.111 s. Allow 25 ms either way. Search every feasible combination by taking left endpoints of the allowable anchor intervals on the 8 kHz sample grid. Use the most matched slots, then greatest summed strength, then earliest anchor. Require four or more matched slots.

Mix out each nominal sweep. Estimate a line within 4 Hz of zero and the strongest second local maximum 11–28 Hz away by interpolation around a 0.25 Hz frequency grid. Require secondary magnitude at least 18% of primary. Use the file median over at least four such sweeps. The median absolute deviation must be at most 150 microseconds. No accepted pair means **unknown**. The earliest estimated sweep start is the minimum matched start minus its scheduled offset, 40 ms to the start of the nominal sweep and another 25 ms of slack.

A comparison is eligible only if a prediction was issued, the label is usable and the estimated train starts **at least two seconds after** the last input sample boundary. Compare sample counts by integer cross multiplication across rates, including the endpoint. Retain failures separately. An early file can still lack a label, and a sweep can be measurable after an abstention.

## Primary decision

For each held group fit an intentionally strong time-independent comparator, the median of its **scored** sweep separations. This comparator has access to the answers and minimizes absolute error among constants. Compare every method on those same pairs, in microseconds. Require all three conditions.

1. At least 74 of the 110 files qualify, with at least half of each held group.
2. Pooled mean absolute error is at most 90% of the pooled error using those three reference constants. Weight every paired file equally.
3. The prediction has strictly lower mean absolute error in at least two groups.

If support fails, report insufficient evidence. Also report counts within 125 microseconds, median error, signed bias, the smallest guard and every exclusion. Report how many other rotations of the predictions among paired times do at least as well in mean absolute error. Rotations are descriptive. Fading, different cadences and a known eclipse invalidate automatic exchangeability. An advantage of the phase rule over signal processing alternatives requires lower error than **both** signal controls in the same group. The primary criterion alone cannot establish this advantage.

## Spatial and independent comparisons

Only the 40 m AB5YO measurements supply the following numbers. For each other file time select the latest supported source spacing three to fifteen nominal minutes earlier. Filename times are labels. They do not prove synchronized clocks, acquisition latency or actual lead. Hold that source value fixed when deriving all rival predictions. No future source spacing enters a dynamic value. A separate static comparator uses the full development day.

Interpret the separation as two versus one reflections at a common virtual height. Compare with three versus one, and with one reflection at that height versus one at a fixed 105 km E layer. Solve the [spherical length model](echo_models.py) at the source, then project each interpretation to the known target distance. Also compare copying the measured separation and projecting the development median with the two-versus-one model. Require at least half the scheduled files paired per series. On **both** remote paths the two-versus-one model must beat every alternative in mean absolute error. On the alternate band at the same site the three path models are identical. Test improvement over the static projection only. A strict win here requires more than 0.000001 microsecond separation of mean errors.

For Austin, use ten-minute epochs from 14:20 to 20:10 UTC. Of 36 slots, 35 have source predictions. Use unique 8 April records of `hmF2` in the range 100 to 650 km. Drop conflicting heights at a repeated instant. In chronological prediction order take the closest unused time within five minutes that is at least two nominal minutes after the source label. Break ties earlier. Require at least 12 pairs. Predict two-versus-one mean absolute error at most 40 km and smaller by more than 0.000001 km than the development-median height and both rivals. The height of peak F2 electron density is physically different from a virtual reflection height. Report the errors, irrespective of the decision.

## Two secondary hardware questions

**Does the early response follow a receiving site across frequency?** Use the mean complex shape measured at 687.5 microseconds on the development files. Compute the median distance in the complex plane from this point to the shapes in each other series. Include matched bursts with inadequate timing contrast. Require half the files in each series. Predict a median at most 0.12 for the same site on 60 m and at least 0.05 less than each other 40 m receiver. Differences could arise in electronics, the propagation channel, antenna, recording chain, tuning, calibration or a combination of them. The statistic cannot identify a particular device or cause.

**Are apparent extra lines coupled to the stronger pair?** For a qualifying strong pair, project four equally spaced complex tones jointly. Require both outer magnitudes to be at least 3% of the first primary. Use the two compression-aligned cosines in the [model](../docs/echo-method.md). Compare with substituting the second primary's relative phase from each other eligible sweep in that file. Require four eligible sweeps per file and half the files in each group. Give each file equal weight. Predict a mean aligned value above 0.25 and more than 0.20 above the mismatched value for each series. This is a test of phase dependence. It cannot count paths or localize a nonlinearity.

These are separate descriptive tests in a single historical event. They cannot rescue a failed primary decision. All thresholds and choices in this register were made with the development data available. Report every result together, including ties and missing measurements.
