# Two checks on the power-only spacing result

**Exploratory follow-up to [register 004](POWER.md).** The outcomes of the archived comparisons were known before these controls were designed. The four historical registers and the prospective predictions remain unchanged. This study asks which properties of the recorded voltage are sufficient for a hit in the power experiment.

## Findings

**Peak spacing is recoverable on selected frames. Its atmospheric origin is not identified.** Across the simultaneous windows, the power-only estimator hit 864 of 1,170 qualifying measurements. A comparator using the original voltage’s Fourier bin energies and no Fourier phases hit 811. Those are two totals on the same windows. They need not be the same individual hits. Even without organized phase relationships, spectrally concentrated signals naturally produce beats. The comparison does not establish a wave’s source or direction.

In the separate later-window test, the corresponding totals were 391 and 411 of 1,139. Choosing a single best constant per site and frequency with hindsight gave 497 hits in total. This pooled count includes undersupported channels. [The per-channel decision in the original test](../docs/spacing.md) remains unchanged. The one favorable later result, N8GA 3.33 MHz, had 85 hits against 83 for the bin-energy comparator. A unique signature of atmospheric transport is not needed to obtain a similar score there.

### Keep the bin energies, change their phases

All entries are **numbers of hits** except the number of matched windows. Each row uses the same original labels and support. “Energy” picks the maximum of the exact phase-averaged intensity spectrum derived below. “Random phase” reports the median hit count and the 5th–95th percentile range over 127 independent draws. The energy comparator uses the Fourier magnitudes of the **complex voltage**, which are unavailable to a power-only receiver. It does not use the spacing label to make a prediction.

| Site and MHz | Matched | Power | Energy | Random phase | Best constant |
|---|---:|---:|---:|---:|---:|
| N8GA 2.50 | 162 | 123 | 114 | 86 (79–96) | 85 |
| N8GA 3.33 | 222 | 188 | 183 | 122 (114–135) | 53 |
| N8GA 7.85 | 151 | 131 | 129 | 100 (93–109) | 72 |
| N8GA 14.67 | 136 | 87 | 77 | 52 (45–61) | 56 |
| G4HZX 2.50 | 0 | — | — | — | — |
| G4HZX 3.33 | 35 | 15 | 22 | 13 (8–17) | 20 |
| G4HZX 7.85 | 212 | 131 | 129 | 76 (66–87) | 96 |
| G4HZX 14.67 | 252 | 189 | 157 | 117 (105–127) | 131 |
| All matched | 1,170 | 864 | 811 | 567 (545–591) | 513 |

For the total row we first summed hit counts across channels **within** a draw, then took quantiles. The two sites are on different days. These descriptive counts cannot be treated as independent replications. The procedure randomizes the voltage phases on the unpadded Fourier grid. The original reference uses a different taper and finer grid. A difference in scores can reflect that dependence, short-window structure or selection. It need not be evidence for nonlinear physics.

### Keep the power trace, change the clock phase

Each row below uses all 11,442 originally issued frames. A linear sweep in the oscillator’s offset leaves instantaneous power unchanged. We applied that sweep to the complex samples and ran the original two-peak label procedure again. “Still paired” counts how many of the 1,170 originally resolved spectra still yielded a two-peak reference. “Same spacing” additionally requires agreement within 0.0375 Hz of the original complex-voltage label, independent of the power-only estimate. “New pairs” counts previously unscored frames that now yield a reference.

| Sweep over 20 s | Still paired | Same spacing | New pairs |
|---|---:|---:|---:|
| −0.05 Hz | 1,096 | 1,060 | 79 |
| +0.05 Hz | 1,107 | 1,076 | 79 |
| −0.20 Hz | 934 | 769 | 255 |
| +0.20 Hz | 934 | 774 | 249 |
| −0.50 Hz | 637 | 307 | 745 |
| +0.50 Hz | 644 | 303 | 744 |

The total number of detected pairs can **increase while individual labels lose stability**. At +0.50 Hz, the reference identified 1,388 pairs in place of 1,170. Just 303 of the original frames still had consistent spacing. This is an injected clock stress test. It does not mean that these receivers drifted by this amount. It shows why a repeat observation should include an independently timed reference and publish the matched-frame counts.

[Machine-readable results and every surrogate count](../evidence/phase-control.json) · [Implementation](phase_control.py) · [Original labels](../evidence/power-scores.json)

## Two operations with different meanings

1. Keep the strengths of the voltage Fourier components and replace their phases by independent random angles. This preserves the discrete, untapered power spectrum. It generally changes the intensity trace. How often do the new traces still predict the **original** reference spacing?
2. Rotate the original complex voltage by a time-dependent phase to model an oscillator whose offset changes smoothly. This preserves the entire intensity trace. It can change how many narrow peaks the reference procedure resolves. How often is the original spacing still observable by that procedure?

These are mathematical interventions on existing observations. They are not experiments with a new receiver or atmosphere. Phase-randomized surrogates are established methods. See [Prichard and Theiler](https://doi.org/10.1103/PhysRevLett.73.951) and [Theiler and Prichard on constrained realizations](https://arxiv.org/abs/comp-gas/9603001). We use them as sensitivity checks. No distribution-free significance level is implied.

## What the spectrum predicts without its phases

Consider one 20 s interval, with $N=200$ complex voltage samples at 10 samples per second. Call the unnormalized discrete Fourier transform of the voltage $X_k$ and denote the energy in bin $k$ by $S_k=|X_k|^2$. Subscripts below wrap around the $N$ bins. Draw independent unit phasors $U_k$ uniformly around the circle. The new voltage has transform $Z_k=\sqrt{S_k}U_k$. This works for complex baseband voltages. A real waveform would require conjugate symmetry.

Let $V_q$ be the unnormalized transform of the new instantaneous power. A product in time is a convolution in frequency. Here it gives a circular correlation,

$$
V_q=\frac{1}{N}\sum_k Z_{k+q} Z_k^* .
$$

The star denotes complex conjugation. In the power spectrum, every possible pair of voltage components contributes at their **difference**. Two isolated tones retain that difference for any starting phases. This fact alone can give a successful reconstruction with no moving wavefront.

For nonzero $q$ and $r$,

$$
\mathbb E[V_q]=0,\qquad
\mathbb E[V_q V_r^*]
=\frac{\mathbf 1_{q=r}}{N^2}\sum_k S_{k+q}S_k.
$$

To see the second equality, expand the product as a double sum over $k,j$. Independence kills each term unless its positive-phase indices $k+q,j$ match its negative-phase indices $k,j+r$ as multisets. With both offsets nonzero this requires $k=j$ and $q=r$. The zero-frequency component is constant and removed by the fit below. This argument also covers the half-rate bin for even $N$.

The archived frequency picker removes an affine trend (a constant and a slope), multiplies by a Hann window and pads to $4N$ before transforming. These steps matter near the lower boundary. Define $P$ as the projection that removes the line, $H$ as multiplication by the window, $F_N^{-1}$ as the inverse transform, and $T$ as the padded forward transform. Then $A=THPF_N^{-1}$ maps the intensity's frequency components to the actual analyzed spectrum. Its constant column vanishes. Thus the exact mean squared magnitude at output bin $l$ under the phase intervention is

$$
\mathbb E\, |(A V)_l|^2 = \sum_{q\ne 0} |A_{lq}|^2
\frac{\sum_k S_{k+q} S_k}{N^2}.
$$

This calculation uses **unnormalized** instantaneous power. A positive scale changes neither the winning bin nor the local log-power interpolation in an individual trace. The maximum of the mean spectrum is a separate comparator. It need not equal the mean of the selected frequencies or their most frequent value. It uses information a power-only volunteer does not have, so it should not replace the power-only estimator in a field forecast.

The [test](../tests/test_phase_control.py) exhaustively averages over the fourth roots of unity in each frequency bin for $N=5,6$. These finite assignments integrate the displayed second moments exactly since no individual phase occurs with exponent outside −2 to +2. Tests also check a known pair of tones and agreement with the original picker.

## Fixed-support comparison

Use every matched first-interval and later-interval comparison in register 004. Do not recompute the mask or labels on the phase surrogates. For each site, band and interval make 127 draws with NumPy streams seeded by 20261228 and site, band and interval indices. Apply the same line removal, Hann taper, frequency search and peak refinement to their linear power. Synthetic voltages have no additional clipping rule. The label remains the **original** peak separation. The saved forecast must agree with the vectorized extraction on the original samples. A hit is within 0.0375 Hz, exactly as in the register.

The reference procedure operates on a tapered and padded voltage spectrum, whose shape can change under this intervention. We preserve the untapered bin energies only. Conditioning on the original labels is a deliberate restriction. The 5th to 95th percentiles describe variation under the chosen intervention. They do not account for selection or serial dependence in the original recording. We do not use these percentiles as confidence intervals or hypothesis tests.

## Drift comparison

For each originally issued candidate, rotate the input voltage as $x'(t)=x(t)\exp(i\pi a t^2)$ with time centred on the segment in seconds. The additional frequency offset is $at$ Hz. Use both signs of 0.0025, 0.01 and 0.025 Hz/s. These choices span frequency changes of approximately 0.05, 0.20 and 0.50 Hz in 20 seconds. There is no time-axis resampling here. True sample-rate errors, a frequency-dependent receiver filter or voltage saturation could also change intensity.

Verify identical power to numerical precision in every input, then rerun the frozen complex-voltage peak selection. Report the original number with valid labels, the number still resolved, the subset also within tolerance of the **original label**, and the number newly resolved. New labels are not automatically false positives. The true number and origin of rays are unknown.

## Repeat

From the source checkout with the replay dependencies installed and the [band files](bands.json) present, run

```sh
python -m experiments.phase_control evidence/phase-control.json --check
```

To fetch only these recordings use `python -m experiments.bands fetch`. For the supported GitHub CLI transport, append `--gh`. All arithmetic uses 20 s complex samples from the same N8GA and G4HZX recordings as the published power trial. Code and results are a separate follow-up to version 0.1.0.
