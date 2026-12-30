# Register 016 · Predict the carrier from six neighboring tones

**Prediction.** At W2NAF on 10 MHz, on the first and strongest level, the carrier amplitude in the later window will be between about **1.78 and 5.61 times** the earlier amplitude, roughly +5 to +15 dB. The exact open interval below controls scoring. An unusable carrier or a result outside the interval fails this prediction.

The mechanism under test is the sum of two copies with a fixed delay difference. Either copy may change its complex strength freely. We allow a completely unknown fixed complex response at each frequency and a change in common delay between the windows. We do not assume the reflection geometry, station of origin, relative amplitude, gain, initial phase, absolute clock or receiver filter. This model excludes arbitrary changes in filter shape. Mixing in the receiver, another transmitter or a time-varying path can defeat the prediction.

## What was available

Both [recordings](clock-holdout.json) are public. We have previously used them for clock, synchronization, carrier search, noise and tone measurements. We have seen waveform summaries, including carrier information. The [W2NAF tones](../evidence/comb-outcome.json), [N6GN tones](../evidence/comb-prediction.json), six-tone alignment study and the transmitted audio reference were available before the prediction. The reference has steady 2, 3, 4 and 5 kHz tones in the chosen windows. We chose this W2NAF level because it showed the largest spread in register 015. These are measurements of additional frequencies in *the same samples*. The specified changes at the center and ±5 kHz have been reserved. There is no independent custodian, new storm, time lead or independent station validation.

## How to lose this test

Use the [existing projections](COMB.md) at ±2, ±3 and ±4 kHz to constrain the response. Accept an independent complex error up to 7.5% of each observed magnitude. We chose this round allowance after finding that 6.5% suffices for a two-copy fit at W2NAF. It is a model sensitivity choice, without a calibration or coverage probability. The [mathematics](../docs/two-copies.md) and the issued integer certificate determine the prediction without reading either receiver file.

* Under those assumptions, **every** admissible fit puts the true carrier amplitude ratio strictly between 2.066 and 4.825. With the same 7.5% error at the carrier, the measured ratio must be strictly between `2066 × 37 / 43000` and `4825 × 43 / 37000`. The factors 37/43 and 43/37 come from allowing errors in both readings.
* A single admissible fit also allows both observed outer amplitude ratios to be exactly one. Of the three additional channels, only the carrier forces a measurable amplitude change from unity. This is a design criterion for this model and these six measurements. It does not guarantee a stronger signal at the center.
* Keep the original signed carrier offset and exact 200 ms sample intervals for the first W2NAF level. Estimate amplitude as the absolute value of the complex Hann projection divided by the sum of weights, in the original normalization. Round to billionths. For each window take the largest magnitude at ±25, ±35 or ±45 Hz from the center. Require a positive carrier magnitude at least three times this guard in both windows. Compare the later and earlier rounded magnitudes by integer cross multiplication. No phase score, edge frequency or other level can rescue a failed primary prediction.

## Additional diagnostics

Use every level among the original first five that had all six eligible tones at both sites. This gives 1, 2 and 4. At W2NAF and N6GN predict changes at −5 kHz, the carrier and +5 kHz for each of those levels. The 18 attempts include the primary carrier above. Use the same projection, quality test and phase convention as for the original tones, including each window’s own sample origin. Retain all weak attempts without scoring them. The original framing separates the N6GN windows by 10,124 frames at 20,249 samples/s, slightly less than half a second. The fitted common phase slope can absorb that difference.

The posted two-copy points give concrete amplitude and phase predictions. Only the first W2NAF point has a global optimality bracket. Compare the absolute amplitude-change errors in dB with two simple forecasts on exactly the same observations. One leaves the amplitude unchanged. The other predicts the median of the six observed changes in dB. Report the signed, wrapped phase errors separately. These comparisons are descriptive, with no second chance at the primary test. A successful point does not establish a unique delay.

## Order and interpretation

1. Build the issue file from the previously published coefficients and numerical proposals. Check the proof. Publish the rules, code, inputs, certificate and predictions at `predictions-016`. Download the public tag and verify the tree and prediction before computing the reserved projections.
2. Reopen the two recording files with the original identity checks. Project the three reserved frequencies and all guards. Save the full outcome, including failures, and remeasure by a separate implementation.
3. Preserve the issued prediction even if a subsequent examination finds an alternative model or a different time alignment.

A carrier can contain other broadcasts on the same frequency. The six side tones may not come from the same source as the entire carrier. A miss at a supported carrier rules out the *joint* two-copy and error assumptions for those reported coefficients. It cannot rule out all propagation involving two paths. A hit on this necessary condition alone would not demonstrate two rays, propagation change, a specific hardware effect or a traveling ionospheric disturbance.
