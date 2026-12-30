# Register 014a · Can one piece of a transmission identify another?

## Why there is a follow-up

[Register 014](REPEAT.md) failed to issue a network prediction. Both 10 MHz recordings missed its template match requirement. Before examining the reserved spectra, we inspected the **same first-second samples** listed in [the original decisions](../evidence/repeat-issue.json). Their dominant lines sit near +18 Hz. Carrier translation and filtering for alignment recovered W2NAF. They did not recover the earlier KiwiSDR recording. Even after carrier correction the original separate sideband coherence requirements left no eligible W2NAF bands. The original test is over.

This new question uses **complex spectra**. During development we looked at 50, 100, 125 and 250 Hz bands, tapers, parts of the first second, different amplitude thresholds and candidate phase triples. We selected this comparison after seeing substantial first-second differences. Both seconds of the N6GN pilot were available. The W2NAF and KiwiSDR files were already used for [time recovery](../docs/one-pulse.md). The reserved data here are the **complex template comparisons** from the second second of each noise passage. The files are public, held locally and under no external custody. This tests repeatability on distinct waveform samples, not a new station or a future event.

## Fixed measurements

Use the pinned inputs, minute boundaries, two noise copies at 10 and 37 seconds, and nominal 100–900 ms windows from register 014. Expand by 60 ms on either side for alignment. No new receiver samples may enter selection. The 19:08 UTC pair uses W2NAF at 10 MHz and N6GN at 15 MHz. Report the earlier 00:08 recording separately as a check on template coverage.

1. On each first-second window estimate its strongest Hann-tapered spectral line between −100 and +100 Hz at 1/8 Hz resolution. Translate the signal by its negative. Reuse this estimate in the corresponding second-second window.
2. For alignment, keep absolute baseband frequencies from 500 up to 4500 Hz, excluding 1000 Hz and its 75 Hz neighborhood. Correlate the filtered template and filtered signal. The interior peak must reach 0.10 and twice the reversed-template peak. A carrier estimate at the edge also fails. Require this for both W2NAF and N6GN on both copies, in selection and scoring. The second-second peak is diagnostic. It never changes the original time offset.
3. For spectroscopy use the translated, unfiltered samples at the first-second offset. Remove complex means. Divide each nominal 800 ms interval into its Fourier components. Pool 80 bins per signed 100 Hz band, from −4500 up to 4500 Hz. Omit the ten central bands and both bands next to +1000 and −1000, leaving **76**. For each retained band project the received spectrum onto the known spectrum by complex least squares. The primary window is rectangular. A Hann taper is a separate sensitivity check. Balance the two 400 ms subdivisions by using 40 bins per band.
4. Normalize each vector to unit length. Round real and imaginary coordinates to millionths and use the published integers for the comparison. No target-dependent band trimming or change to the sign convention is allowed.

## Primary prediction rule

A state consists of both receiving systems measured on one piece of one noise copy. Let $W_i$ and $N_i$ denote the complex response vectors of W2NAF and N6GN in state $i$. For two states form bandwise cross products $X=W_i N_j$ and $Y=N_i W_j$. This comparison avoids division by a weak response. A receiver-specific static spectrum, a common spectrum per state, arbitrary overall complex gains and a delay per receiver and state imply that $X$ and $Y$ agree up to a scalar and a phase ramp. This model concerns **measured band coefficients**. A finite taper, a changing filter, clock-rate error and differing propagation can break it.

For band index $k$ compare the two vectors using

$$
S(X,Y) = \max_{0 \le u < 1}
\frac{\left|\sum_k X_k \overline{Y_k}\exp(-2\pi\mathrm{i}ku)\right|}
{\|X\|_2\|Y\|_2}.
$$

A value of one means exact agreement after allowing a free gain, phase and linear phase slope. Search the full slope period on 65,536 grid points. The analytic gap to the continuous maximum is below 2.28 millionths. Subtract one millionth from the rounded grid score for a lower estimate, add four for an upper estimate and clip to [0, 1]. These allowances include numerical padding. They are not statistical confidence intervals.

Issue only if the two first-second states match their templates and their mutual similarity has upper estimate at most **0.80**. Predict that each second-second state will preferentially match the first-second state from the same copy. In addition to issuance and template coverage, require all of the following.

* Both correct similarities have lower estimates at least **0.60**.
* For **each** held state its correct lower estimate exceeds the other upper estimate by at least **0.10**.
* Similarity between the two held states has upper estimate at most **0.80**.

A zero vector, missing coverage, abstention or failed comparison fails the primary test. These thresholds refer to one paired event. The two decisions are linked. The prediction does not identify the source of a change.

## Secondary sparse test

Let $z_k=X_k\overline{Y_k}$ between the two copies. For three equally spaced usable indices $a,b,c$ the phase of $z_a z_c \overline{z_b}^{\,2}$ cancels a constant and a linear phase. Under the model above it is zero modulo a turn.

For selection, each underlying response in a band must reach half its vector's median retained amplitude in each 400 ms subdivision and in the entire window. Round relative amplitudes to millionths. Rank equally spaced triples by the smallest absolute wrapped angle across the three calculations, rounded to millidegrees. Break ties lexicographically. Choose the first triple and the best remaining triple sharing none of its bands.

Require both triples, with absolute departures **strictly above 80 degrees** in selection and on the full held interval. Require their held amplitudes to meet a quarter of each corresponding median, valid locks and issuance. A phase error of at most five degrees on every underlying response could explain at most 80 degrees, by summing absolute weights across four responses and the three positions. The test therefore has a direct error interpretation. It cannot show actual phase errors were below five degrees.

The [first test](REPEAT.md), primary comparison here, Hann check and sparse test retain separate results. No alternative threshold, receiver or band set can replace the primary comparison.
