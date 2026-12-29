# What can a shared gain explain in a complex spectrum?

We ask whether a table of complex correlations is consistent with two complex waves multiplied by the same real gain. The gain in the model may vary arbitrarily. **Moving from real voltage to this model requires an error allowance that covers the negative-frequency image as well as noise and other mismatches.** Fast real gain can violate that assumption even with exactly two waves. The archive supplies no calibrated error budget.

On 8 April 2024 the [eclipse experiment](echo-results.md) yielded 576 sweeps with two strong components and two visible outer lines in 75 qualifying files. At a hypothetical 5% total correlation error allowance, the calculation excludes the complex model on **144** sweeps at the fitted frequencies. **99 sweeps in 44 recordings** still exclude it when both frequencies and sweep rates are allowed to move. A small lower bound leaves the question open. This was an exploratory analysis after opening all measurements.

[Try the recording](echo-workshop.md) · [Implementation](../src/closure/envelope.py) · [Native measurements](../evidence/envelope.json) · [Integer check](../experiments/envelope_check.py) · [Known inputs](../evidence/envelope-controls.json)

## What changed from the first test?

The [four-line calculation](gain.md) fits a **sinusoid** multiplying two components and bounds the best fit in four complex coefficients. Here the gain may have any shape, including zeros or negative values. We look at **twelve raw complex correlations**, arranged in two overlapping columns of eleven. Error means the length of the change in this table divided by its measured length. Each interior correlation occurs twice in the nominal table. Neither the numbers of exclusions nor the percentages in the two tests are directly comparable.

### Build the table

Keep the start and fitted frequency pair from each selected [sweep](../evidence/echo-lines.csv). Take the original PCM samples over the following quarter second at the recorder's native rate, 44,100 or 48,000 samples per second. Let $t$ be time since this start. Use the real weight $w=\sin^2(4\pi t)$. Let $f_0<f_1$ be the two residual frequencies in Hz and $\Delta=f_1-f_0$. The lower and upper complex reference waves are

$$
u_\ell(t)=\exp\{2\pi i[(400+f_\ell)t+5000t^2]\},\qquad \ell=0,1 .
$$

A bar means complex conjugation. The measured signal is $x$. Form the following table for integer $j$ from $-5$ to $5$.

$$
R_{j,\ell}=\sum_t w(t)x(t)\overline{u_\ell(t)}
             \exp(-2\pi i j\Delta t).
$$

At the original frequencies $R_{j,1}=R_{j+1,0}$ wherever both exist. This is why twelve correlations suffice. For real PCM these correlations include an image from the negative-frequency part of the voltage. The model is on the **complex correlations of a positive-frequency wave**. Image leakage, noise, filtering, imperfect reference and a wrong component choice can all cause discrepancies. The 5% budget would have to cover them together. No calibration in this archive establishes that budget.

### An observable independent of real gain

Suppose a candidate signal is $x'=g(t)(A u_0+B u_1)$ with arbitrary real $g(t)$ and fixed complex $A,B$. Normalize $|A|^2+|B|^2=1$ by absorbing the scale into $g$. Zero output is included. Then the combination

$$
p_j=\overline A R'_{j,0}+\overline B R'_{j,1}
$$

is a Fourier sum of the real sequence $w g |A u_0+B u_1|^2$. Consequently $p_0$ is real and $p_{-j}=\overline{p_j}$. The samples need no uniform spacing for this identity. For a measured table, put the discrepancies into one real vector,

$$
D(R)a=\left(\Im p_0,\,
  \left\{\Re(p_j-\overline{p_{-j}})/\sqrt2,\,
  \Im(p_j-\overline{p_{-j}})/\sqrt2\right\}_{j=1}^{5}\right),
\quad a=(\Re A,\Im A,\Re B,\Im B)^T .
$$

Use $R$ in place of $R'$ to compute these $p_j$. This operation is linear in the four real unknowns. Its length is exactly the distance to conjugate symmetry. For each positive and negative pair the nearest symmetric values are their conjugate average and its conjugate. Each residual has half the mismatch, giving the factor $1/\sqrt2$.

Write $\|R\|_F$ for the square root of the sum of squared magnitudes of the table. For $E=R-R'$, the symmetry discrepancy is a projection of $E(\overline A,\overline B)^T$. A projection cannot increase length and the two coefficients have unit norm. Thus

$$
\sigma_{\min}(D(R))\leq \|D(R)a\|
=\|D(E)a\|\leq \|E\|_F .
$$

The smallest singular value is the smallest discrepancy over all unit vectors $a$. Divide by $\|R\|_F$ to obtain the lower limit on relative error. This is a necessary condition. Passing it does not produce a gain function. With only **four** nominal correlations there would be only three real equations for four unknowns. The minimum over unit vectors would always be zero. Adding outer frequencies makes this test possible.

The general idea of using a linear phase-consistency constraint has precedent in [phase-only sensing](https://arxiv.org/abs/2001.02529). This calculation uses a fixed deterministic pair of radio components and tests a necessary correlation identity. It does not assume random probes or invoke a recovery guarantee.

### What the exact checker establishes

In the [table of measurements](../evidence/envelope.json) the largest nominal correlation magnitude is scaled to $10^8$, then real and imaginary components are rounded to integers. The [independent verifier](../experiments/envelope_check.py) constructs $2D^T D$ and $2\|R\|_F^2$ in integers. For a proposed value $r$, the smallest normalized singular value is strictly greater than $r$ precisely when

$$
2D^T D - 2r^2\|R\|_F^2 I
$$

is positive definite. Clearing denominators and testing positive pivots by successive scaled Schur complements takes four steps. A lower tick $k$ encloses this **lower limit** between $k/10^6$ and $(k+1)/10^6$. The lower comparison is strict unless $k=0$. These are bounds on the statistic calculated from the printed integers. They do not certify the analog samples, the peak choices or the floating-point parameter study below.

### Allow both reference tones to move

A fit to one pair of frequencies can fail because the chosen pair is slightly off. Give each reference its own shift $d_\ell$ in Hz at the sweep centre and its own slope perturbation $b_\ell$ in Hz/s. Multiply $u_\ell$ by $\exp(2\pi i d_\ell s+i\pi b_\ell s^2)$, where $s=t-0.125$. We allow $|d_\ell|\leq F=0.25$ and $|b_\ell|\leq B=1$. These scales correspond to one padded spectrum grid step and one ten-thousandth of the nominal slope. They are sensitivity settings. The test harmonics $j\Delta$ stay fixed. The conjugate symmetry argument still applies even when the two columns no longer overlap.

The following recipe covers the continuum between sampled shifts. Form $T_k$ like $R$, multiplying the summand by $(-2\pi i s)^k/k!$. For each column use the degree-six polynomial with its own frequency shift. Divide each frequency interval into 12 equal parts. At each of the 144 pairs of centres compute the polynomial table $Q$. Let $h=F/12$, $\alpha=2\pi F|s|$, $\beta=\pi B s^2$ and $W=w|x|$. A bound on the table error anywhere in this cell is

$$
\begin{aligned}
C_f &= h\sum_{k=1}^6 kF^{k-1}\|T_k\|_F+
 \sqrt{22}\sum_t W\,\alpha^7/7!,\\
C_b &= B\sum_{k=0}^4\frac{(k+1)(k+2)}{4\pi}F^k\|T_{k+2}\|_F+
 \sqrt{22}\sum_t W\,\beta(\alpha^5/5!+\beta/2).
\end{aligned}
$$

The first line uses a derivative bound for the polynomial and the integral remainder for a complex exponential on the real axis. For the second, expand the slope exponential through its linear term. Multiplying the frequency polynomial by $-i\pi s^2$ uses moments two orders higher. The remaining terms are bounded by $\beta\alpha^5/5!+\beta^2/2$ per unit input. There are 22 entries. The Frobenius bounds allow each column to take different shifts.

Use $C=C_f$ for frequency alone and $C=C_f+C_b$ for both. The previous projection inequality also bounds the change in the smallest singular value by $C$. The norm in the denominator grows by at most $C$. Take the minimum over cells of

$$
\max\!\left(0,\frac{\sigma_{\min}(D(Q))-C}{\|Q\|_F+C}\right).
$$

The implementation uses floating point for this step. It covers the offsets analytically, without enclosing numerical roundoff.

## A counterexample on real voltage

Consider a noiseless recording sampled at 48 kHz over a quarter second. Put $a=2\pi t(400+5000t)$ and $b=2\pi\,16t$. Use the positive but deliberately fast gain and real voltage

$$
g=1+0.6\cos(2a+3b)-0.3\cos(2a-b),\qquad
x=g[\cos a+0.55\cos(a+b)] .
$$

Here $0.1\leq g\leq1.9$. A cosine contains both signs of frequency. The fast gain translates part of the negative-frequency image into the measured band. The nominal statistic for this real input is **22.99%** even though the voltage has exactly the proposed two terms times a shared gain. With complex exponentials in place of the two cosines the statistic is below $10^{-12}$. Run `python -m experiments.image_leakage` to [check the example](../experiments/image_leakage.py). This illustrates a mathematical failure mode. We have no evidence of such fast gain in these radios.

With no sign restriction on gain, *any finite real sample sequence* admits a sample-by-sample explanation. Choose a phase for a single real tone that avoids a zero at every sample. Only finitely many phases modulo a full turn are forbidden. Dividing each sample by the corresponding tone value supplies a signed gain. A physical test using real voltage therefore needs a constraint such as nonnegative gain or a measured bandwidth.

## Results and controls

| Error budget | Fixed frequencies | Both frequencies movable | Frequencies and slopes movable |
|---:|---:|---:|---:|
| 1% | 541 | 518 | 453 |
| 3% | 331 | 288 | 219 |
| 5% | **144** | **129** | **99** |
| 10% | 17 | 17 | 14 |

Each entry counts exclusions among 576 sweeps. At 5% with both allowances, the counts are 64/396 on AB5YO 40 m, 14/92 on AB5YO 60 m, 1/5 on N5DUP and 20/83 on N6RFM. Another 443 sweeps had a strong pair but fell outside the four-line selection. Of those, 36 exceed the relaxed 5% bound. Across **all 1,019 strong pairs** that makes 135 exclusions. These are repeated measurements in one event.

We also constructed delayed copies of all ten sweeps from the archived transmit file with integer delays of 10, 14, 18 and 22 samples at 8 kHz. Each row below represents 40 constructed cases. We tested the imposed pair of frequencies and separately let the spectral peak picker choose them. At 5% the counts were identical for both choices and all three allowance settings.

| Constructed input | Exclusions |
|---|---:|
| Original plus a delayed copy at 0.55 amplitude | 0 / 40 |
| Same pair times a positive gain with three modulation frequencies | 0 / 40 |
| Same pair plus a third copy at twice the delay and amplitude 0.24 | 40 / 40 |
| Two components followed by a delayed linear filter | 40 / 40 |

[Injected controls](../evidence/envelope-controls.json) · [Filter controls](../evidence/envelope-filter.json) · [Construction](../experiments/envelope_study.py)

The last row illustrates a hard ambiguity. Write $L$ for a delay by one interval. A propagation channel followed by a filter can give

$$
(1-0.30L)(1+0.85L)x=(1+0.55L-0.255L^2)x .
$$

The same three terms can come from three delayed inputs. Swapping the two factors leaves the entire recording unchanged. Recording the same output more precisely cannot distinguish the assignments. A second tap **before** one filter or a reference injected at a known point can. This is an example of non-identifiability, with no evidence that any particular receiver contained this filter.

## Reproduce

```sh
python -I -S experiments/envelope_check.py
python -m experiments.reproduce --part envelope
```

The first command checks all nominal certificates without external packages. The second reads the pinned WAVs and the released peak choices, then redoes the native fits, phase checks, injections and frequency calculations. Use `--part echo` first to reconstruct the peak choices from scratch. The [short exercise](echo-workshop.md) shows how to analyze one file. See [phase and missing data](phase-selection.md) for a distinct test of the outer-line signs.
