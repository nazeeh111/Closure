# Supplement to register 011 · Does the phase pattern follow the receiver?

**Additional hypothesis formed on the development group.** The original [register](ECHO.md) averages the cosines of two phase relations. While the held recordings were downloading we noticed an asymmetry in the 40 m AB5YO results. The **high** outer component had a consistently negative signed phase relative to the two strong ones. Its direction was similar whether the higher or lower strong component supplied the reference. The **low** outer component was less consistent.

The files at the other sites and on the second band were acquired in full before this supplement was issued. Their directory entries, sizes, identifiers and complete bytes are available to the process. We had not extracted their later sweep labels or outer phasors. The Austin table remained absent. This is a secondary prediction recorded before running that analysis. It does not change the [first commitment](https://github.com/nazeeh111/Closure/tree/predictions-011), and cannot turn a primary failure into a success.

## An observable that keeps the sign

For each sweep qualifying for the original two-sided phase test, order the four fitted complex coefficients by **increasing dechirped audio frequency**, calling them $a,b,c,d$. The central two are the picked pair. This is a choice of audio convention. It does not imply an ordering in transmitted radio frequency, height or actual time of arrival.

Write $[z]=z/|z|$ for the unit vector in the direction of a nonzero complex number. Define

$$
L=[-ac(b^*)^2],\qquad U=[-db(c^*)^2].
$$

The star denotes complex conjugation. A common complex gain or a phase proportional to frequency cancels after normalization. Replacing a component by an unrelated one usually need not preserve this quantity. In the elementary [instantaneous cubic compression model](../docs/echo-method.md#why-counting-lines-can-count-false-echoes), both products are positive real after the leading minus sign if the two strong coefficients retain their signs. A common negative imaginary part of the upper product is inconsistent with that ideal prediction. It could come from frequency-dependent electronics, gain memory, actual additional paths, tuning, finite windows, propagation changes, the signal generator or the way the lines are selected. A phase residual alone cannot localize its cause.

Apply exactly the 011 limits of 18% for the secondary line and 3% for both outer lines, relative to the originally selected primary. Keep at least four qualifying sweeps per file. Take the complex mean within each file, then give each file equal weight in the group mean. Do not normalize the file means. The length of a mean measures concentration, from zero to one. Compute its angle in radians in the principal range. Compare angles by shortest circular distance. The mismatched upper control uses $[-d_i c_i^* b_j c_j^*]$ for all ordered pairs of different eligible sweeps in the same file, with the same file weighting.

## How much measurement error could change the sign?

Allow a complex change of at most $\epsilon$ in every already fitted coefficient, expressed in units of the original primary magnitude. Hold the frequency choices, ordering and retained set fixed. If a disc of allowed changes excludes zero, the largest angular error comes from a tangent to the disc. An upper bound on the angular error of $U$ is therefore

$$
\delta = \min\left(\pi,\arcsin(\epsilon/|d|)+2\arcsin(\epsilon/|c|)+\arcsin(\epsilon/|b|)\right).
$$

If an involved disc reaches zero use the whole circle. For a measured unit vector $(x,y)$ the greatest possible imaginary part is bounded by 1 if the arc reaches the upward direction, otherwise by $y\cos\delta+|x|\sin\delta$. Average the upper limits within each file. If that mean is negative, the sign is protected even under unfavorable shifts. This is a sensitivity calculation on fitted coefficients. There is no measurement here that guarantees an error budget, and it does not include a different peak winning the fit.

Report the counts at $\epsilon$ equal to 0, 0.01 and 0.03. Also bisect the sign threshold on [0,1] to 38 steps for each eligible file. For a nonnegative observed imaginary part use zero.

## Numbers fixed before measuring the other sweeps

On the **development** recording set, 396 sweeps over 46 of 49 files qualified. The complex mean of $U$ is approximately $(0.8292,-0.4521)$ with angle **−0.4992 radians** and length **0.9445**. The mismatched length is 0.0093. The lower product has mean $(0.4473,0.0807)$. All 46 upper file means have negative imaginary part. Of these, 45 retain the sign under a 1% allowance and 13 under a 3% allowance.

The following criteria are deliberately selected on those results. A held group requires at least half its scheduled files to qualify. The prediction for **AB5YO on 60 m** is that all five statements hold.

1. At least 80% of eligible files have a negative upper imaginary mean.
2. The group upper length is at least 0.65 and exceeds or equals the mismatched length plus 0.25.
3. The upper angle is within 0.20 radians of the development mean angle.
4. At least half the eligible files retain the negative upper sign at 1%.
5. The upper mean real part exceeds or equals the lower mean real part plus 0.15.

Report the same five tests for N5DUP and N6RFM separately. We additionally predict that the same-site angular error is at least **0.10 radians smaller** than the error at each other station. If any group has insufficient coverage, the specificity check is inconclusive. The same-site result alone would not tell us what differs across radios.

[Code](echo_side.py) · [Supplementary commitment and development files](../evidence/echo-side.json)

All comparisons refer to the same historical event. The sites differ in propagation, receiver, range and selection. Do not treat individual sweeps as independent atmospheric replications.
