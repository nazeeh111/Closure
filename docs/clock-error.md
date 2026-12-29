# Could clock calibration change the winner?

Suppose two groups predict the arrival time of a disturbance. The receiving station has an imperfect clock. Its offset is uncertain, it can drift across the session, and several recordings are missing. A fair comparison must use one possible clock and the **same** true arrival at each trial for both predictions.

[Try the calculation](https://nazeeh111.github.io/Closure/compare.html#eclipse) · [Use your own data](compare.md) · [Python solver](../src/closure/affine_error.py) · [Browser solver](../src/closure/compareview/engine.js)

## Define the error we can actually bound

Write $a_i,b_i$ for the two predictions, both in the same physical unit. Let $y_i$ be the observed value and $r_i$ the unknown true value. Positive advantage means that the first model has smaller mean absolute error. With $n$ paired forecasts, the advantage on the full schedule is

$$
G=\frac1n\sum_i g_i(r_i),\qquad g_i(r)=|r-b_i|-|r-a_i|.
$$

Exclude rows with no prediction from either required method and report their count. A paired forecast with a missing outcome stays in the sum. The model assumes that each missing outcome has a meaningful, freely varying value. When physical loss of the signal makes the target undefined, the result is a counterfactual sensitivity calculation.

The individual errors can be unbounded while their difference stays bounded. By the triangle inequality,

$$
-|a_i-b_i|\le g_i(r)\le |a_i-b_i|.
$$

Both endpoints are attainable. Assign the missing value $b_i$ to minimize the advantage or $a_i$ to maximize it. An independent, exact recovery shrinks the possible range by $2|a_i-b_i|/n$, whatever the answer. The change in the measured-only mean need not have this sign or size.

## A single calibration per group

Within one group, let $t_i$ be the elapsed fraction between the earliest and latest paired forecast epochs, including gaps. When the epochs are identical, take $t_i=0$. For every measured row allow

$$
r_i=y_i+u+t_i v+e_i,\qquad |u|\le B,\quad |v|\le R,\quad |e_i|\le E.
$$

$B$ bounds the starting offset, $R$ bounds the net change in the offset across the group and $E$ bounds additional independent error on each measurement. All three are in the units of the reading. For an arrival clock, $v$ is the number of seconds gained or lost **over the whole interval**. A drift bound requires explicit numeric or ISO times. A bound of zero fixes that component. Predictions are held fixed. This models errors in the reference. It cannot move a raw time window, repair a bad pairing, or propagate a clock change through a predictor that used the same clock.

Each group has its own calibration. Use one group when multiple instruments share one reference error. Pool by counting each paired forecast once. No distribution for the errors is required. These are attainable bounds conditional on specified limits, without statistical coverage claims.

## Exact extrema

For $a_i>b_i$ the function $g_i(r)$ is nondecreasing. For $a_i<b_i$ it is nonincreasing. For a maximum set $e_i=E\,\mathrm{sgn}(a_i-b_i)$ and use the opposite sign for the minimum. Once these signs are fixed, the sum is continuous and affine on each polygon obtained by cutting the calibration box along

$$
u+t_i v=a_i-y_i-e_i,\qquad u+t_i v=b_i-y_i-e_i .
$$

An affine function on a compact polygon takes both extrema at vertices. Line segments and points are covered by the same argument. For a single common offset only its endpoints and residual breakpoints need testing. Sum the extrema independently across groups. Each extreme is accompanied by actual calibration settings and an assigned value for every paired row. The Python code scores those assignments again.

The Python implementation sweeps the crossings on each line. In a line parameter $x$, an absolute residual is $|c+dx|$. Crossing its zero changes the slope by $2|d|$ before the sign of the term is applied. Sorting and accumulating these changes evaluates the entire line. The browser independently enumerates line intersections and scores the vertices. Both use integer and rational arithmetic for the decision.

**One wrong measurement.** Allow one additional measured value to be arbitrary, on top of the missing outcomes and calibration uncertainty. Delete its contribution at each vertex and add its best or worst possible value. This introduces no new lines. Keep every original breakpoint, including equal terms of opposite sign that cancel. Removing just one of the terms can expose its breakpoint again. Compute all candidate rows and select the worst one across the entire schedule. This challenge keeps the measured epoch and both predictions fixed.

## How accurate must the calibration be?

Scale the two shared limits together to $\lambda B$ and $\lambda R$, holding the individual errors and missing outcomes fixed. Within the specified box, find the smallest multiplier that permits a tie or a reversal of the guaranteed winner at zero calibration error.

For nonzero limits the multiplier required by a point is $\max(|u|/B,|v|/R)$. The two diagonals $Ru=\pm Bv$ split the box into cones where this cost is linear. Further split each by the residual lines. Within a resulting cell the condition of reaching or crossing zero advantage is one linear inequality. The minimum is at a cell vertex or a crossing of zero advantage along an edge. Test both. With one limit zero, use the corresponding one-dimensional calculation.

The result is 0 if no winner is guaranteed even at the origin. A missing threshold means a single strict winner throughout the tested box. The value applies **separately to each group**. In an [Austin sensitivity exercise](../examples/compare/eclipse.csv), treat the starting height error and total change as bounded by 2 km each and set individual error to zero. The fixed prediction starts ahead. The exact threshold is **10,950,737 / 11,562,500** of those limits, about 94.71%. These are illustrative errors on a height comparison, not measured receiver clock errors.

## When would one calibration help?

Suppose an independent calibration gives the exact correction $u+fv$ at a chosen fraction $f$ of the observation span. The answer restricts the box to a line. Over that line compute the largest possible advantage using the upper surface and the smallest using the lower surface. Their difference is the remaining width. The **largest** such width over all answers determines the guaranteed improvement.

A finite calculation suffices. Project every vertex of both surfaces onto the calibration reading $u+fv$. Between adjacent projected values, the slice crosses the same polygon edges. The value on each crossing is affine in the reading. The upper envelope is a maximum of affine functions and the lower envelope a minimum, so the width is convex on that interval. Its maximum occurs at an endpoint. Vertices and edges parallel to the slice are included in the endpoint calculation. A point or line calibration domain reduces to the same direct calculation.

The Python solver checks projected answers by slicing both surfaces again. The browser evaluates both envelopes by projecting the edges directly. The tool compares **start, midpoint and end** against recovery of each missing reading, assuming equal cost. It does not optimize over every real time, account for measurement failure or assign probabilities to outcomes. A remaining interval can still straddle zero.

## Checking the result

The [independent tests](../tests/test_affine_error.py) enumerate rational intersections, independent error endpoints and calibration answers. [Additional tests](../tests/test_compare.py) remove each reading and solve again. [The two implementations](../tests/compare-numerics.mjs) must agree on saved settings, scores, attainable completions and next actions for the same inputs. Use [order agreement](joint-ranks.md) if the two predictors have different physical units.
