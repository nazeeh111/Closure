# Register 004 · can an intensity trace recover a split carrier?

**Question.** Can a station that discards carrier phase still predict the distance in frequency between two strong peaks? We test both a reconstruction from the same 20 seconds and persistence to another 20 seconds. A prediction of a beat does not establish a propagation mode.

## What is held out

Use the two [HamSCI multiband days](bands.json) in [register 003](BANDS.md). Use four other columns, nominally 2.5, 3.33, 7.85 and 14.67 MHz. These channel names describe receiver settings. They do not establish transmitter identity. The compressed files are local and shared with the previous study. One multichannel N8GA sample was seen at format discovery. No spacing labels or frequency spectra from these four columns were used in development. We developed the method on the separate W2NAF 10 MHz pair, comparing 15, 20, 30 and 60 s windows. All W2NAF analyses here count as exploratory.

In **each UTC minute separately** use the first 200 samples (0–20 s at 10 samples/s) reduced to linear power. The issuer may read the HDF5 block into memory. It passes only those 200 power values to the predictor. It does not evaluate the complex spectrum of any target window. The prediction file is published and checked before the label routine runs. This is separation in software. It cannot prove blind custody. The later prediction for one minute is not permitted to borrow data from other minutes.

## Observable

Two stationary components of powers $P$ and $Q$, after any common phase rotation, have linear power

$$
I(t) = P + Q + 2\sqrt{PQ}\cos(2\pi d t+\phi).
$$

The frequency $d$ is the absolute difference in Hz and $\phi$ is an unknown initial relative phase. Its sign, mean carrier frequency and individual path identities cannot be read from this intensity. A fixed gain leaves the frequency unchanged. A wrong sampling interval still stretches time. With only these two terms and no background, visibility $m$ is the cosine amplitude divided by the mean intensity. The weaker to stronger power ratio is

$$
r = \left(\frac{m}{1+\sqrt{1-m^2}}\right)^2 .
$$

A single amplitude-modulated wave with amplitude $\sqrt{I(t)}$ and arbitrary phase produces precisely the same record. Filter leakage, changing gain, multiple paths, unusual transmitter content and more than two tones give additional rivals. Even a perfect result would identify a measurable split in a restricted sample. It could not identify a TID or select ordinary and extraordinary rays. An independently calibrated pair of orthogonal voltages, an arrival angle or a second physical receiver can help separate the explanations.

## Fixed rules

- Estimate the largest peak in the Hann-windowed power residual after fitting a line. Use a fourfold padded transform, search three cycles to below 0.4 times the sample rate and refine interior maxima by a log-power parabola. With 20 s frames the search is 0.15 to below 4 Hz. Do not claim a candidate itself indicates a real second line. Reject constant, nonfinite or unstable inputs. At issue withhold frames with linear power at least 0.999 squared in full-scale units. This conservative radial rule is independent of phase.
- The primary comparison uses every issued frequency, including weak candidates. A secondary subset requires that the peak also be the global maximum, at least 25% of detrended variance explained, fitted change in background no greater than the mean, and fitted visibility between 0.4 and 1.15. Predict power ratio only in this subset with visibility no greater than one.
- Score the first 20 s from the **complex voltage** for the same channel, then separately the final 20 s of that minute (40–60 s). The second test leaves a 20 s gap. Use the identical spacing prediction for both. Reject clipping by the same radial rule. No condition on a prediction enters peak extraction. Two local maxima must have at least three unpadded bins between them, power ratio at least 0.20, both centres within ±4 Hz, separation below 4 Hz and at least 60% of Hann spectral power within 1.5 unpadded bins of either. Report missing labels, including cases with one or many peaks. A censored label is neither a miss nor a hit.
- Score within 0.0375 Hz (three quarters of one unpadded bin). Report median and mean absolute error, hits on every matched pair, and the conditional power-ratio error. The first control is the **best possible constant chosen after reveal** for this hit metric. The second uses the median hit count over 31 cyclic displacements of the issued vector in matched chronological order by fractions 1/32 through 31/32 of its length, excluding zero shifts. These controls preserve the distribution of selected labels. They do not test every alternative explanation or provide significance levels.
- Report each receiver and frequency separately. Call a comparison favorable only for at least 60 scored windows with at least three distinct UTC hours of ten or more matches each and a hit fraction exceeding **each** control by ten percentage points or more. Use the all-candidate, same-window test as primary. The later time and strong subset are separate diagnostics. Never replace the primary comparison with a selected favorable subset. Record every case even if most labels are missing.

The [implementation](power.py) and [estimator](../src/closure/fringe.py) fix the numerical rules. The labeled spacing is a proxy measured by another representation of the same samples. Independent evidence requires a different receiver.
