# Six phase measurements can match nineteen

A sweep that looks like several independent radio paths can come from just two waves and a filter. [The voltage experiment](voltage.md) found an example in which a filter that preserves power at every frequency led to 60 exclusions in 80 constructed trials. A power calibration alone cannot distinguish these filters. Which phase measurements would be most useful if some frequencies were lost?

**For the nine digital responses below, measure 500, 625, 1375, 1500, 2625 and 2750 Hz.** Even after losing any one of these frequencies, this particular set achieves the same mathematical phase-error limit as all 19 frequencies. No set of five does. The sharp limit is about **1.40388 degrees per retained frequency**. Errors must be strictly smaller. At equality two different responses can produce exactly the same observations.

This is a finite mathematical result about a stated experiment. The filters are controlled examples. The theorem does not assign a model to an unknown radio or establish a 1.4 degree accuracy for amateur receivers.

[Try the stereo exercise](calibration-bench.md) · [Proof checker](../experiments/phase_certificate.py) · [All numerical bounds](../evidence/phase-certificate.json) · [Instrument](../src/closure/calibration.py)

## Problem and result

The input grid is $f_k=500+125k$ Hz for integers $0\leq k\leq18$. Write $z_k=\exp(-2\pi i f_k/8000)$. There are nine possible complex frequency responses. One is flat, $H(k)=1$. The others are

$$
H_{a,n}(k)=\left(\frac{z_k-a}{1-a z_k}\right)^n,\qquad
a\in\{0.54,0.80\},\qquad n\in\{1,2,4,8\}.
$$

Each section has unit magnitude. Its phase varies with frequency. The numbers 0.54 and 0.80 are pole locations and $n$ counts identical sections. The model assumes a fixed 8 kHz digital filter. Samples taken at other rates can still be compared at the same physical frequencies.

Choose a fixed subset of bins before seeing any phases. At most $s$ chosen bins may be lost. The surviving phases are

$$
y_k=\theta_m(k)+\alpha+\beta k+e_k\pmod{2\pi},\qquad |e_k|\leq\epsilon,
$$

where $\theta_m$ is the phase of one of the nine responses, $\alpha$ is unknown constant phase, and $\beta$ allows an unknown constant delay. Both nuisance terms are arbitrary. The measurement errors can be different at every bin and need no probability model. Erasure locations are known on receipt. The objective is to recover the response identity correctly in the worst case.

**Proposition.** For each loss count in the table the displayed design attains the largest tolerable error radius available on the whole grid. The displayed size is the minimum that attains that radius. The mathematical radius is a supremum. At the radius itself no decision rule is guaranteed correct.

| Losses allowed | Minimum bins | One optimal set in Hz | Radius in radians, rounded | Safe if below |
|---:|---:|---|---:|---:|
| 0 | 4 | 500, 625, 1625, 2750 | 0.026775140717 | 1.5341° |
| 1 | 6 | 500, 625, 1375, 1500, 2625, 2750 | 0.024502355780 | 1.4038° |
| 2 | 8 | 500, 625, 750, 1250, 1375, 2250, 2375, 2750 | 0.016583138625 | 0.9501° |

The last column rounds down for practical use. The result allows arbitrary processing of the received phases for the upper bound. The construction that attains the bound uses only triples.

## Why three frequencies can cancel two unknowns

For three surviving indices $i<j<k$, let $g$ be the greatest common divisor of $k-j$ and $j-i$. Use the integer weights

$$
w=(k-j,\ i-k,\ j-i)/g .
$$

These weights sum to zero and their weighted indices sum to zero. The weighted phase $w\cdot y$ therefore cancels both unknowns. Integer weights make the result independent of how each measured angle is wrapped. Equal spacing gives the familiar weights $(1,-2,1)$.

Let $|u|_{\rm circ}$ denote the distance of an angle to the nearest full turn. For a triple $t$ define the distance between two hypotheses by

$$
r_t(p,q)=\frac{|w\cdot(\theta_p-\theta_q)|_{\rm circ}}{2\sum |w_j|} .
$$

An error of at most $\epsilon$ at each bin can move a weighted phase by at most $\epsilon\sum |w_j|$. If $\epsilon<r_t(p,q)$ the two predictions cannot overlap on this triple. Different pairs can use different triples.

For each model the [implemented decoder](../src/closure/calibration.py) computes the maximum over surviving triples of the circular discrepancy from its prediction divided by the sum of absolute weights. Choose the model with the smallest maximum. The true model scores at most $\epsilon$. For every competitor with a separating triple the triangle inequality gives a score strictly larger than $\epsilon$. This is a statement about the exact decoder.

**Numerical limit.** The instrument reports `nearest = null` if the two smallest computed discrepancies differ by at most $10^{-12}$ rad. It includes both the actual gap and this tolerance. Extremely close to a sharp radius, even a case strictly below it can therefore be left unresolved. For example, with one missing frequency take the aligned midpoint described below and move toward the first response by $2\times10^{-13}$ rad in maximum norm. The two scores differ by about $4\times10^{-13}$ rad. The [regression test](../tests/test_phase_calibration.py) checks this behavior on all three boundaries. The exact proof does not certify floating-point decisions on noisy voltages.

## The pair that limits the entire grid

For each row below, remove the listed frequencies from the **full** grid. If fewer were chosen, remove just the listed ones that are present. The two models use poles 0.54 and 0.80 in that order. The section counts identify each model completely.

| Allowed losses | Remove in Hz | Section counts | Limiting frequencies in Hz | Weights |
|---:|---|---|---|---|
| 0 | None | 1 and 1 | 625, 1625, 2750 | 9, −17, 8 |
| 1 | 2750 | 1 and 1 | 625, 1500, 2625 | 9, −16, 7 |
| 2 | 500 and 625 | 1 and 2 | 750, 1250, 2750 | 3, −4, 1 |

The **exact radius** for each row is $r_t(p,q)$ using that row's pair and triple. Here is the upper-bound argument. A continuous choice of phase for one section is

$$
-\omega-2\arctan\frac{a\sin\omega}{1-a\cos\omega},\qquad \omega=2\pi f/8000.
$$

One sees this by factoring the numerator as $\exp(-i\omega)(1-a\exp(i\omega))$. The linear term can be discarded. Let $d_h$ be the resulting unwrapped phase difference at bin $h$. Through the two endpoints $i,k$ of the limiting triple draw the straight line $L$. Its residual is zero at both endpoints. On the remaining grid the residual has its other extreme at the middle bin $j$. The [checker](../experiments/phase_certificate.py) verifies the sign and both inequalities at every other surviving bin. The weighted difference at this triple lies strictly between minus and plus half a turn, so wrapping leaves its magnitude unchanged.

The residual range is $|d_j-L(j)|=|w\cdot d|/|w_j|$. Shift the line vertically to centre this range about zero. This is an allowed change in the unknown phase and delay of one hypothesis. Take the midpoint of the two aligned phase vectors. Each hypothesis now needs a per-bin error of at most one quarter of the original range. Since $\sum |w_h|=2|w_j|$, this is exactly $r_t(p,q)$. Wrapping the midpoint gives the same observations from both models. This constructs the ambiguity even if the observer uses every surviving frequency.

## Why the small sets attain the bound

The checker enumerates all 36 pairs of models and every way to lose exactly the allowed number of frequencies from the proposed set. Fewer losses leave extra measurements that one could ignore. For every case it either finds the identical pair and limiting triple above or exhibits a triple whose $r_t$ is strictly larger. The 36, 216 and 1,008 comparisons establish achievability for the three rows. Equality uses the same symbolic expression as the upper bound. The argument does not equate two rounded numbers.

## Why a smaller set cannot do as well

For each design of size one less than the displayed minimum, find a surviving subset and a model pair with a stricter ambiguity. It is enough to fit a line to unwrapped differences with residual range strictly less than four times the claimed radius. For a proposed width $W$ this can be tested directly. Every pair of retained bins $i<j$ must allow a common slope $b$ satisfying

$$
\frac{d_j-d_i-W}{j-i}\leq b\leq \frac{d_j-d_i+W}{j-i}.
$$

If the intervals intersect, all the numbers $d_h-bh$ lie in a range of width at most $W$. The same midpoint argument constructs the obstruction. The program tightens $W$ to allow for rounding of the differences. This covers **969** three-bin designs, **11,628** five-bin designs and **50,388** seven-bin designs. Any still smaller design could be enlarged and ignore the extra measurements, so it cannot do better.

## Check the proof without a scientific library

```sh
python -I -S experiments/phase_certificate.py
```

The checker uses integer and rational arithmetic, with $10^{17}$ units per radian. It bounds pi using the alternating series in Machin's identity, bounds sine and cosine through degree 30, and evaluates the arctangent with an argument of magnitude at most one half. Positive denominators allow interval substitution. Each model angle after removing its linear term is enclosed to within 4,096 integer units. Whole-turn reductions account for the uncertainty in pi. Bounds on the three radii have width below $8.2\times10^{-14}$ radians. The source includes the candidate sets, the adversarial erasures, the model pairs and the triples. It reads no stored numerical answer.

This is a proof by finite verification with an executable checker. Its scope is the stated nine responses, fixed grid, affine phase nuisance and worst-case bounded phase errors. It supplies no optimality guarantee for arbitrary hardware, adaptive probes, a different number of responses or an assumed random error distribution.

## What changed in the design

The first search used equally spaced triples. It found a best six-bin set of 500, 625, 1500, 1625, 2500 and 2625 Hz under a single loss. Its sufficient radius was 0.02139 rad. An [independent search of all 524,288 subsets](../experiments/phase_design.py) gave the [same comparison](../evidence/phase-design.json). Even the full grid under that triple criterion gives only 0.02253 rad. The unequal weights above improve the six-bin limit to 0.02450 rad. The earlier scores measure that specific decoder. The sharp upper bound for the new construction applies to every decoder in the stated problem.

The [stereo demonstration](calibration-bench.md) uses 16-bit versions of the archived technical reference and nine simulated responses. All **405 comparisons** chose the imposed response. These reuse the same waveform and vary the mask. They are a numerical test of implementation under controlled input. A new physical calibration is still needed.
