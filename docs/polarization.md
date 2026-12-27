# Can a polarization split survive a bad receiver clock?

A common oscillator can scramble both voltage channels in the same way. Multiply one channel by the complex conjugate of the other at each instant. The shared phase disappears before a spectrum is calculated. A remaining oscillation measures how fast the two phases separate. An uncertain antenna response can mix these channels. This page derives a conservative range for the possible peak locations after that mixing.

This diagnostic expects two phase-coherent orthogonal receive channels. [Calibrate the pair](field.md#calibrate-two-coherent-polarization-channels) and centre both channels on the same carrier. For a 10 MHz recording at 10 complex samples/s, one possible invocation is

```sh
closure split x.sigmf-meta y.sigmf-meta --jones calibrated.json \
  --relative-bound 0.03 --width 1 --out split.ndjson
```

The bound here is illustrative. It means **at each sample the error in the recovered two-component voltage vector is at most 3% of the length of the true vector**. The bound must cover the residual response over the relevant time, frequency band and polarization states. A fit residual of 3% on an example file does not certify this bound. Use extra calibration states, vary input level, check for signal loss and repeat before and after a recording. If no such bound is justified, vary it as a sensitivity parameter and report that limitation. Use zero only to describe the recorded voltages.

## Reading the measurement

The command processes matched whole minutes. It returns two separate results for the first and second halves. A positive frequency means the mathematical plus port rotates faster than the minus port. The choice of antenna axes and voltage convention matters. Neither sign establishes which magnetoionic mode was observed. A steady tone shared between ports may be leakage. A time-varying ratio may reflect several rays, modulation or electronic mixing.

- `peak_hz` is the maximum on the sampled frequency grid. `peak_set_hz` lists intervals that may contain the strongest frequency of the ideal cross spectrum under the stated error bound. The list can be disconnected. It is an outer bound. Some frequencies inside it may be impossible.
- `shared_peak_set_hz` is the intersection of the two sets, relevant only if a common peak is assumed. An empty intersection rules out that assumption within the model and search interval. The algorithm gives no information about larger, unsearched frequencies.
- `signed candidate` requires one narrow shared interval that excludes zero, no winning grid edge and normalized cross amplitude at least 0.6 in both halves. Weak, broad, zero-compatible and drifting signals can lead to other statuses. These screening rules do not assign statistical confidence or establish a physical mode.
- Arbitrary **common** phase errors disappear. Relative sampling skew, independent oscillators, direction-dependent antenna errors, and unknown sample rate scaling remain. The result bounds the maximum of the windowed spectrum for a specified voltage perturbation. It does not bound a ray’s intrinsic Doppler in noise or multipath.

## Why the intervals cover a peak

After applying the inverse response, call the two circular voltages $p_n$ and $m_n$ at sample time $t_n$. Define these ports as in the [measurement model](theory.md#6-polarization-and-frequency-structure). Let $w_n$ be nonnegative Hann weights. A star denotes complex conjugation. The absolute cross spectrum is

$$
S(f) = \left|\sum_n w_n p_n m_n^* \exp(-2\pi i f t_n)\right|.
$$

Multiplying both ports by any common unit-magnitude factor at each sample leaves every summand unchanged. For two tones with the same varying envelope and frequency difference $d$, the summands have a common phase at $d$. By the triangle inequality $d$ is a maximizer whenever it lies inside the search. A common amplitude change reweights time and can change the spectrum of a more general signal.

### Response error

Write the measured vector $z_n=(p_n,m_n)$ and true vector $u_n$. Assume $\|z_n-u_n\|\le e\|u_n\|$ with $0\le e<1$. This follows, for instance, if the residual linear response differs from identity by an operator of norm at most $e$. The triangle inequality also gives $\|z_n-u_n\|\le \eta\|z_n\|$ with $\eta=e/(1-e)$.

Let $A$ and $B$ be the square roots of the weighted energies of the two measured ports and let $E=A^2+B^2$. The two weighted error norms $a,b$ obey $a^2+b^2\le\eta^2E$. Expand the product of the two true voltages about the measured ones. The change in the absolute spectrum at any frequency is at most

$$
aB+bA+ab \ \le\ (\eta+\eta^2/2)E = D .
$$

The two linear terms follow by Cauchy–Schwarz, and $2ab\le a^2+b^2$ bounds the quadratic term. When either measured port has norm at most $\eta\sqrt{E}$ the algorithm reports a weak port. It does not rely on a division by a potentially negligible channel.

### Between grid points

Centre the sample times on the window. This adds a phase factor of unit magnitude to the complex sum and cannot alter $S$. For any two frequencies, the absolute change in $S$ is bounded by the frequency difference times

$$
L=2\pi\sum_n w_n |p_n m_n^*|\,|t_n|.
$$

This follows from the triangle inequality and the unit-circle chord being no longer than the arc. For a grid point $f_k$ let $r_k$ be the farthest distance to an edge of its nearest-neighbor cell, clipped to the search domain. Write $M$ for the largest measured grid value. The ideal maximum is at least $M-D$. Within the cell the ideal spectrum is at most $S(f_k)+L r_k + D$. Consequently the entire cell can be excluded when

$$
S(f_k)+Lr_k+2D < M .
$$

The [implementation](../src/closure/polarimetry.py) divides both sides by the fixed measured product $AB$, retains ties and adds a small floating-point tolerance. The inequalities are exact in real arithmetic. The numerical implementation uses ordinary double precision. It is not a formal interval arithmetic certificate.

## Test on recorded fading with injected polarization

The [bench](../experiments/polarimeter.py) used every fifteenth minute of W2NAF’s archived 10 MHz multiband channel on three days, dropping incomplete, clipped or silent inputs. A recorded scalar waveform supplies a **common complex envelope** for two artificial ports. One port is shifted by alternating +0.173 and −0.173 Hz, the other scaled by 0.72. The residual response has 3% off-diagonal mixing, with identical errors in the original and scrambled comparisons. The second comparison also multiplies both ports by a different random phase at every sample. These voltages deliberately satisfy the single-split model. They are not real dual-polarization measurements.

| UTC day | Usable / scheduled | Signed candidates | True value inside | Separate line estimates within 0.015 Hz | After phase scrambling, separate lines |
|---|---:|---:|---:|---:|---:|
| Apr 8, 2024 | 88 / 96 | 70 | 88 | 63 | 0 |
| May 10 | 85 / 96 | 79 | 85 | 37 | 0 |
| May 11 | 96 / 96 | 79 | 96 | 44 | 0 |

The intervals and screening decisions were unchanged by scrambling. The two separate line fits lost support. The common-peak method marked 41 of 269 nonzero-split cases ambiguous. It withheld the sign on every zero-split case and flagged every leakage-only and half-window sign reversal control. All archived inputs are at one site. The test verifies algebra and processing on recorded envelopes. It does not establish the performance of an antenna, the size of a real calibration error or the prevalence of multiple ionospheric modes.

[All trial rows](../evidence/polarimeter.json) · [Reproduction](reproduce.md) · [Research context](literature.md)
