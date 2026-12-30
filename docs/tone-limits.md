# Exact limits on a common gain and delay

Read [what happened in half a second](tones.md) first. This note describes an after-reveal inverse problem on the released tone measurements. It addresses what a particular model can explain. There is no assumed noise distribution.

[Search](../src/closure/phasor_error.py) · [44 sets of gain intervals and witnesses](../evidence/phasor-study.json) · [Independent verification](../experiments/phasor_check.py) · [Verified bounds](../evidence/phasor-check.json)

## A common explanation with errors in both readings

Use one signed integer $k$ per tone, in kilohertz relative to the carrier. Let $x_k$ and $y_k$ be the two observed complex coefficients. Their magnitudes are $A_k$ and $B_k$. Let $g_k$ and $h_k$ be the chosen error scales. With one common tolerance $e$, the two true values may lie anywhere in disks of radii $eg_k$ and $eh_k$ about the readings.

* For a fractional error, take each scale equal to its measured magnitude.
* For a local interference allowance, take each scale equal to its largest measured neighbor amplitude.

The proposed explanation allows a positive overall gain $s$, a common phase $\alpha$ and a delay term $\beta$ with one full turn of ambiguity per kilohertz. In radians, it multiplies each true earlier coefficient by $C_k=s\exp(\mathrm{i}(\alpha+k\beta))$ to obtain the true later coefficient. It allows a different fixed response at every tone. A millisecond added to a delay is indistinguishable on this frequency grid. The fit does not recover absolute travel time.

The two disks for the later value intersect exactly when

$$
|y_k-C_k x_k|\le e(h_k+s g_k).
$$

This criterion is both necessary and sufficient. Multiplication by $C_k$ maps the first disk to a disk of radius $esg_k$. If their centers are close enough, take the point along the joining segment that divides it in proportion to the radii. Its preimage under $C_k$ is an admissible earlier value. Do this separately at each tone using the same $s,\alpha,\beta$. The construction includes cases where a disk contains zero.

The problem is to find the smallest simultaneous tolerance. Allowing a different gain or delay on each tone would answer a different question.

## Ruling out every possible gain

Put $t=s/(1+s)$, so all positive gains lie inside $0<t<1$. Let $p_k$ be the measured later phase minus the earlier phase. For fixed phase residual $\theta=p_k-\alpha-k\beta$, square the disk condition and multiply by $(1-t)^2$. The necessary and sufficient inequality is

$$
A_k^2 t^2 + B_k^2 (1-t)^2
-2A_k B_k t(1-t)\cos\theta
-e^2[g_kt+h_k(1-t)]^2\le 0 .
$$

The search covers the **closed** unit interval, including the limiting gains when proving an exclusion. Given a short interval of $t$, the left side is a quadratic. In Bernstein form it is a convex combination of three control values. These are obtained by substituting the left endpoint into both factors, the right endpoint into both factors, and the average of the two mixed substitutions. At least one value must be nonpositive in a feasible interval. Each gives a necessary alternative in the form of a lower limit on the cosine. Use the most permissive angle from these alternatives. If no alternative works for one tone, the entire interval is excluded.

For the remaining tones this gives closed arcs of allowed phase around $p_k$. Unwrap one arc. For each other arc consider the integer turn shifts that could give an overlapping intercept interval for some slope in one turn. Every pair of intercept intervals gives two inequalities on slope. Intervals on a line have a common point exactly when every pair intersects. The solver intersects the slope constraints and branches only over possible turn shifts. For microdegree endpoints, all resulting slope endpoints have denominators dividing 840, the least common multiple of 1 through 8. This calculation makes no uniform grid approximation of the delay.

If the outer arcs have no common phase and delay, the gain interval is excluded. Otherwise test the midpoint with inner arcs and subdivide if needed. A successful midpoint supplies exact rational gain, offset and slope for the upper bound. The search keeps its last verified lower and upper endpoints if a numerical or work limit prevents further refinement.

## A second way to check the proof

The checker imports no search implementation. It reads the [registered selection](../evidence/comb-prediction.json), [target values](../evidence/comb-outcome.json) and the gain partitions. The 44 fits cover both sites, both error scales, the five strongest steps and every first-level single-tone omission.

1. Confirm that the lower-bound intervals abut exactly, covering zero through one.
2. Derive an outer phase width by testing the quadratic at the two endpoints and its interior minimum. Bound the cosine by interval arithmetic, with a rational bound on pi from an arctangent identity. Floating point proposes a width. Only the rational check can exclude an angle.
3. Intersect the phase strips independently. At least two different nontrivial strips give a bounded polygon in an unwrapped phase plane. A nonempty polygon has a vertex, possibly a point or a line endpoint. Enumerate every pair of boundary lines and every possible turn difference modulo the index separation. Test each vertex on every remaining strip. If only one strip is present, the phase constraint alone cannot exclude the interval.
4. At the upper bound, substitute the stated rational gain and angles directly into the disk conditions with conservative cosine rounding. All must hold together.

The [verification](../evidence/phasor-check.json) excluded 402 gain intervals using magnitude alone and 6,731 with phase constraints. The interval count depends on subdivision and is not a sample size. Both proofs take the recorded integer amplitudes and millidegree phases as input. Model mismatch, quantization before demodulation and calibration uncertainty need separate treatment.

## A concrete field choice

For the first W2NAF step, deleting +2 kHz makes it easiest to explain the remaining observations with a common gain and delay **under relative errors**. The required maximum error falls from 46.08–46.09% to 23.33–23.34%. Under the **local guard** assumption the most consequential tone is −2 kHz, where deletion reduces the required guard multiplier from 4.7111–4.7112 to 3.2906–3.2907.

If an observer can independently check a single frequency, which to check depends on the uncertainty they expect. A receiver with uncertain fractional calibration should prioritize the +2 kHz response on this step. With uncertainty proportional to local spectral interference, check −2 kHz first. If both are available, record both sides. These are retrospective choices for a repeat under similar conditions. An as-yet unmeasured event can have a different most useful frequency.
