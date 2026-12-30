# How much change survives an unknown delay?

This note explains the [repeated signal experiment](shape.md). It starts with a model for the measured response in a short frequency band. The conclusions depend on the measurement model. They do not certify a particular propagation path.

## An observable of two receivers and two signals

Let $H_{r,i,k}$ be the complex number that best multiplies a known reference spectrum to match receiver $r$ in state $i$ and band $k$. The estimate is a least-squares projection across the Fourier bins inside that band. We use 76 bands on a grid of 90 consecutive signed frequency intervals, nominally 100 Hz apart. The unused entries are zero. A state can be a part of either transmitted noise sequence. [Exact windows and normalization](../experiments/SHAPE.md).

Suppose the coefficients factor as

$$
H_{r,i,k} = g_{r,i}\,B_{r,k}\,T_{i,k}\exp(2\pi\mathrm{i}k d_{r,i}).
$$

* $g$ permits a different gain and phase at each receiver and time.
* $B$ permits any fixed spectral shape per receiver, including a static channel.
* $T$ permits any spectral change shared by the two recordings.
* $d$ permits a free slope of phase with frequency. Its units are turns per band.

Write $W$ and $N$ for the two receivers. Form two vectors with entries

$$
X_k=H_{W,i,k}H_{N,j,k},\qquad
Y_k=H_{N,i,k}H_{W,j,k}.
$$

Each product contains the same $B$ and $T$ terms. Therefore $X_k=c\exp(2\pi\mathrm{i}ku)Y_k$ for some complex scalar $c$ and some real $u$. This is a necessary consequence of the factorization. The calculation never divides by a weak band. An absent factor can conceal a difference. If either entire vector vanishes we withhold the comparison.

## Matching without a preferred lag

Let $\|X\|$ denote the square root of the sum of squared magnitudes, and similarly for $Y$. Compute

$$
S=\max_{0\le u<1}
\left|\sum_k X_k\overline{Y_k}\exp(-2\pi\mathrm{i}ku)\right|/(\|X\|\|Y\|).
$$

The magnitude eliminates overall phase. Normalization eliminates scale. The maximum allows every slope. A full turn per band corresponds to a nominal delay period of 10 ms. A maximizing slope cannot distinguish delays separated by this period. The comparison is invariant to an affine phase applied to the **estimated coefficients**. A time shift before extracting a finite waveform segment can change which samples it contains. Frequency spreading, clipping or a moving receiver passband can also affect the estimates.

## A sharp error bound with an attaining correction

Ask for the smallest $e$ such that each product vector can be changed by at most $e$ times its own norm and the two corrected vectors agree after an arbitrary scale and phase ramp. Then

$$
e_*=\sqrt{(1-S)/2}.
$$

**Lower bound.** Fix a delay and a candidate common line through the origin in complex vector space. Normalize the two inputs after this delay, calling them $x$ and $y$. Orthogonal projection onto a unit direction $v$ on the line is the least costly correction. The squared relative costs are $1-|v^*x|^2$ and $1-|v^*y|^2$. Their maximum is at least their average. The largest eigenvalue of $xx^*+yy^*$ is $1+|x^*y|$, from the two-by-two Gram matrix. Thus the maximum cost squared is at least $(1-|x^*y|)/2$, which is at least $(1-S)/2$ for any allowed delay.

**Attainment.** Use a maximizing delay and rotate the second input by a constant phase to make the inner product real and nonnegative. Project both unit vectors to their mean $(x+y)/2$ and restore the original scales, phase and delay. Both corrections have the claimed norm. This construction pertains to the two product vectors. Different restrictions on the original samples need a separate argument.

One implication for the individual coefficients is immediate. If every coefficient changes in complex magnitude of the **error** by at most $a$ times the original coefficient magnitude, the product changes by at most $2a+a^2$ times its original magnitude. This follows by expanding the product and using the triangle inequality. The normalized product-vector cost is then at most $2a+a^2$. Any such repair must satisfy $a\ge\sqrt{1+e_*}-1$. This is only a lower bound on that different repair problem.

## Bounding the continuous maximum independently

The fast calculation in [shape.py](../src/closure/shape.py) evaluates a 65,536-point Fourier grid. Multiplying the normalized trigonometric sum by a unit phase centers the indices at zero, so their absolute values are at most 44.5. By Cauchy–Schwarz the sum of absolute normalized coefficients is at most one. In radians the second derivative norm of the centered sum is bounded by $44.5^2$. Interpolation on a segment of length $h$ has error at most $44.5^2h^2/8$. This follows by integrating the second derivative with the linear interpolation remainder kernel. A chord stays inside the larger endpoint radius. Therefore the greatest sampled magnitude misses the maximum by at most 0.00000228.

The [independent checker](../experiments/shape_check.py) uses the quantized integers, no FFT and a different grid. For $-1\le q\le1$ the two signs of

$$
z(q)=\frac{1-q^2+2\mathrm{i}q}{1+q^2}
$$

cover the unit circle. At $q=j/m$ both coordinates are rational. Evaluate the polynomial in $z$ from highest degree down. At each multiplication round each coordinate down to an integer before adding the next integer coefficient. A unit rotation preserves accumulated error. Each step contributes less than two more units of Euclidean error. The integer square root gives lower and upper norm bounds. The denominator is also bounded with an integer square root.

A step $1/m$ in $q$ covers at most $2/m$ radians. For a polynomial of degree $D$ the chord argument therefore costs at most $D^2/(8m^2)$ in normalized magnitude. Subdivide the arc with the largest possible value until the global bracket has width at most $10^{-9}$. The [released bounds](../evidence/shape-check.json) include the rational point furnishing the lower bound for each of eleven comparisons. These are mathematical bounds on the posted integers. Errors in the received waveform or reference alignment are separate.

## Three-band phase test

Form $z_k=X_k\overline{Y_k}$. For equally spaced bands $a,b,c$, the phase of $z_a z_c\overline{z_b}^2$ vanishes modulo one turn whenever the factorization holds and all terms are nonzero. The weights $1,-2,1$ annihilate both the intercept and slope. The sum of their absolute values is four. Each product phase contains four original coefficient phases. An error bound of $d$ degrees per original phase permits up to $16d$ degrees of circular deviation. The reverse implication need not hold across multiple overlapping triples. The registered test required success on two disjoint triples chosen before scoring.
