# Register 015 · Will the change survive steady tones?

**Prediction before measuring the W2NAF tone amplitudes and phases.** Of the first five high-level steps in the 19:08 UTC test on 15 November 2021, at least **two** will show a guarded spread above **2 dB** at W2NAF. All five must be eligible and below or equal to 2 dB at the N6GN pilot. A separate phase prediction requires at least one early W2NAF step with more than **20°** of departure after its phase allowances, and none at N6GN.

This is a different waveform in the same known files. The [earlier paired comparison](../docs/shape.md) failed to predict recurrence, and the [within-radio subdivision](../docs/band-support.md) suggested that variability or estimation noise inside a second might be important. The two receivers and RF frequencies are confounded. This test cannot locate the source of a change. The goal is to see whether variation survives a direct measurement at steady tones, without estimating filters on a noise sequence.

## What was available

The [reference signal](https://doi.org/10.5281/zenodo.5602094), [public WAV files](clock-holdout.json), clock decisions, names and [prior noise measurements](../evidence/shape-issue.json) were available. The pilot and reference informed the measurement windows, tone selection and thresholds. The signal had been processed for calendar readings on all recordings. The specified W2NAF tone comparison was reserved. No third party controlled access.

The comparison uses the first noise alignment from [014a](SHAPE.md), including the constant carrier translation. The 10 MHz W2NAF carrier was estimated at +17.75 Hz and the 15 MHz N6GN line at zero. Neither time nor frequency will be refit to the tones. The earlier local KiwiSDR file had no supported template match. It is outside this comparison.

## Direct measurement

The reference has ten one-second tone levels starting at second 13 of the waveform. Tone levels fall by about 3 dB per step. Analyze 150–350 ms and 650–850 ms within each level, half a second apart. In each 200 ms window use Hann-weighted complex projections at ±2, ±3 and ±4 kHz after removing the carrier offset. Omit 5 kHz, which is closer to the passband edge. Scale signed PCM by its negative full-scale magnitude. Leave floating samples unchanged. Round amplitudes to billionths in these units and phases to millidegrees.

At each tone and time let $G$ be the largest amplitude projected 25, 35 or 45 Hz either side of that tone. Require a positive on-tone amplitude at least three times the local $G$ at both times. A gain comparison needs at least four of the six tones. An unavailable comparison cannot count as a hit. The reference and N6GN pilot have already been inspected.

**Assumption under test.** Allow an unknown complex error of magnitude at most $G$ in each measured phasor. These are declared sensitivity limits. A neighboring bin cannot bound an interferer precisely on a tone or establish a statistical coverage probability. Report zero, double and triple guards separately. At a larger multiplier, omit any tone whose allowed disk reaches zero.

For measured magnitudes $A,B$ and guards $g,h$ at the earlier and later times, a true amplitude ratio lies in

$$
[(B-h)/(A+g),\, (B+h)/(A-g)] .
$$

Take the greatest lower end across eligible frequencies and divide by the least upper end. Clamp the result to at least one. Its amplitude decibels are the smallest attainable spread of ratios. An arbitrary common gain change, including automatic gain control acting equally on all frequencies in each window, cannot remove the spread. Use the integer comparison $n^{10}>10d^{10}$ for an exact strict 2 dB test on the measured ratio $n/d$. Report a separate test discarding the most favorable single tone for a common-gain explanation.

**Primary decision.** Require the reference and pilot to have all five early gain comparisons eligible, with no guarded spread over 2 dB. Require at least two of all five W2NAF early steps over 2 dB. Missing W2NAF readings never count as hits. The other five, weaker levels are descriptive. Use one guard throughout the decision.

## Separate phase test

For each sign take the phase difference between the two times at each of the three equally spaced tones. Combine with weights $1,-2,1$ and wrap around zero. Overall phase and a phase term linear in audio frequency cancel. A disk of radius $G$ about amplitude $A$ can change phase by at most $\arcsin(G/A)$. Add all six angular allowances with absolute weights, rounding each up to millidegrees and adding one more millidegree for phase rounding. Subtract this allowance from the absolute wrapped result.

A step counts if at least one sign has all three tones eligible and the remaining angle exceeds 20°. Require at least one hit among five at W2NAF and zero among five at the pilot and reference. This result cannot change the primary decision.

These tests apply to the six projected coefficients. An interfering station, time-varying receiver filter, changing echo mixture or spectral leakage may all create a change. A physical explanation needs further measurements.
