# Measuring two-peak spacing without retaining phase

An inexpensive receiver can lose track of the absolute carrier phase. It can still record how the strength of a signal rises and falls. If two steady signals add together, the power oscillates at their frequency difference. **How often does the strongest power oscillation actually recover the distance between two measured peaks?**

[Forecasts before reveal](https://github.com/nazeeh111/Closure/tree/predictions-004) · [Fixed measurement rules](../experiments/POWER.md) · [Every target and score](../evidence/power-scores.json) · [Cross-receiver results](../evidence/power-pair.json)

## Four new channels at two sites

Take the first 20 seconds of each minute and throw away phase. Predict the unsigned spacing of a possible pair of peaks from power alone. Before calculating any labels, publish those values. Now check the complex voltage spectrum in those same 20 seconds. This measures recovery. Separately, keep the prediction unchanged and check the last 20 seconds of that minute. This tests persistence after a 20-second gap.

Both tests count a hit within **0.0375 Hz**. The first control chooses the single most successful spacing **after seeing all labels**. The second uses the median hit count from 31 cyclic shifts of the predictions among matched minutes. Call the result favorable when it beats both by at least ten percentage points, with 60 matches and three hours containing ten matches each. One site and band contribute 1,440 opportunities. On N8GA 7.85 MHz, 78 input windows were excluded by the amplitude limit. Every other series issued 1,440 candidates. An issued candidate is a frequency to check. It is not a detection.

| Station | MHz | Same-window hits / matched | Best constant | Shifted | Later hits / matched | Best constant | Shifted |
|---|---:|---:|---:|---:|---:|---:|---:|
| N8GA | 2.50 | **123 / 162** | 85 | 52 | 60 / 159 | 83 | 49 |
| N8GA | 3.33 | **188 / 222** | 53 | 29 | **85 / 246** | 57 | 31 |
| N8GA | 7.85 | **131 / 151** | 72 | 37 | 71 / 152 | 77 | 41 |
| N8GA | 14.67 | **87 / 136** | 56 | 29 | 31 / 115 | 53 | 24 |
| G4HZX | 2.50 | No labels | — | — | No labels | — | — |
| G4HZX | 3.33 | 15 / 35 | 20 | 13 | 11 / 27 | 19 | 9 |
| G4HZX | 7.85 | **131 / 212** | 96 | 52 | 56 / 219 | 103 | 55 |
| G4HZX | 14.67 | **189 / 252** | 131 | 69 | 77 / 221 | 105 | 59 |

Bold counts meet the registered rule. Both G4HZX 3.33 MHz tests lack support. Very few spectra met the reference rule. The score applies only when the complex spectrum had a sufficiently strong, compact pair. A power-only station does not know which of its candidates satisfy that condition. Of 11,442 issued candidates, **1,170** had same-window reference labels. A high conditional hit rate cannot be presented as the reliability of a stand-alone detector. Both representations come from the same samples and share interference. No sign, absolute carrier shift, mode identity or disturbance direction is recovered.

The receiver files were already on the analysis machine for [the missing-band study](../experiments/BANDS.md). The issue code accessed other columns of those files, reducing only the first 20 seconds to power for each prediction. This is a retrospective, code-level separation. Independent custody would require a second team to hold the phase-resolved and later samples.

**Resolution check.** The requirement of three Fourier bins between the peaks applies to the discrete maxima before their sub-bin refinement. The fit moved 64 of the 1,170 matched spacings below 0.15 Hz. A [second calculation](../evidence/quality.json) requiring the refined estimate to reach 0.15 Hz retained 1,106 same-window comparisons and all six favorable combinations. The later Ohio 3.33 MHz test then had 82 hits in 238 comparisons versus 57 for a constant and 28 for the shifted control. Its advantage over the constant was 10.5 percentage points, close to the threshold.

### How much can the spectrum alone explain?

A [post-release control](../experiments/PHASE_CONTROL.md) recovered 811 spacings from the strengths of the voltage’s frequency components alone. The original power trace recovered 864 on the same 1,170 windows. After adding a smooth receiver frequency sweep of +0.50 Hz over 20 seconds, only 303 of the 1,170 original pairs still yielded a reference with consistent spacing, even though the power trace was unchanged. A score against the complex spectrum therefore depends on the behavior of the reference receiver too. These controls were designed after seeing the measurements.

## Does the result survive a different receiver?

At W2NAF we used power from the multiband stream to predict a spacing in the single-band stream at 10 MHz. At each minute we took the middle 20 seconds of the first receiver and applied the [transferred clock prediction](results.md) to find the matching samples in the second, rounding to the nearest 0.1 second. The first two hours fixed the lag intercept. The last seven minutes were reserved for the displacement control. These days informed development of the estimator and are **exploratory**.

| 2024 UTC | Issued / possible | Matched | Aligned hits | Best constant | Shifted predictions | Median error, Hz |
|---|---:|---:|---:|---:|---:|---:|
| Apr 8 | 1,261 / 1,313 | 538 | 358 | 214 | 113 | 0.015 |
| May 10 | 1,173 / 1,313 | 195 | 122 | 74 | 34 | 0.022 |
| May 11 | 1,313 / 1,313 | 18 | 17 | 7 | 4 | 0.005 |

In a stricter check we required the second stream to yield a spacing **both** at the predicted lag and at the original timestamp. On the same 324 minutes on April 8, alignment raised the hit count from 134 to 228. On 86 May 10 minutes it rose from 43 to 58. Against a seven-minute displacement, aligned hits were 185 versus 67 on 274 minutes in April and 36 versus 9 on 59 minutes on May 10. Very little qualified on May 11. The overlapping streams may share antennas, filtering, propagation and interference.

The estimated weaker-to-stronger power ratios proved less useful. On days with support the cross-receiver median absolute errors were 0.28 and 0.31 on a scale of zero to one. Unknown noise power and automatic gain can change fringe visibility even if the frequency remains recognizable.

## What could explain the later result in Ohio?

These checks were chosen **after reveal**. The 85 successes at 3.33 MHz on July 26, 2024 occurred in 13 UTC hours. The [sensitivity analysis](../evidence/sensitivity.json) found the following.

- On 245 windows where both predictions existed, using the preceding minute’s power instead gave 64 hits, against 85 for the current minute.
- Keep only spacings of at least 0.25 Hz and more than 0.0375 Hz away from any multiple of 0.5 Hz, for both prediction and label. This restriction uses target data. On 106 retained windows there were 48 hits versus 31 for the best constant. This weakens explanations relying entirely on the search edge or a simple half-Hz pattern.
- Selecting a different constant with hindsight for each hour yielded 95 hits, surpassing 85. Removing one hour at a time reduced the smallest advantage over a single daily constant to 7.5 percentage points, below the original threshold. Slowly changing conditions remain a plausible explanation.

Only one of the six supported comparisons favored persistence. No correction for searching multiple site–band combinations was made. The result is a replication target. It does not establish a distinctive atmospheric mechanism.

## What should be measured next?

Use a second, independently clocked chain at one site, sharing the same received field. Record linear power on the first and complex voltage on the second. Measure timing separately. Before opening the second recording, publish all power predictions, the presence and amplitude limits, local-time strata and the complete schedule. The prediction to test is that on a new 3.33 MHz day the same-window spacing will beat both registered controls by at least ten percentage points on the specified support. Test later persistence separately, with an additional predictor using the preceding minute. Report all failed days.

A direct measurement of the two circular ports would test a different explanation. If a split corresponds to waves concentrated in opposite ports, the distance between calibrated port peaks should agree with the power-derived spacing in a linear feed that contains both. The same intensities can also come from a single amplitude-modulated field. Preserve the original voltages, measure leakage independently and include unpolarized and single-port controls. Never infer ordinary and extraordinary modes from a frequency difference alone.
