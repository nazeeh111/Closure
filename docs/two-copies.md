# Where would a second copy give itself away?

[Prediction before measurement](../experiments/RAYS.md) · [Issued numbers and proof](../evidence/ray-prediction.json) · [Independent checker](../experiments/ray_check.py) · [Earlier six-tone study](tones.md)

**Measure the carrier.** On the first W2NAF level, a model with two delayed copies of the same signal allows *both* outer tones at ±5 kHz to look unchanged. In contrast, it forces the measured carrier amplitude to grow by a factor between **1.78 and 5.61**, rounded. This prediction allows 7.5% error in each complex reading, including those of the carrier. It uses only the six reported tone pairs at ±2, ±3 and ±4 kHz.

The level was chosen after measuring those six tones. The error allowance is a sensitivity setting chosen to leave some room above the best fit. No receiver calibration is known to guarantee it. A second transmitter on the center frequency need not share the same response. [Register 016](../experiments/RAYS.md) sets out what would count as a miss.

## Why a forecast is possible

Imagine hearing a direct sound and its echo. A slight change can reinforce one frequency and cancel another. An equalizer of unknown shape makes the spectrum at one instant hard to interpret. If the equalizer stays fixed, compare the change at each frequency with itself. The equalizer drops out. The unknown echo amplitudes cannot set every frequency independently.

On the [same six tone pairs](../evidence/comb-outcome.json) a single common gain, phase and delay needs [at least 46.08%](tone-limits.md) complex error in some reading. Allowing two delayed copies changes the answer.

| Question about the strongest W2NAF level | All choices excluded through | A construction works at |
|---|---:|---:|
| Minimum error as a fraction of each observed magnitude | 6.49690% | 6.49692% |
| Minimum error in multiples of each local guard | 0.7545 | 0.7546 |

One guard means the largest measured amplitude among six nearby frequencies. These are two different error descriptions. Neither measures what fraction of the signal came from the ionosphere. Extra digits locate a mathematical limit for rounded data. They give no increase in hardware precision.

### A concrete prediction versus all possible predictions

The first construction has a delay separation of about 108.48 microseconds modulo the frequency spacing and exchange of the two copies. Its phase slope corresponds to about −32.04 microseconds in the convention below. It predicts carrier growth by a factor of 2.904, or +9.259 dB. These are *one* set of fitted parameters. Calling either number a measured path delay would require further assumptions.

A stronger question is what **all** fits have in common. At 7.5% error, call the true ratio of later to earlier carrier amplitude $r$. Two exclusion proofs and two constructions give

| Quantity | Strict lower bound | Strict upper bound |
|---|---:|---:|
| Infimum of $r$ | 2.066 | 2.067 |
| Supremum of $r$ | 4.824 | 4.825 |

This encloses the extrema. It does not claim every intermediate value occurs. One construction at the same allowance gives true ratios of about 1.023 and 1.072 at the two outer tones. Both permit equal measured amplitudes across time. The carrier is therefore the **only** one of these three channels with a guaranteed departure from no measured amplitude change. This criterion does not require a probability distribution for noise or for the unknown delay.

## The two-copy model

Use $k$ for signed kilohertz from the recorded carrier. At each frequency let $F_k$ be any fixed complex response. It absorbs the transmitted level, the receiver filter and any fixed frequency-dependent effect common to the two snapshots. Let $x_k,y_k$ denote the measured complex coefficients. The ideal earlier and later signals are

$$
X_k=F_k D_k,\qquad Y_k=F_k z^k N_k,\qquad |z|=1 .
$$

Write $c=\cos h$ and $v_k=(\cos(kh),\sin(kh)/\sin h)^T$. Then $D_k=v_k^T d$ and $N_k=v_k^T n$ for two independent complex pairs of numbers $d,n$. For $0<h\le\pi/2$ these are linear combinations of $\exp(ikh)$ and $\exp(-ikh)$. Thus they describe two copies with a fixed relative delay. A common delay of both copies can be absorbed into $F_k$ at the first epoch. Its later change contributes $z^k$.

The relative phase advance per kilohertz is $2h$. Adding a millisecond to a delay changes none of the integer tones. Exchanging the two copies reflects a separation within that period. The full range of distinct separations is therefore 0–500 microseconds. A positive phase slope has the sign of $\arg z$ here. A conventional positive *time delay* gives a negative phase slope under the negative-exponent Fourier convention. A changing sample origin can have the same effect. We search the entire circle. The limit $h=0$ admits the enlarged basis $(1,k)^T$ in exclusion tests, so even nearly cancelling paths at arbitrarily small separation are covered. Feasibility examples always use $h>0$.

### Errors on both measurements

Allow $|X_k-x_k|\le e g_k$ and $|Y_k-y_k|\le e b_k$. The scales are the measured magnitudes for a fractional allowance or the neighboring guards for a local allowance. Eliminating $F_k$ gives

$$
|y_k D_k - x_k z^k N_k| \le e(b_k |D_k|+g_k|N_k|).
$$

This follows by cancellation and the triangle inequality. For a nonzero $D_k$, the reverse construction intersects two disks, as in the [single-response calculation](tone-limits.md). Set $R_k=z^kN_k/D_k$. The possible later values lie in disks centered on $y_k$ and $R_k x_k$ with radii $e b_k$ and $e g_k|R_k|$. Divide the segment between the centers in proportion to the radii. If $R_k$ is zero one can take the later value zero and keep the earlier reading. The construction checks every earlier denominator. An exclusion may safely include degenerate extra solutions.

For an unmeasured tone with ratio $r=|R_k|$ and the same fractional error $e<1$, the possible measured amplitude ratios lie between $r(1-e)/(1+e)$ and $r(1+e)/(1-e)$. These factors are attainable by changing only the two measured magnitudes. Substituting $e=3/40$ gives the 37/43 and 43/37 factors in the registered forecast.

## How to rule out every clock and separation

A numerical fit can supply a possible answer. A proof that nothing else works must also cover the spaces between search points. We use a collection of small positive definite matrices to exclude whole rectangles of parameters at once.

For any positive $t$, $(u+v)^2\le(1+t)u^2+(1+1/t)v^2$ for nonnegative $u,v$. Apply this to the right side of the squared error inequality. Subtract the larger right side from the left and sum over frequencies with nonnegative weights. Any feasible $d,n$ must give a nonpositive sum. The result is a Hermitian quadratic form on $(d,n)$, in blocks

$$
H = \begin{pmatrix}P & -C \\ -C^* & Q\end{pmatrix}.
$$

The star denotes conjugate transpose. Each diagonal block is a real weighted sum of $v_k v_k^T$. The cross block is a complex weighted sum of $z^k v_k v_k^T$. The [integer construction](../src/closure/ray_model.py) rotates each pair by its earlier measured phase, enlarges the error for numerical rounding, and rounds diagonal coefficients downward. Thus a positive definite matrix still excludes a solution. The numerical weights and choices of $t$ can be poor without creating a false exclusion. They only need to cover the domain together.

To exclude a ratio at most $r$ at the carrier, add a nonnegative multiple of $|N_0|^2-r^2|D_0|^2$. For the opposite inequality reverse the sign. Each expression is nonpositive under the alternative being excluded. At most one rank-one term in each diagonal block can be negative.

### Four signs to check

Write $p=\det P$, $q=\det Q$, $s=\mathrm{tr}(\mathrm{adj}(Q)C^*\mathrm{adj}(P)C)$ and $d_C=|\det C|^2$. Here adj denotes the adjugate, which multiplies a matrix into its determinant times the identity. Check strict positivity of

$$
p,\qquad q,\qquad 2pq-s,\qquad pq-s+d_C.
$$

Positive determinants make both diagonal blocks positive definite because neither can be negative definite with at most one negative rank-one term. Let $L=P^{-1/2} C Q^{-1/2}$. The last two expressions divided by $pq$ are the trace and determinant of $I-L^*L$. For this two-by-two Hermitian matrix, both being positive is equivalent to both eigenvalues being positive. The Schur complement then gives positive definiteness of $H$.

### Checking the continuum with integers

The key simplification is $\det(v_i,v_j)=\sin((j-i)h)/\sin h$. This is a polynomial of degree $|j-i|-1$ in $c$ for distinct tones, by the sine addition rule. Diagonal and cross determinants use squares of these differences. The trace uses products of four differences with even total degree. With indices between −4 and 4 the largest difference is 8, so each sign is a polynomial of degree at most 14 in $x=c^2$. The highest clock harmonic in the squared cross determinant is at most $(4+3)-(-4-3)=14$. The trace uses at most 8.

Use $z=(1+i t)/(1-i t)$ with $t=\pm y/(1-y)$, $0\le y\le1$. This covers the two semicircles, including the endpoints by continuity. Multiplying the last two expressions by $((1-y)^2+y^2)^{14}$ clears the denominators. Their degrees are at most 14 by 28 in the unit square. Convert to the Bernstein polynomial basis, whose nonnegative basis functions sum to one. If every coefficient is positive, the whole rectangle is positive. Otherwise bisect a coordinate with the de Casteljau construction and try again. Failure to cover a rectangle is inconclusive.

The [proof generator](../src/closure/ray_proof.py) expands sine polynomials and clock harmonics. The [second implementation](../experiments/ray_check.py) instead evaluates the block entries at integers, interpolates the polynomials exactly, and checks each leaf of the published subdivisions. It also verifies rational response constructions and all 18 point forecasts. Neither proof requires trusting convergence of a nonlinear optimizer. The phase enclosures use the exact reported millidegrees. They do not cover unreported measurement errors beyond the stated allowances.

## Reproduce without the recordings

From a source checkout run

```sh
python -I -S experiments/ray_check.py
```

This reads the original six-tone measurements, the [numerical proposals](../experiments/ray-candidates.json), the issued file and its pinned inputs. No external packages or samples are needed. Changing one proposed fit, bound or measurement can invalidate the proof. A separate reproduction of the original tones is described in [register 015](tones.md#reproduce).
