# How much of a real waveform must be wrong?

A fast positive gain can defeat a test based on [complex correlations](envelope.md#a-counterexample-on-real-voltage). Here we keep the original signed voltage samples. An amplifier can turn a positive value up, down or all the way to zero. A nonnegative gain cannot turn that value negative. This gives a direct test even when the gain is allowed to change independently at every sample.

**On 982 of 1,019 selected sweeps, two fixed-amplitude real chirps times any shared nonnegative gain require more than 10% relative waveform error.** All 144 recordings with at least one strong pair had an exclusion. The other 37 sweeps remain unresolved. This is conditional on the chosen pair, frequency and slope ranges, sample times and ideal chirp shapes. It is an after-reveal calculation. **It cannot count ionospheric paths.**

The decisive control is a filter. In 80 constructed two-wave trials, changing only the phase response caused 60 exclusions. With the known filter undone, all 80 admitted a fit. The original radio chains were not calibrated in this way.

[Raw-sample calculation](../src/closure/voltage.py) · [Every bound](../evidence/voltage.json) · [All-pass controls](../evidence/dispersion.json) · [Phase calibration design](calibration.md)

## Try one real recording

Follow the first part of the [opening-burst exercise](echo-workshop.md) to obtain the AB5YO 14:13 file and define `RX`. Run

```sh
closure echo-voltage "$RX" --percent 10 --out voltage.json
```

The command reads a 16-bit technical WAV, finds the sweep times and pairs, and fits the sign constraints at the native rate. It excludes nine of ten sweeps on this file. The other is open. Compare `minimum_wrong_energy` with `energy`. If the first exceeds one hundredth of the second, the square root of the fraction exceeds 0.10. These fields are sums of squared integer sample values. A different percent on the command line is a new sensitivity check.

## Which signals are in the calculation?

The source is the [HamSCI eclipse archive](https://doi.org/10.5281/zenodo.17326808). The original [peak search](../experiments/ECHO.md#what-the-later-sweeps-must-contain) found 1,580 sweeps. We used all 1,019 with an eligible second line at least 18% as strong as the first. We impose no minimum on the weak outer lines for this check. These are repeated quarter-second observations within one day. The search chose the frequencies using the recordings themselves.

| Receiver | Files with pairs | Strong pairs | Excluded | Open |
|---|---:|---:|---:|---:|
| AB5YO 40 m | 48 | 452 | 436 | 16 |
| AB5YO 60 m | 34 | 238 | 217 | 21 |
| N5DUP 40 m | 27 | 142 | 142 | 0 |
| N6RFM 40 m | 35 | 187 | 187 | 0 |
| All | 144 | 1,019 | 982 | 37 |

The [independent recount](../experiments/voltage_check.py) starts with 640 rows with both phase scores, requires four such rows in the same file, and checks the remaining keys against the gain table. Among the 576 sweeps from the separate [four-line study](gain.md), 549 had an exclusion here. Denominators and error metrics matter. Voltage error, error in a complex correlation table and error in four fitted coefficients answer different questions.

## Sample-level model

Let $x_n$ be the recorded first-channel signed PCM sample in the quarter second starting at a measured [sweep time](../evidence/echo-lines.csv). The sample time $t_n$ in seconds is relative to that start. Times use the recorded sample rate and a start on the 8 kHz search grid. No interpolation of the voltage is needed. For each of the two fitted residual frequencies $f_j$, let

$$
\phi_j(t)=2\pi[(400+f_j)t+5000t^2]+2\pi d_j(t-0.125)+\pi b_j(t-0.125)^2 .
$$

Each frequency can move independently by $|d_j|\leq0.25$ Hz at the sweep centre. Each slope may change by $|b_j|\leq1$ Hz/s. These are sensitivity choices. They are not measured clock or instrument uncertainties. The tested voltage is

$$
y_n=g_n\Re\!\left(A\exp(i\phi_1(t_n))+B\exp(i\phi_2(t_n))\right),\qquad g_n\geq0 .
$$

The two complex amplitudes $A,B$ are constant within a sweep. There is no bound on gain or its rate. An arbitrary overall sign or constant phase can be absorbed into the amplitudes. Independent time-varying amplitudes, other tones, dispersion, noise, a changed carrier pair or timing errors beyond the allowance all fall outside this model. Real-world clock errors can change both phase and amplitude.

Let $v_n$ be the predicted voltage before applying gain. For a nonzero recorded sample there are two cases.

* If $x_n v_n>0$, choosing $g_n=x_n/v_n$ fits the sample exactly.
* If $x_n v_n\leq0$, the closest value has $g_n=0$, with squared error $x_n^2$.

A zero observation always permits zero gain. Thus the smallest squared relative error for fixed amplitudes and chirps is exactly the fraction of measured energy on wrong signs. The gain that attains it can be physically implausible. Permitting this flexibility strengthens an exclusion.

## Covering unknown phases and amplitudes

Write the four real amplitude coordinates as $a=(\Re A,\Im A,\Re B,\Im B)$. Multiplying all four by a positive constant can be absorbed in the gain. The zero vector costs the full measured energy. Every other vector can be normalized so the largest absolute coordinate is one. The [solver](../src/closure/voltage.py) therefore covers eight faces, fixing one coordinate at +1 or −1 and varying the other three in a cube.

At a sample, the row of the design matrix contains $\cos\phi_1,-\sin\phi_1,\cos\phi_2,-\sin\phi_2$ multiplied by the sign of the observation. For a cube let $c$ denote its centre, including the fixed coordinate, and $r$ the half-width in the three free coordinates. Let $D$ be the nominal signed row. A conservative upper bound on the signed prediction throughout the cube is

$$
D c+r\sum_{\ell\ {\rm free}}|D_\ell|
 + \eta_n \sqrt{2\left(1+\sum_{\ell\ {\rm free}}(|c_\ell|+r)^2\right)}.
$$

Here $\eta_n$ bounds the Euclidean change in either pair of sine and cosine entries. The last factor bounds $|A|+|B|$ by Cauchy–Schwarz. A phase change of size $\delta$ moves a unit point at most $|\delta|$, so the allowed changes contribute at most $\pi(0.5|t_n-0.125|+(t_n-0.125)^2)$ to $\eta_n$.

Whenever this upper bound is nonpositive, every model in the cube must pay that sample's energy. Add the costs without double counting. If they already exceed the squared relative allowance times total energy, close the cube. Otherwise divide it into eight equal cubes. A full cover with every leaf closed proves an exclusion. The least cost over the leaves is the reported lower bound. It need not be tight.

The search stops if a box is still unresolved at depth eight, when the node budget prevents further subdivision, or when a promising centre makes this search inconclusive. No partial cover counts. Separately, a proposed coefficient vector at the nominal frequencies can prove feasibility by matching every definitely correct sign and setting the gain to zero on all other samples. The [published rows](../evidence/voltage.json) include the vector and this conservative cost. If neither calculation succeeds, report **open**.

### Numerical safeguards

The cover uses integer inequalities. For this study the input is 16-bit PCM, 44,100 or 48,000 samples per second, and two printed peak frequencies. The implementation also accepts native rates from 8 to 96 kHz. It uses a common integer scale of 100,000 for sine and cosine.

1. Round local time to the nearest 1/32,000,000 s and the printed frequency to the nearest microhertz. For residuals within 40 Hz and a quarter second the nominal instantaneous frequency is at most 2,940 Hz. The phase error in turns is bounded by $2940/64000000+0.25/2000000$.
2. Round to the nearest of 8,192 positions per turn. This adds at most $1/16384$ turn. The total is below 0.000674 rad. The integer sine table uses the first quadrant, $355/113$ for pi and Taylor terms through degree eleven. Argument, Taylor and integer rounding errors together are below 0.6 unit per coordinate. A margin of **72** scaled units covers the two-dimensional error in each sine and cosine pair.
3. Round the absolute distance to the centre upward in units of 0.0001 s, allowing for the time rounding. Use $22/7$ as an upper bound on pi. Multiply through by the dyadic denominator of the cube and round the coefficient norm bound upward. The energy sums use signed 64-bit integers. At most 24,000 values of at most $32768^2$ contribute. Comparisons with a squared percentage use Python integers.
4. Time arithmetic also fits signed 64-bit integers. Reduce the nominal phase modulo one turn before multiplying by 8,192. The largest possible scaled product plus the rounding offset is below $8.39\times10^{18}$.

## Counterexamples and controls

Using the archived reference as input, construct two copies with relative amplitude 0.55 and delays of 10, 14, 18 or 22 samples at 8 kHz. Each of the ten original sweeps yields four cases. The [first controls](../evidence/voltage-controls.json) all admitted a fit at 10%, including a modulated gain, a third copy of amplitude 0.24, and a three-term response that can be factored into an input pair and a delayed filter. The direct sign test also admits the fast positive gain that defeated the complex test. It cannot be used as a detector for three paths.

A separate [dispersion calculation](../experiments/dispersion.py) passes each pair through a stable filter. For one section the output is the previous input plus $a$ times the previous output minus $a$ times the current input. The magnitude response is exactly one. After a local timing search the waveforms are quantized to signed 16 bits. For the inverse check, run the filter on the reversed quantized signal and reverse again. This uses extra samples on both sides and the known coefficients. The original comparison separately quantized the padded and unpadded arrays and repeated the timing and peak searches after inversion. A stricter comparison below holds those choices fixed.

| Number of sections | Exclusions at pole 0.54 | Exclusions at pole 0.80 |
|---|---:|---:|
| Unfiltered | 0 / 40 | 0 / 40 |
| One | 0 / 40 | 0 / 40 |
| Two | 0 / 40 | 0 / 40 |
| Four | 30 / 40 | 30 / 40 |
| Eight | 40 / 40 | 38 / 40 |
| Four, then known inverse | 0 / 40 | 0 / 40 |

Zero exclusions can include unresolved cases. The unfiltered and inverse rows specifically had explicit fits on every example. The four-section cases at pole 0.80 had a median absolute spacing error of only 2.54 microseconds. A good delay estimate can coexist with a poor waveform explanation.

### Hold the actual samples and the entire measurement rule fixed

In a [second control](../experiments/pcm_pair.py), preserve one scale for the reference and both four-section filters. Fix the crop and frequencies from the unfiltered pair. Use the **very same** padded 16-bit vector for the filtered test and as input to the offline inverse. Round the corrected output back to the original integer scale. Each of the [80 comparisons](../evidence/pcm-pair.json) starts with a feasible pair, excludes the filtered version, then admits the corrected version. In the scored window the largest absolute difference between restored and original voltage was one integer count.

The 80 exclusions here and 60 in the first comparison answer different questions. The first lets the picker retime and refit. This one holds the original time and frequencies fixed while changing only the filter treatment. The difference is another reason to report the choice of timing and frequency model.

The practical next measurement is to [sample the receiver’s phase response](calibration-bench.md) on a shared input. The controls do not show that these particular filters were in the radio chain. They show why fitting waveforms without an independent phase calibration cannot settle the propagation question.

## Recheck from the original inputs

```sh
python -m experiments.reproduce --part voltage
```

Run `python -I -S experiments/voltage_check.py` to verify the selection and arithmetic from the published summaries. Use `--offline` on the replay command with the verified eclipse files already present. The run uses the frozen sweep times and frequencies. The [echo replay](reproduce.md#the-eclipse-sounder) regenerates those from the original WAVs. See [tests on sample times, trigonometric rounding, model compatibility and a deliberately wrong carrier pair](../tests/test_voltage.py).
