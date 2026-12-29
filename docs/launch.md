# How early must a wave have started?

Even the most favorable expanding wave needs **more than 50 minutes** to explain the 15:27 UTC radio peaks under the assumptions of the [circular-front study](rings.md). Widen the sampling region from the middle fifth to the middle half of each path and the limit is still **more than 38 minutes**. A disturbance launched at the 15:26 watch time in the Ohio replay cannot explain this timing by horizontal travel in this model.

There is a second, less intuitive result. **Even perfect arrival times could be consistent with travel.** A particular source pole and eight path segments can realize *any* pattern of times spanning 26 seconds at 1,000 m/s, or 130 seconds at 200 m/s. This construction requires a particular transmitter assignment and lets the paths sample different locations.

[Launch calculations](../evidence/launch.json) · [Second calculation](../evidence/launch-check.json) · [Input](../examples/rings.json) · [Original observations and misses](flash.md) · [Map](https://nazeeh111.github.io/Closure/pulse.html#wave)

Both results are exploratory. We selected the eight strong peaks after the [registered test](../experiments/FLASH.md). Four of six held regional paths supplied strong peaks, together with three development paths and a transatlantic comparison. The scientific issue is whether the timing *requires* travel or a common response. The data alone do neither. We have no measurement of which carrier dominated, no verified launch location and no second-level timing guarantee.

## A clock on the source

The observation is a common label of **15:27:30 UTC on 28 October 2021**, the centre of a one-minute bin. The basic case allows 60 seconds of error on either side. Each of the eight effective points may lie anywhere from 40% to 60% of its transmitter–receiver arc, with up to 10 km of additional displacement in any direction. The six 10 MHz paths may independently use WWV or WWVH. The Canadian CHU paths are fixed. A front travels along shortest great circles from one source at one constant positive ground speed no higher than the stated limit. The source time is free.

| Path range | Timing | Displacement | Speed limit | Latest possible launch, UTC |
|---|---:|---:|---:|---|
| Midpoint | ±60 s | 10 km | 1,000 m/s | No solution |
| 40–60% | ±60 s | 10 km | 1,000 m/s | 14:37:08 to 14:37:09 |
| 25–75% | ±60 s | 10 km | 1,000 m/s | 14:48:31 to 14:48:32 |
| 40–60% | ±60 s | 0 km | 1,000 m/s | 14:36:24 to 14:36:25 |
| 40–60% | ±8 s | 10 km | 1,000 m/s | 14:33:05 to 14:33:07 |
| 40–60% | Exact | 0 km | 1,000 m/s | 14:31:31 to 14:31:32 |
| 40–60% | ±60 s | 10 km | 200 m/s | 10:57:10 to 10:57:12 |

These are **numerical brackets on the latest start**. Earlier starts can also work. The table does not date an observed source. Its precision is the resolution of a mathematical search, independent of whether the physical assumptions hold. The intervals round out to whole seconds. The solver uses a 0.25 km search tolerance and a separate 0.001 km numerical guard in double precision. The [two-path lower bound](rings.md#how-late-could-the-wave-have-started) can be checked by hand and is weaker.

All eight observations must fit simultaneously. Here a possible fit may use favorable displacements. By contrast, the original [identity test](rings.md) protects a positive fit under all small changes of the allowed sets in both directions. A shape that works with the most generous allowable shifts can fail for an individual realization.

## Why the fastest allowed speed is enough

Let $D$ be the largest source-to-point distance for a chosen set of points and $d$ the smallest. Let $v$ be speed in km/s and $T$ the time allowance on either side. The observations can share a time label if and only if $(D-d)/v \le 2T$. The youngest possible wave at that label then has age $D/v-T$. Its farthest arrival uses the last allowed time. Increasing speed reduces both the span and this age. No slower wave can improve the bound. In a sufficiently small array the age at the label could be negative, since the latest permitted arrival can be later than the label.

At a candidate pole let $[a,b]$ be the distance interval covered by a continuous path segment. With displacement up to $u$ km, the nearest distance can decrease by $u$, and the farthest increase by $u$, truncated at zero and the antipode. Write $x=v(\text{age}+T)$. For the selected transmitter to supply a possible arrival we need

$$
a-u \le x \le b+u+2vT .
$$

We minimize $x$ over nonnegative values. The smallest feasible value never exceeds half the circumference because every lower endpoint is at most that large. Physical truncation therefore does not change the minimum.

**Take a union over transmitters at one receiver and an intersection across receivers.** Replacing a union by its convex hull can fill a gap where neither transmitter can work. Start at zero. At each receiver discard intervals ending before the current value. Move to the largest of the receivers' earliest remaining starts, or stop if a receiver has no intervals left. Each increase passes at least one interval endpoint. A fixed point is the first common value. This computes the exact answer at one pole in real arithmetic.

The [search](../src/closure/launch.py) covers the whole sphere with eight spherical triangles and recursively subdivides. Moving the pole by $r$ km changes either endpoint by at most $r$ km. Widening every interval by the covering radius and a numerical guard therefore gives a lower bound for the cell. A slightly narrowed set of intervals at the centre supplies an upper bound if it has a common point. A separate reconstruction finds the fractions, radial adjustments and time offsets in that example. Opposite poles have the same distance spread, but different ages. Neither hemisphere can be discarded. The search reports **unresolved** if the budget is exhausted, including when it cannot find a feasible point on a boundary.

The [check](../experiments/launch_check.py) uses latitude–longitude rectangles and evaluates all 64 assignments separately. It rechecks the measured peak selection and each example. In each cell it rules out ages at or below the whole-second lower bound using both the minimum required distance span and the farthest required arrival. These are two numerical implementations on the same data, without formal directed rounding.

## A counterexample at perfect timing

Take a pole at **71.86° N, 117.41° W**. The table gives distances to the endpoints of each permitted segment, rounded to the nearest tenth of a kilometre. The pole was chosen by search. You can verify the example using only endpoint distances from the [grids](../examples/rings.json) and the transmitter positions.

| Node | Assumed transmitter | Distance at 40%, km | Distance at 60%, km |
|---:|---|---:|---:|
| 7 | WWVH | 4,104.0 | 3,510.9 |
| 8 | WWVH | 4,097.1 | 3,498.9 |
| 14 | WWVH | 3,958.6 | 3,377.7 |
| 29 | WWV | 3,749.2 | 3,862.9 |
| 34 | WWVH | 3,898.4 | 3,258.4 |
| 36 | WWVH | 3,796.2 | 3,184.2 |
| 4 | CHU | 3,749.2 | 3,796.2 |
| 35 | CHU | 3,587.3 | 4,015.0 |

Every row straddles **3,750 to 3,796 km**. Distance varies continuously along each arc, so every path can supply every radius in that interval. Suppose the true sampling region on each path is connected and contains a point within 10 km of each nominal endpoint. Every row must still span at least **3,760 to 3,786 km**. Connectedness matters. Two separate echoes on opposite sides of that range need never sample the middle.

Let the earliest desired arrival be $t_0$. Launch at $t_0-3760/v$. On path $i$ choose a point at distance $3760+v(t_i-t_0)$ km. This fits **any** times with span at most $26/v$ seconds. For example, all eight peaks could be exactly simultaneous, or the last could arrive 130 seconds after the first at 200 m/s. If there is no lower speed limit and no limit on how long ago the front could start, one can accommodate any finite span by decreasing the speed. This is why physical speed and source-time information matter.

## A prediction for a repeat

With a 60 s allowance and 10 km of displacement, exactly **16** of the 64 assignments fit. With an 8 s allowance, the independent sphere cover excludes the **other 63** assignments, leaving just the table above. Thus a repeat on this geometry with all eight associated arrivals confined to a common ±8 s window, *including all errors*, would put a specific condition on the traveling-wave explanation. It would require WWV at 29 and WWVH at **every other 10 MHz site**. Finding a different dominant transmitter on even one of those paths would exclude this model. Finding the predicted identities would leave a simultaneous response possible.

**An extra second changes the result.** At ±9 s with 10 km of favorable displacement, node 14 can instead use Colorado. The same alternative works at ±8 s if the displacement grows to 11 km. The [second example](../evidence/launch-sensitivity.json) gives a pole, a fraction, a shift and an arrival for every path. Its largest timing discrepancies are 8.981 and 7.981 s or less. These are possible shifts. They are not known corrections to the receivers.

The 8 s case is a design target, far tighter than these 2021 minute products justify. A repeat would need synchronized raw recordings, resolved and associated components, and independent bounds on the sampled regions. Multiple rays, a broad forcing region, anisotropic speeds or peaks from different processes can invalidate the model. The prediction concerns the geometrical explanation, not the next solar flare.

## Reproduce it

```sh
closure launch examples/rings.json --out my-launch.json
python -m experiments.reproduce --offline --part circles
```

The first command reports a time bracket and saves a feasible example if it finds one. The second also tests the counterexample, the input assumptions, all assignment exclusions and the original [coincident-peak calculation](rings.md). Numerical values in the example file retain full floating-point precision so the distances and times can be checked independently.
