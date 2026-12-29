# When a traveling front looks simultaneous

Seven paths can report the same time and still admit a traveling disturbance. In the 28 October WWV geometry, there is a stronger result. **Every set of seven times spanning eleven minutes or less fits a single moving front exactly** if the location sampled on each path can vary independently from one-quarter to three-quarters of its length. A station on the opposite side of the transmitter can change this.

[Run the design](../examples/pulse.json) · [Timing model](../src/closure/timing_bounds.py) · [Grid calculation](../src/closure/pulse_plan.py) · [Before target download](https://github.com/nazeeh111/Closure/tree/predictions-010)

This question concerns one identifiable feature. For whole cycles of a repeating signal use the separate [phase ambiguity calculation](theory.md).

## A counterexample that can be checked by hand

Use WWV as the origin of an azimuthal equidistant map. Write a station's east and north coordinates in km as $x_i$. A path point at fraction $h_i$ has coordinates $h_i x_i$ on this map. In a planar model, predicted time is

$$
t_i = c + h_i x_i\cdot s.
$$

The unknown $c$ is a common origin time. The two components of $s$ give delay in seconds per km east and north. A wave traveling at speed $v$ m/s and bearing $\theta$ clockwise from north gives $s=(1000/v)(\sin\theta,\cos\theta)$. The fraction represents where the received signal samples the disturbance, not a measured reflection height.

Set the speed to 100 m/s and the bearing to 156.4884°. The full-path projections below are rounded for display. The [test](../tests/test_flashes.py) uses unrounded values.

| Node | Grid | Full-path delay, s | First quarter, s | Third quarter, s |
|---|---|---:|---:|---:|
| 7 | EN91fh | 4,668.016 | 1,167.00 | 3,501.01 |
| 9 | FN20ge | 6,457.995 | 1,614.50 | 4,843.50 |
| 14 | FN21ei | 5,122.825 | 1,280.71 | 3,842.12 |
| 15 | FN20mp | 5,963.277 | 1,490.82 | 4,472.46 |
| 29 | DM45dc | 3,059.997 | 765.00 | 2,295.00 |
| 34 | FN13wd | 3,059.934 | 764.98 | 2,294.95 |
| 36 | FN42hp | 3,780.198 | 945.05 | 2,835.15 |

Every interval contains **1,614.5 to 2,294.5 seconds**. Take the earliest observed time and subtract 1,614.5 s for the origin. For each station divide the time elapsed since that origin by its full-path delay. Every resulting fraction lies between 0.25 and 0.75 whenever the observations span at most 680 s. This constructs an exact fit even after dropping any stations. The effect does not require clock drift or random noise.

A zero residual here cannot establish travel. The model gives itself one adjustable sampling position per path. Independent height, direction, ionosonde or polarization information might restrict these positions. Several different reflections could also make the single-feature model inapplicable.

## How the instrument searches all directions

Let $a$ and $b$ bound the fraction. At a chosen slowness, the allowed delay on path $i$ is the interval $[L_i,U_i]$ with endpoints $a x_i\cdot s$ and $b x_i\cdot s$, ordered from smaller to larger. For an observed time $y_i$ and tolerated error $e$, the origin must lie in

$$
[y_i-e-U_i,\ y_i+e-L_i].
$$

All these intervals intersect precisely when every lower endpoint is at most every upper endpoint. Each ray changes the sign of its projection on a line through the origin. Between these lines the endpoint formulas are linear. For a fixed $e$ that makes the conditions half-planes in slowness. Closure intersects them in each sector. A speed range becomes a ring of allowed distances from zero. A nonempty convex polygon meets this ring if its nearest and farthest distances straddle an allowed distance. A segment from the nearest point to a farthest vertex provides an explicit feasible point.

Bisection in $e$ gives the smallest worst timing residual and a concrete example of the speed, origin and fractions. The common-time model needs half the observed time span. The calculations use floating-point arithmetic. They are conditional geometric checks, with no statistical significance interpretation. Regression tests compare the search with an independent sweep at fixed speed and check each returned example.

## Which station would help most?

We compare the two families of possible **true** arrival vectors before an event. In one family all observations have a common time. In the other, all paths respond to a single traveling front. Their separation is the smallest possible largest absolute difference over all sites and all pairs of such vectors. Short times are hardest to distinguish, so the fastest permitted front determines the worst case.

For a unit direction $n$, project the allowed ray segments onto $n$. Let $\ell_i$ and $u_i$ be the lower and upper projected coordinates in km. The narrowest interval meeting every segment has width

$$
W(n)=\max\!\left(0, \max_i\ell_i-\min_j u_j\right).
$$

The smallest worst timing discrepancy is $500\min_n W(n)/v_{\max}$ seconds. The factor 500 converts km to metres and divides the full spread by two because the origin can be shifted. For grid centres, the identity of each extreme changes only when two projected endpoints coincide. Between changes a positive width is a concave sinusoid. It suffices to evaluate the normals to all endpoint differences. The [issue record](../evidence/flash-forecast.json) fixes the centre calculation and ten candidate grids.

### Allowing a station anywhere in its grid

This is an additional conservative design check. Enclose each projected grid in a disk of radius $r_i$ about its centre. If $d_i$ is a spherical angular distance bound for the grid and $\alpha_i$ is the transmitter-to-centre angle plus $d_i$, take

$$
r_i = R d_i\,\alpha_i / \sin\alpha_i.
$$

On a sphere of radius $R$, the map preserves radial length and stretches tangential lengths by $\alpha/\sin\alpha$. The grid bound follows from the latitudinal half-width and the longitudinal half-width multiplied by the largest cosine of latitude in that grid. The code converts angles to radians, follows the straight latitude-longitude segment and rejects grids approaching the opposite pole of the projection.

The lower projection of a path is now the lesser of $h(n\cdot x_i-r_i)$ for $h=a,b$. The upper takes the greater of $h(n\cdot x_i+r_i)$. The code enumerates the directions where any two lower endpoints coincide, including the two on one path. The opposite directions give crossings of upper endpoints and the same width. Between consecutive crossings, positive width is a sinusoid minus a nonnegative constant. On an arc of at most a quarter turn with positive endpoint widths, the sinusoid stays positive and is concave. Adding the coordinate axes ensures that maximum arc length. A zero at a boundary is already globally minimal. This gives the minimum for the disk relaxation and a lower bound for the actual cells. The speed and path assumptions are unchanged.

If every reported time can err by at most $e$ seconds **under each explanation**, separation greater than $2e$ rules out any possible overlap of their measurement boxes. A smaller conservative bound gives no such guarantee. It is possible for one particular observed vector to rule out a model even when the two families overlap elsewhere.

## Run the planner

Use current source in an installed environment. The input gives an example layout of published grid cells. It contains no fabricated arrival times.

```sh
closure pulse-plan examples/pulse.json --out single.json
closure pulse-plan examples/pulse.json --sites 2 --one-loss --out pair.json
```

| Addition | At grid centres | Lower bound across the cells |
|---|---:|---:|
| None | 0.00 s | 0.00 s |
| CN87 | 184.09 s | 173.81 s |
| DN13 | 126.18 s | 114.02 s |
| CM87 | 75.49 s | 64.35 s |
| EL09 | 54.92 s | 39.14 s |

For a 60 s allowance on each side, **CN87** clears the 120 s separation requirement. For two additions and any one failed receiver, including the existing sites, **CM87 and CN87** rank first out of 45 pairs. Their lower bound falls to **64.35 s** if CN87 fails. The design no longer guarantees separation at 60 s per side. This is a different problem from [choosing stations for a repeating wave](results.md#a-phase-fit-with-incompatible-explanations).

Edit the grid lists to represent consenting volunteers. Grid cells may not overlap. Supply a `peak_utc` list of whole-second UTC timestamps, in the same order as `grids`, to fit an observed feature. Use `--sites 0` for this fit alone. Its timing and origin are relative to the first observed timestamp. The actual fit uses grid centres. The forward design includes the disk check. The score assumes equal costs and a measurable feature on all functioning links. Daylight, signal availability, multipath, clocks, antenna coverage and the curvature error of a plane on this map need separate field checks.
