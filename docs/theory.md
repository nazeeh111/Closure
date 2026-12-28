# What Closure can measure

An HF receiver sees the phase of a **sum** of signals. Frequency motion can come from a change in propagation, a change in the dominant ray, or an error in the observing system. The instrument offers three distinct tests.

| Evidence | Observable | Assumption that makes it possible |
|---|---|---|
| Multiple shared links at the same epoch | Contrasts, conditional wave coefficients, and a clock-free target for a forecast | A declared common oscillator model and enough independent measurements |
| One beacon on several paths | Conditional timing, period and sets of compatible slownesses | Slow residual clock drift over a fit interval, consistent phase picks and test geometry |
| Two streams receiving the same field | Relative time scaling, differential carrier shift and an intensity fluctuation rate | Sufficient shared fading and a stable relationship between receiver time axes |

The [empirical results](results.md) separate tests of these assumptions from tests of the implementation. Frequency estimation and SigMF integrity come from [QuartzLab](https://github.com/nazeeh111/QuartzLab/tree/v0.1.0). The contributions here are the way the relative clock law is tested on mixed receiver streams, the coupling of rank and explicit counterexamples to acquisition decisions, and the finite enumeration and joint placement calculation for phase-equivalent fronts. These are testable constructions. No priority claim is made for SVD, cross-ambiguity estimation, closure quantities, phase unwrapping or optimal design.

## 1. Measurement model

Write the received baseband signal on link $e$ as

$$
z_e(t)=\sum_j a_{ej}(t)\exp\left[i\left(\phi_{ej,0}-2\pi f_e L_{ej}(t)/c+\psi_e(t)\right)\right]+\eta_e(t).
$$

$L$ is **phase path**, in metres, and $c=299792458$ m/s. Each ray or magnetoionic mode can have a different response. For one isolated line, positive complex rotation gives positive Doppler $\Delta f$. The equivalent rate $y=-c\Delta f/f$ in m/s is positive for increasing phase path. It is not generally vertical velocity. The path derivative includes changes in refractive index and distribution of rays. A derivative of the phase of a sum can be singular at a fade. See [Collins et al.](https://doi.org/10.5194/essd-15-1403-2023) and [the 2025 mode and sidescatter comparison](https://hamsci.org/sites/default/files/pages/hamsci_workshop_2025/posters/HamSCI_2025_P05_Griffiths_Sunrise_V1%20-%20HamSCI.pdf).

[Line extraction](../src/closure/radio.py) uses a periodic Hann spectrum, a local QuartzLab tone refinement and a robust aggregate over 20 s pieces when possible. It rejects clipping, nonfinite samples, unresolved edge peaks, weak peaks below 13 dB above the estimated spectral noise, or a rival at least three bins away with more than half the winning power. A majority of pieces must be accepted. The uncertainty scale is bounded below by half a piece's bin width and by the configured path floor. A Grape CSV instead contributes a median over distinct accepted UTC seconds, with a robust scatter scale. These are working weights. They are neither calibrated confidence intervals nor guaranteed independent errors. Selection by signal quality can bias every subsequent statistic.

## 2. Exact cancellation and what it costs

At a single epoch retain just the measured links. Define

$$
y=G\theta+Nb+\epsilon,\qquad \operatorname{Cov}(\epsilon)=C\succ0.
$$

Here $y$ collects measured rates, $G$ predicts the sky contribution from parameters $\theta$, $N$ maps clock errors $b$ to measurements, and $\epsilon$ is the remaining noise. The positive definite matrix $C$ records noise variances and correlations. The superscript $T$ means transpose.

For fractional clocks each row of $N$ contains a receiver-clock $+1$ and a transmitter-carrier $-1$. The unknowns are signed clock errors in rate units. A local reference has no transmitter or sky term and assumes an independently characterized source. A common additive Hz error within a receiver adds a column proportional to $10^7/f_e$. A different tuner may require its own column. The sky is unrestricted until the operator declares $G$.

To put the residuals on a common noise scale, let $W$ be the inverse of the lower Cholesky factor of $C$ and $U_0$ an orthonormal basis for the orthogonal complement of the columns of $WN$. With $Q=U_0^T W$,

$$
QN=0,\qquad QCQ^T=I,\qquad
\min_b\|W(y-G\theta-Nb)\|^2=\|Q(y-G\theta)\|^2.
$$

**Meaning.** Each row of $Q$ is a weighted sum of links. Clock errors cancel in these sums. Under the declared noise model, each sum has unit variance and the sums are mutually uncorrelated. Removing the clock terms therefore loses no information about how well a wave fits once the clocks are free to vary.

**Proof.** The best nuisance fit is the Euclidean projection of the whitened residual onto the column space of $WN$. Its unexplained part is the orthogonal projection onto $U_0$. Multiplication by $U_0^T$ preserves lengths in that subspace. The other identities follow by orthogonality and whitening. This also explains why overlapping hand-formed differences cannot all be counted as independent data. Compare [Blackburn et al. on closure statistics](https://arxiv.org/abs/1910.02062).

Without pilots or extra columns this is a signed incidence matrix. A connected component with $v$ vertices has rank $v-1$ because the only right null vector is constant on that component. With $m$ edges, $v$ active vertices and $k$ components there are $m-v+k$ independent contrasts. A tree gives none. Parallel observations can create a contrast. Their sky responses might be identical, in which case they still do not reveal the common motion. Extra clock terms change the rank and the software computes it directly.

**Example.** For two stations $a,b$ on two simultaneous channels $1,2$, the signed sum

$$
D=y_{a1}-y_{a2}-y_{b1}+y_{b2}
$$

cancels arbitrary fractional receiver and transmitter errors. It need not cancel an additive IF error on different bands. Running separate unmapped receivers fails this test. No increase in the number of one-beacon stations can restore a missing cycle when their errors are independent and unconstrained.

Stack the projected epochs without filling gaps. For $H=\operatorname{stack}_t Q_tG_t$, a linear functional $\ell^T\theta$ is identifiable exactly when $\ell$ is perpendicular to $\ker H$. If not, adding a null vector alters the requested quantity without changing the data. Here $\ker H$ is the set of parameter changes that leave every fitted combination unchanged. A superscript $+$ denotes the Moore–Penrose pseudoinverse, which chooses the shortest solution when several agree. The reported minimum-norm representative has covariance $H^+(H^+)^T$ on the identifiable subspace under the stated model. A zero in a null direction is not zero uncertainty. The implementation normalizes nuisance columns, uses a relative singular-value cutoff of $10^{-10}$, and compares projected wave amplitudes against a pre-projection scale to suppress roundoff.

[Contrast.witness](../src/closure/inverse.py) constructs the nuisance change needed to make one proposed sky look like another. If $d=g_1-g_2$ and $WN\hat b$ is the projection of $Wd$, the residual distance is $\|Qd\|$. A zero distance proves equivalence for the specified observation set. A nonzero distance is a measure of separability under the noise model. The command line gives a witness on a well-connected observed epoch. Identifiability over the entire run uses every retained epoch.

## 3. Conditional propagation search

[The array solver](../src/closure/waves.py) tests equivalent single-shell geometries on a sphere of radius $R=6371.0088$ km. For equal hops $m$, total ground angle $\gamma$, shell height $h$ and $\alpha=\gamma/(2m)$, one symmetric bounce has geometric length

$$
L_g=2\sqrt{(R+h-R\cos\alpha)^2+(R\sin\alpha)^2}.
$$

The radial sensitivity is $2(R+h-R\cos\alpha)/(L_g/2)$. Rays whose straight segments pass below the horizon of this model are rejected. For odd half-hop ground fractions $(j+1/2)/m$, project the locations to east and north kilometres about the plan origin. With travel bearing $A$ clockwise from geographic north and speed $v$ in m/s,

$$
s=(1000/v)(\sin A,\cos A),\qquad
g_e(t)=\sum_j w_{ej}\exp[i\omega(t-s^Tx_{ej}-\tau_e)].
$$

The real and imaginary parts form two columns of $G$, with path gain and radial sensitivity in $w$. A simultaneous model sets $s=0$. This is an effective mirror approximation. It omits oblique ray bending, winds, the altitude dependence of group and phase velocity and the electron-density profile. An apparent shell-speed coefficient has no automatic interpretation as ion drift. [Chum and Podolská](https://doi.org/10.1029/2018GL079695) illustrate the additional constraints needed for vertical inference.

The solver profiles two amplitudes per grid point. It separately selects a grid point from the first two thirds of the schedule and evaluates the fixed coefficients on the last third. At least eight early and four late usable epochs, two full periods of span, rank two and nonzero energy are required. A candidate must reduce weighted misfit at least 20% versus the common and zero models both in the full fit and in the temporal comparison. This screening rule is not a false-alarm probability. The late comparison and full fit need not select identical parameters. Serial correlation, a large search, incomplete alternatives and uncertain hardware can make the winning parameters misleading.

**Acquisition.** For fixed alternatives $i,j$, let $F(S)=\|Q_S(g_i-g_j)\|^2/2$. This is the expected log likelihood ratio in natural units (the Gaussian Kullback–Leibler divergence for equal covariance) after nuisance elimination. For action $A$ compute $F(S\cup A)-F(S)$, including all new nuisance parameters and cross-covariances. Reprojecting matters. For instance, the first new beacon measurement can add a new unknown and zero information, while the same beacon at two sites closes a cycle. Rank actions by the minimum pairwise increment times availability divided by cost. The library accepts arbitrary covariance and candidate bundles. The field solver uses independent working variances, unit availability and six future epochs at the most connected roster, with up to 60 pairs per added channel family. It assumes proposed reference hardware can actually be supplied. Treat the recommendation as conditional on the candidates and model set. See [goal-oriented design](https://doi.org/10.1137/21M1466542) and [model discrepancy in experimental design](https://doi.org/10.1016/j.jcp.2025.114469).

## 4. Exactly equal wavefronts

The historical one-beacon analysis instead assumes slow residual drift. [phase.py](../src/closure/phase.py) profiles a line plus a sinusoid per site over each two-hour window. Three robust reweightings downweight isolated excursions. It searches a common period, uses circular phase coherence over the projected locations, and reports an alternative direction separated by at least 60°. A fitted delay is only defined modulo the period. A passing fit cannot resolve that ambiguity by itself.

Consider three noncollinear footprints $x_0,x_1,x_2$ with phase delays $d_i$ in seconds and known common period $T$. For the two-row matrix $A$ of baselines $x_j-x_0$ and vector $b$ of delays $d_j-d_0$, **every** exact planar wave has

$$
s_k=A^{-1}(b+Tk),\quad k\in\mathbb{Z}^2,\qquad t_{0k}=d_0-x_0^Ts_k .
$$

Indeed subtracting the first phase equation gives this linear system. Substitution proves the converse. If speed is at least $v_{\min}$, Cauchy–Schwarz bounds each winding by $|b_j+Tk_j|\le 1000\|A_j\|/v_{\min}$. Enumerate those finite intervals, retain the full speed range and reject ill-conditioned geometries. This is exhaustive under the fixed geometry, period and phase convention. It does not localize the source or exclude other physics.

**Design consequence.** For additional location $x$, solve $A^T(u,v)^T=x-x_0$. Its predicted time is

$$
(1-u-v)d_0+u d_1+v d_2+T(uk_1+vk_2)\pmod T.
$$

At a fixed geometry the ability of that receiver to separate any two windings depends on the fractional part of $u\Delta k_1+v\Delta k_2$. A new site that appears distant on a map can supply almost no information. A repeat of an existing site supplies none for this purpose.

For multiple candidates collect the barycentric rows into $B$. The conditional covariance for a route is $V=D_{\rm new}+BD_{\rm old}B^T$. Shared original timing errors correlate all predictions. For each pair with different cycle counts minimize the wrapped Mahalanobis square

$$
\min_{n\in\mathbb{Z}^q}(\delta+Tn)^T V^{-1}(\delta+Tn)
$$

over either route's covariance, choosing the less favorable distance. If the current global upper bound is $M$, any improvement must satisfy $|\delta_j+Tn_j|\le\sqrt{M V_{jj}}$, again by Cauchy–Schwarz. This gives the finite search in [joint_design](../src/closure/aliases.py). Exhaustively compare sets of up to three candidate stations. The score is the worst squared separation times the probability the complete set works, divided by total cost. This assumes independent availability and fixed measured phase labels. A separation in units of assumed scatter is neither a calibrated significance level nor an assurance of propagation. Equal-winding route ambiguities are a separate objective. Do not infer a reflection height from this ranking.

## 5. Relative timing without a reference tone

Suppose two simultaneous recordings share a complex field $x$. Let the second receiver sample physical time $(1+\epsilon)t+b$ and mix a nominal IF $F$. For an otherwise stable tone the frequency offset is $\Delta f\simeq F\epsilon$. To match sample time $t$ of A, look in B at $t+\ell(t)$, where

$$
\ell(t)=-\frac{b}{1+\epsilon}-\frac{\epsilon t}{1+\epsilon},
\qquad \dot\ell=-\frac{\Delta f}{F+\Delta f}.
$$

The inversion $F=-\Delta f(1+\dot\ell)/\dot\ell$ fails at zero slope. An independent LO offset or second timing error destroys the unique IF interpretation. The model predicts a *relationship* between two observables. A fixed-delay fit allows an offset but no slope. A 10 MHz scaling hypothesis predicts a much smaller slope. The physics of time scaling and carrier offset is established in the [synchronization literature](https://doi.org/10.1049/rsn2.12687). The particular test here uses independently measured amplitude lags with a fixed low-IF prediction.

[transfer.py](../src/closure/transfer.py) measures the lag by Pearson correlation between a common central 24 s envelope and each allowed shifted window, averaged across frames. Its acceptance gate is fixed before the verification interval. Flat, displaced or unrelated fields give no usable timing. After time alignment, the complex product $B(t+\ell)A(t)^*$ is proportional to $|x(t)|^2$ times a relative phase factor. This cancels the common field phase even when the field contains several rays. Find the strongest normalized cross-frequency in the first half and check coherence at that fixed frequency in the second half. The phases of the two halves can differ. Multipath that differs between antennas, common interference, AGC, resampling and filters all limit this interpretation. Unrelated distant stations are not interchangeable with two chains sharing fading.

The [field diagnostic](../src/closure/pair.py) fits a robust Theil–Sen lag slope in the first third of 10-minute blocks and tests it later. It separately estimates the relative beat in the early part. The [historical protocol](../experiments/PROTOCOL.md) instead transfers a predeclared slope from another day and uses only an initial intercept per day. They answer different questions.

**An intensity-only observable.** On matched, demeaned intensities $X,Y$ define

$$
r_\Delta=\frac{1}{2\pi\Delta}\sqrt{\frac{\langle(X_{t+\Delta}-X_t)(Y_{t+\Delta}-Y_t)\rangle}{\langle X_tY_t\rangle}} .
$$

The numerator and denominator scale alike under constant positive gain factors, and constant backgrounds cancel. Arbitrary sample-dependent voltage phases also cancel before alignment of the intensities. For an ideal sinusoidal intensity beat of frequency $f_b$ spanning whole cycles the response is $|\sin(\pi f_b\Delta)|/(\pi\Delta)$, up to endpoint effects. It is not a general Doppler width. Interference, real modulation and changing gains also affect it. The [exploratory code](../experiments/fringes.py) rejects clipping before this operation and requires correlation above the specified floor. Independent noise may still affect selection.

## 6. Polarization and frequency structure

For simultaneous orthogonal channels write $v=Je+n$ with a full complex Jones response measured from known fields. The implementation fits $J$ by least squares and rejects unstable inversions. In its voltage convention, $p=(E_x-iE_y)/\sqrt{2}$ and $m=(E_x+iE_y)/\sqrt{2}$, giving $V=|p|^2-|m|^2=-2\,\mathrm{Im}(E_x E_y^*)$. A common frequency error cancels in the simultaneous port difference, provided the estimates track meaningful components. A port below 0.001 times the stronger power is withheld. Actual leakage can exceed this heuristic. Check a held-out calibration state. Opposite signs do not alone label O and X because propagation direction, antenna orientation and local field geometry matter. [Chum et al., December 2026 preprint](https://doi.org/10.5194/egusphere-2026-7596) demonstrate the value of separating modes. No such dual-polarization ground truth is available in the included HamSCI examples.

The band test is also conditional. If offsets on a shared tuner follow $a+bf+c/f$, three frequencies predict a fourth by matching the three basis functions. This probes the restriction of a common frequency response. Treating all HF paths as the same geometric ray is a strong assumption. The [protocol](../experiments/BANDS.md) gives the test and its competing affine prediction.

## 7. What changes an inference

- A single unresolved carrier with independent arbitrary offsets supports no clock-free sky rate. A calibrated reference or a second shared link can change the rank.
- A reproducible periodic signal and a compatible propagation pattern support a conditional TID candidate. Independent time-of-flight, angle of arrival, polarization or colocated GNSS/ionosonde evidence can remove some alternatives. Time-varying ray weights can also produce a shifting peak.
- Neither a geomagnetic index nor a coincident storm selects a wave's source. Separate the solar terminator, common ionization, modal switching, interference, changes in path count and drifting clocks as competitors. Never substitute a quiet-day prior for missing measurements.
- A digest makes the prediction verifiable against its earlier publication. It does not prove an independent chain of custody. In a live campaign use separate operators and the [field protocol](field.md).

## 8. If a new receiver goes offline

The [phase example](../examples/phase.json) comes from the January 2022 fit. Every candidate layout assumes the original three observations remain available. Coverage in the proposed network is uncertain. Should a club favor maximum separation on a good day or protect the experiment against a lost receiver?

Let $M(S)$ be the minimum wrapped separation from section 4 with the proposed set $S$. Each candidate timing measurement has its own noise and shares prediction uncertainty with the others. Define the worst margin after losing a single addition and a weighted score

$$
L(S)=\min_{s\in S} M(S\setminus\{s\}),\qquad
R_q(S)=(1-q)M(S)+qL(S).
$$

Here $q$ is a **scenario**, the chance that exactly one new station is lost. Otherwise every station reports. It is not a per-station failure probability. For any distribution over which station fails, the expected margin is at least $R_q$. A distribution that always removes the weakest link in this sense attains the bound. We recompute the closest rivals and the covariance on every surviving subset. The two hardest models can change.

For each layout $R_q$ is a straight line in $q$. Its interval of optimality is the intersection of $[0,1]$ with all the linear inequalities $R_q(S)\ge R_q(S')$. The [implementation](../src/closure/resilience.py) compares each undominated line with the others. Tied boundaries permit either neighbor. Identical scores use a deterministic representative. This is an exact finite search up to floating-point arithmetic.

| Additions | Optimal range of $q$, approximately | All working | Worst single loss |
|---|---:|---:|---:|
| EM65, FM18 | 0–30.0% | 3.403 | 0.104 |
| EN50, EN52 | 30.0–97.3% | 3.273 | 0.407 |
| EN52, FN31 | 97.3–100% | 1.807 | 0.449 |
| EM48, EN50, EN52 | 0–36.0% | 6.062 | 2.147 |
| EM48, EN50, FM05 | 36.0–89.0% | 5.931 | 2.379 |
| EN50, EN52, FM18 | 89.0–100% | 3.719 | 2.652 |

The table compares layouts **at a fixed size**. Margins are in units of propagated timing uncertainty. A large number can still leave same-cycle alternatives indistinguishable. This test assumes a fixed period, a planar phase model, three possible footprints, equal costs and a 120-second measurement uncertainty per site. It cannot guarantee which path a receiver will see. The best layout can change if those assumptions change.

```sh
closure design examples/phase.json --sites 3 --one-loss --out three.json
closure design examples/phase.json --sites 2 --one-loss --out two.json
```

In the output, `one_loss.envelope` lists the weight ranges and the alternatives that limit each surviving subset. The `one_loss` calculation excludes sites of zero availability. Positive availability values do not specify the failure distribution in this calculation. The original `bundles` score makes a different decision using availability and cost. In [Build an array](https://nazeeh111.github.io/Closure/lab.html#array), move the loss slider, apply the recommended layout, then remove its most consequential site. The displayed example is a design study. No new station was installed.
