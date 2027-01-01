# How many fixed distance profiles are enough?

[Measurements](mixtures.md) · [Exact calculations](../src/closure/profile_count.py) · [Machine-readable proofs](../evidence/profile-study.json) · [Independent verifier](../experiments/profile_check.py)

## The question

Let $P$ have one row per time and one column per distance band. Divide each row of counts by its own total. Suppose $r$ fixed profiles can explain the sequence. There should be a corrected table $Q=WH$ where each row of $W$ contains $r$ nonnegative fractions summing to one, and each of the $r$ rows of $H$ is a distribution over the bands. Both arrays are unknown. We allow entirely different weights every time.

A correction has radius $e$ when each row can be changed by moving at most fraction $e$ between bins. For row $t$ this means

$$
 \mathrm{TV}(P_t,Q_t)=\tfrac12\sum_j |P_{tj}-Q_{tj}|\le e .
$$

All rows are compared as probability vectors. These amounts are fractions of sample mass. The optimization is continuous even for a table made from integer reports. Moving 1% in each row is distinct from pooling a 1% allowance and spending it on a few times.

The connection to nonnegative rank is classical. See [Carlini and Rapallo](https://arxiv.org/abs/0911.0412) on mixtures of probability matrices and [perturbations and nonnegative rank](https://arxiv.org/abs/1010.3566). Closure produces directly checkable lower and upper certificates for these particular measurements. No claim of mathematical priority is required.

## An obstruction valid for any number of bands

With $k$ bands and at most $k-1$ profiles, the rank of $Q$ is below $k$. Choose a nonzero vector $v$ with $Qv=0$. It cannot be constant because each row sums to one. Rescale it to have maximum minus minimum equal to one. Then $|P_t v|\le e$ since a unit of moved mass changes the score by at most one.

For each pair of columns $i,j$ find **signed** coefficients $a_t$ on the measured rows satisfying

$$
 \sum_t a_t P_t=e_i-e_j .
$$

Here $e_i$ is the unit vector for column $i$. These coefficients are algebraic checks and may be negative. Physical mixture weights must remain nonnegative. For the unknown pair at the extremes of $v$, taking the dot product gives

$$
 1=|v_i-v_j|=\left|\sum_t a_t P_t v\right|
 \le e\sum_t |a_t|.
$$

We do not know which pair is extreme. The smallest $1/\sum |a_t|$ over all pairs therefore gives a valid lower bound. Every required equality can be checked using integer and fraction arithmetic. No numerical rank tolerance enters this argument.

### Obtaining the certificates

The [solver](../src/closure/profile_count.py) minimizes the sum of absolute coefficients separately for each pair using positive and negative copies of the measured rows as columns of a linear program. A nonsingular set of measured rows is an initial basis. Select column signs to make the initial coefficients nonnegative. Each pivot uses exact ratios and breaks ties by variable index. At termination a score vector $u$ obeys $|P_tu|\le1$ everywhere and $u_i-u_j=\sum |a_t|$. This proves optimality of the signed representation. If the measured rank is already low, this argument supplies no positive obstruction.

For the limiting pair, normalize $u$ to unit span. When possible transfer the signed amount $P_t v$ between the two extreme bands to force $Q_t v=0$. Check nonnegativity first. A matrix of low ordinary rank might still require more nonnegative components. Search the intersection of the probability simplex with this hyperplane for templates enclosing every corrected row. A floating-point calculation may suggest a candidate. Only exact nonnegative weights and exact reconstructed fractions certify the fit.

All 18 cases in the [study](mixtures.md) include explicit upper models matching the obstruction. To verify an upper model, multiply every row of weights by the same listed profiles and compute its total variation distance to the measured row. In a new dataset the search may fail to find an upper model. A lower bound remains valid alone, and a failed search gives no further exclusion.

## Three bands also allow uncertain classification

For three bands the variation distance between two unit-sum rows equals their largest absolute coordinate difference. If some mass is unclassified, each known share is a lower bound. Its upper bound includes the entire unclassified amount. Intersect these coordinate intervals with the unit-sum plane. To allow a correction $e$, expand each interval by $e$ and clip to [0,1]. This describes exactly the possible corrected rows.

To see sufficiency, a proposed corrected row must be within $e$ of each interval. Intersect the original intervals with $e$-neighborhoods of the proposed coordinates. Their lower limits sum to at most one. If two of them use original lower limits, this follows from the tight upper limit on the third coordinate. If one uses an original lower limit, the two remaining coordinates can absorb up to $2e$. The other cases follow from feasibility or unit sum. The symmetric argument gives upper limits summing to at least one. A choice of coordinates summing to one exists. The implementation tightens redundant interval limits before using them.

A mixture of two profiles traces a segment in the probability triangle. Conversely a line crossing every allowed polygon gives a fitting pair at its two intersections with the boundary of the triangle. Any intermediate point on the segment is a nonnegative mixture. Tangency and identical profiles are allowed.

Normalize a line's score weights to $1,u,0$ in some order, with $0\le u\le1$. Reversing them by subtraction from one leaves the same lines. Three choices for the middle coordinate cover every orientation. In each sector the minimum score of a row occurs at the lowest allowed first coordinate and the highest allowed last coordinate. Reverse those choices for the maximum. Each extremum varies linearly with $u$.

A line exists exactly when the highest lower limit is no larger than the lowest upper limit for some $u$. [The implementation](../src/closure/mixture.py) follows both piecewise linear bounds. At zero allowance half the smallest positive separation is a lower bound on the common correction. If that value is feasible it is exact. Otherwise bisection brackets the threshold with an explicit fit at the upper endpoint. This includes saturation at zero and one.

For whole-row loss, a fixed $u$ turns each polygon into a closed score interval. A line through the largest number of polygons corresponds to a point contained in the most intervals. The ordering that matters can change when a lower limit meets an upper limit. Enumerate those crossings and the two orientation endpoints. Closed endpoints must count. The [second implementation](../experiments/profile_check.py) instead uses the fact that all measured three-band shares clear 2%. At that allowance each projection expands symmetrically. A narrowest covering strip for any fixed subset occurs at an orientation boundary or when two projections tie. It checks the maximum population of a strip of width 4% over all such slopes.

## Planning a single count

Assume the total for a new interval is known. Choose one coordinate and an interval of possible integer replies. A new probability box bounds that coordinate by those fractions. The remaining two are free to share the remainder. Test if a common line can hit the earlier polygons and that box after the allowed corrections.

Within each orientation sector, all possible **real-valued** replies form a closed interval or the empty set. Include an unconstrained new count and any already known count. Each row now requires $L_t(u) \\le c \\le U_t(u)$ with affine endpoints. The allowed line parameters $(u,c)$ form a compact convex polygon, possibly a point or segment. For a fixed allowed line the uncorrected and corrected new rows satisfy linear constraints. Their possible replies form a nonempty closed interval. The joint feasible set is compact. A gap in all replies would split the polygon into two disjoint nonempty compact sets, those admitting replies below and above that gap. This contradicts connectedness.

Test prefixes of the integer range by allowing every real-valued count from zero through a candidate integer. Bisection finds the smallest integer at least as large as the real lower endpoint. Recheck that integer alone in case the interval contains no integers. Search suffixes symmetrically for the upper endpoint. The search needs only logarithmically many decisions per sector even when every reply would require its own fitted profiles. Combine all three sectors, keeping any gaps between integer ranges.

The [planner](../src/closure/mix_design.py) merges adjacent feasible intervals and counts excluded integers. It chooses the band excluding the most replies, retaining ties. This is a falsifiability criterion. It is not an expected information gain under an assumed prior. Unknown counts are freely divisible in the hidden allocations.

An independent check for the January examples enumerates the breakpoints of the admissible line segment in each orientation sector. For any one orientation, the feasible levels form an interval. Across the feasible values of $u$, these sections vary continuously and the strip intersected with the probability triangle is nonempty and convex at each $u$. Their union is connected. Each band therefore projects to an interval. Along any simplex edge a moving endpoint is a ratio of affine functions of $u$ between breakpoints, so its extrema occur at the ends or at vertices. Expanding by the tolerance, taking integer ceilings and floors and joining the three sectors reproduces the planner's replies.

## How to test the interpretation

A station or club can repeat the [count test](mixtures.md#try-the-measurement) with public aggregates or local records it is authorized to analyze. Keep raw callsigns and fine locations local. Name a campaign lead and data custodian. Decide in advance which observations can be shared and how long to retain them. Use synchronized UTC, fixed range edges and fixed eligibility rules. Record outages independently. Do not tune the split after examining the held time. The project used software-assisted design and review of public archives. A domain specialist should check the measurement assumptions before attributing a cause.

| Candidate explanation | What to record | What would challenge it |
|---|---|---|
| Only the mix of services changed | Separate counts by provider with the same band boundaries and times | The three-profile bound exceeds a predeclared allowance or a within-service distribution changes beyond its own error model |
| Active station geography changed | Keep a predeclared panel of recurring transmitter–receiver pairs and their observation opportunities, including missing reports | The pattern persists on the fixed panel after accounting for known availability |
| Receiver timing or gain changed | Compare logged clock references, injected calibration and parallel decoders of the same input | The effect remains under measured clock and gain errors on independent hardware |
| A change in the ionosphere contributed | Measure range and Doppler on fixed links and obtain a separately timed ionosonde or GNSS transect | A propagation model predicts the wrong time, direction or spatial order on the new measurements |

A shared time trend is a serious competitor. Match local time and day of week, include quiet dates, preserve failed forecasts, and separate simultaneous comparisons from future predictions. If the alternative measurements are also missing, report that the mechanism remains unresolved. The field predictions above are tests to run. They do not establish a causal effect.
