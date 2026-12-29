# Two transmitter identifications that could rule out a traveling pulse

Eight paths in the 28 October 2021 archive had their largest supported positive peak in the same minute, **15:27 UTC**. Two paths were tuned to Canada's CHU. On each of the other six, the 10 MHz signal could include both WWV in Colorado and WWVH in Hawaii. Suppose one transmitter dominates each recorded feature. That leaves 64 possible ways to label the six paths.

**Only 16 of those 64 assignments admit a single circular front under the model below.** They are exactly the assignments with **WWV at node 29 and WWVH at node 34**. This is a conditional statement about timing geometry. It does not identify either transmitter. The same data admit a common response time, and allowing more uncertainty in propagation makes all 64 assignments possible.

This analysis was developed **after** inspecting [register 010](flash.md). The predeclared combined radio and satellite criterion failed. The Doppler flash was already reported by [Collins et al.](https://essd.copernicus.org/articles/15/1403/2023/essd-15-1403-2023.html). The contribution here is the constraint on alternative interpretations, the two-observation test and the explicit calculations for others to challenge.

[Test a wave on the map](https://nazeeh111.github.io/Closure/pulse.html#wave) · [Minute data](../evidence/flash-measurements.csv) · [All numerical examples](../evidence/circles.json) · [Independent checks](../evidence/circle-check.json) · [Input](../examples/rings.json)

## The question, stated precisely

Can a single expanding circle moving across a sphere give all eight paths the same reported peak time within 60 seconds each? Assume the following.

- The sphere has radius 6,371.0088 km. Its wave has any source location, any launch time and a constant ground speed up to 1,000 m/s. Arrival follows the shortest great-circle distance from the source to the sampled point. There are no subsequent laps.
- The feature is the same on every link. There is one effective sampling point on the shorter transmitter–receiver arc, independently movable from **40% to 60%** of that path. We also check a 10 km allowance for displacement of any such point. These are test assumptions, with no independent measurement of height, mode or location.
- The relevant times are all labelled 15:27:30, the centres of the same one-minute bin. The 60 s tolerance must cover binning, clock error, filtering, propagation response and association error together. The records do not establish that this allowance is physically sufficient.
- Each 10 MHz feature comes from exactly one of [WWV](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv) and [WWVH](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwvh). The two CHU paths have the same assigned transmitter. This test cannot distinguish a mixture, another co-channel source, multipath, off-path scatter or a different response at each frequency.

We used all eight strong peaks in the [81-minute window](../experiments/FLASH.md), including development nodes 4, 7 and 8. The other five are nodes 14, 29, 34, 35 and 36. This selection is informative in itself. Node 9 had no strong peak. Node 15 fell one minute short of the coverage rule. Requiring all radios to be equally informative would change the experiment.

## A field decision

| Observation on the same feature | Consequence for this wave model |
|---|---|
| Node 34 identifies WWV | Excluded for either identity at 29 |
| Node 29 identifies WWVH | Excluded for either identity at 34 |
| Node 29 identifies WWV and 34 identifies WWVH | A fit exists for every assignment on the remaining four 10 MHz paths |
| Both carriers or neither can be isolated | The binary model is inadequate or the observation is inconclusive |

**Record both sites simultaneously.** Analyze either 29 or 34 first. If the first identification leaves a fit possible, check the other site on the same feature. Observations on different events cannot answer this question. No single identification always decides the question. The other four identities can change the fitted geometry but cannot change the verdict under these assumptions. With equal identification costs and equal weight on assignments, the optimal rule needs at most two identifications and averages 1.5. These weights describe a planning exercise. The 16 surviving assignments do not imply a 25% probability of a wave. The [planner](../src/closure/ring_plan.py) first finds the smallest feasible worst-case number of questions, then minimizes the sum of the depths over all assignments within that single budget.

**The 2021 frequency and level files cannot supply the identifications.** For a repetition save calibrated, wide enough, complex samples of the sidebands as well as the narrow carrier. [NIST describes](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv/wwv-and-wwvh-digital-time-code) different 1,000 and 1,200 Hz second markers, regular omissions and distinct minute signals. A marker gives evidence for reception of a transmitter. Establishing that the same transmitter produced a particular Doppler feature also requires resolving the associated component through the fade. Keep a mixed or uncertain assignment when that cannot be done. Do not infer an identity from one missing tick or from a metadata label.

## How late could the wave have started?

**Before 14:49:12 UTC**, even in the surviving cases with the 40–60% path allowance. A wave launched at the 15:26 watch would arrive too late. This bound uses just two paths once the transmitter rule has been established. It does not estimate an actual launch time.

The midpoints from WWV to node 29 and from CHU to node 35 are 5,393.991 km apart. Shifting each point by a tenth of its path length and another 10 km can reduce that separation by at most 677.445 km. By the triangle inequality, at least one point is then at least 2,358.273 km from **any** source. At 1 km/s even the latest permitted arrival at 15:28:30 requires a start more than 2,358 seconds earlier. A slower front must start still earlier. An independent observation constraining launch time could therefore settle this question without identifying more transmitters.

## A result that depends on path knowledge

The table gives the smallest worst discrepancy from simultaneity over the **entire sphere**, using grid centres and no additional displacement. One kilometre of radial error corresponds to one second at the fastest allowed speed.

| Allowed part of each path | Assign all six to WWV | Assignments that fit at 60 s |
|---|---:|---:|
| Exactly halfway | 114.970–114.988 s | 0 of 64 |
| 40–60% | 73.362–73.383 s | 16 of 64 |
| 37–63% | 60.304–60.324 s | 16 of 64 |
| 36.9–63.1% | 59.868–59.886 s | 32 of 64 |
| 25–75% | 6.112–6.132 s | 64 of 64 |

For all-WWV, compatibility begins between a half-span of 13.0% and 13.1% of path length. **That narrow mathematical transition is not a measurement of reflection location.** It illustrates how a choice of prior limits can flip an inference. The wider path range used in the original register admits every transmitter assignment here.

Two CHU paths change the constraints substantially. With WWV labels and exact midpoints, the six 10 MHz paths alone admit a front within 51 s. Including both CHU paths raises the minimum above 114 s. At 40–60%, removing node 4, 29, 34 or 35 individually brings the discrepancy below 60 s. This is a sensitivity calculation on the measured peak times, not evidence that either station made an error.

## Why the result concerns four paths

Let $E$ be the minimum, over all source poles and all permitted sampling points, of the maximum radial discrepancy from one common circle. Adding paths cannot decrease $E$. Enlarging an allowed segment cannot increase it.

1. **Rule out a family with just four links.** Take nodes 4 and 35 on CHU, and the candidate labels at 29 and 34. At half-span 10%, three of those four possible label pairs give $E>70$ km on those paths alone. No choice at another receiver can rescue them. At half-span 13% the same three still need more than 60 km. With exact midpoints all four pairs require more than 70 km.
2. **Exhibit one solution for an entire family.** Assign 29 to WWV and 34 to WWVH. Now require a fit simultaneously for both possible transmitter arcs at each of nodes 7, 8, 14 and 36. These twelve constraints are stronger than the eight in any one of the sixteen assignments. The [explicit example](../evidence/circles.json) fits within 44.769 km at half-span 10%, and 59.135 km at half-span 8%. Dropping unneeded constraints leaves a solution. Four additional twelve-path examples cover the 25–75% case.
3. **Allow displacement.** If the admissible point set on each path is within 10 km of the nominal set in both directions, any pole-to-point distance can change by at most 10 km. The three excluded families still require more than 60 km. The exhibited fit still needs less than 55 km. This guarantee applies to the 40–60% example, not the narrow transition in the table.

The first two steps show that the same identity rule holds for **every symmetric half-span from 8% through 13%** at the nominal locations. At 13.1%, the two cases with WWVH at 29 are still excluded by the four paths. With WWV at 29 and WWV at 34 a twelve-path example now fits within 59.886 km. Those sixteen assignments join the previous sixteen. This count is for the nominal locations.

The displacement check requires proximity in both directions. Removing half of the allowed path or adding distant returns is not such a perturbation.

## The spherical calculation

Fix a source pole $p$. A path segment is connected, so its possible distances from $p$ form an interval $[a_i(p),b_i(p)]$. A circle with radius $r$ can reach the segment within error $e$ precisely when $a_i-e\le r\le b_i+e$. Intersecting those intervals gives the best error at that pole,

$$
E(p)=\frac12\max\left(0,\max_i a_i(p)-\min_i b_i(p)\right).
$$

The midpoint of those two extremes is an admissible best radius. A common launch time absorbs the radius divided by the speed. Because the observed times coincide, the fastest speed minimizes the required time allowance. Unequal observations cannot in general be reduced to this formula.

For a segment, write the unit point as $m\cos u+d\sin u$, where $m$ is the great-circle midpoint and $d$ is the unit tangent toward the receiver. The pole dot product is a sinusoid. Evaluate at both ends and at any stationary point in the interval. Convert to distance with the inverse cosine. This searches all points on each retained segment.

For the outer search, distance to any fixed point is 1-Lipschitz in pole displacement. That means moving the pole by a kilometre changes the distance by at most a kilometre. Minima and maxima preserve this bound, so $E(p)$ is also 1-Lipschitz. Antipodes give the same error, since every distance is replaced by the half-circumference minus that distance. Four octants cover the northern hemisphere. Divide each unresolved triangle into four. At a triangle centre with value $E_c$ and covering radius $r_c$, the whole triangle has error at least $E_c-r_c$. The centre is the normalized sum of corners. Every triangle point is a normalized positive combination of the corners, so the most distant corner bounds the cover radius.

[The solver](../src/closure/rings.py) also uses a tighter bound on the two active arcs. For fixed unit points $x,y$, let $u,v$ be their orthogonal projections onto the tangent plane at a trial pole. The gradient of the distance difference has norm bounded by

$$
\left\|\frac{u}{\|u\|}-\frac{v}{\|v\|}\right\|
\le \frac{\|x-y\|}{\sqrt{\|u\|\|v\|}} .
$$

Squaring the left gives the squared projected chord minus the squared difference in projected lengths, divided by their product. Projection cannot increase the chord. The solver bounds the chord above using the two midpoint distances and arc extents. It bounds each projected length below using the sine of the smallest possible angle to either pole in the cell. When that bound vanishes, use the ordinary Lipschitz constant. An active pair at the centre need not remain active elsewhere. Its interval gap is still a lower bound for the full maximum everywhere in the cell.

The numerical implementation uses double precision, a 0.001 km guard and an explicit example at the upper bound. It aborts if the subdivision budget is exhausted. The reported brackets are numerical, without formal directed-rounding certification.

## Reproduce or challenge it

```sh
closure rings examples/rings.json --out my-identifications.json
python -m experiments.circles
python -m experiments.ring_check
```

The first command solves all 64 transmitter assignments, shows the decision tree and saves a model example for each. The other commands recheck the archived analyses. They need no external observations beyond the published minute table and scores. The [independent calculation](../experiments/ring_check.py) covers the sphere with latitude–longitude rectangles, checks endpoint derivatives, uses only the ordinary distance bound, reconstructs 112 examples and verifies all 64 decisions. [Check results](../evidence/circle-check.json).

Try changing `half_span` to 0.25 or 0, or `position_km` to 30. The solver can return **unresolved** if the location allowance or numerical bracket straddles the threshold. In that case the identification tree can distinguish numerical categories but cannot guarantee a physical verdict. The separate [plane-front planner](pulse-design.md) ranks receiver locations for a common transmitter. It answers a different question.
