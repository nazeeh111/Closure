# Measuring inconsistency without picking a reference radio

[Experiment](transfer.md) · [Exact solver](../src/closure/mesh.py) · [Repairs](../src/closure/repair.py) · [Proof checker](../experiments/repair_check.py)

## A pair at two frequencies

Use two receivers observing the same transmitted signal. The difference of their reported frequencies removes the common transmitted frequency. Repeat at another carrier. Let $d$ and $y$ be the two differences, and let $s>0$ be the ratio of the second reference frequency to the first. The references are nominal band centers. Each individual reading can contain absolute error $e$. Let $a_i$ be a fixed additive offset in hertz at radio $i$, and $b$ an arbitrary term at the first frequency specific to this comparison. Set $A=a_j-a_i$ for the ordered pair.

$$
 |d-A-b|\le2e,\qquad |y-A-sb|\le2e .
$$

For $s\ne1$, the two intervals for $b$ intersect exactly when

$$
 \left|A-\frac{y-sd}{1-s}\right|\le 2e\frac{1+s}{|1-s|}.
$$

A ratio close to one amplifies uncertainty on the offset. The pure proportional hypothesis sets $A=0$. A pure fixed difference instead sets $b=0$. For a different question, let the effective proportional contribution at the reference frequency change by at most $v$ hertz per minute for each radio. Over $t$ minutes the right side of the last equation increases by $2stv/|1-s|$. In the drift calculation we hold $e=1/2$.

All comparisons may choose their own $b$ and error values. A common burst or radio reused across rows might couple those errors. Giving each its own values makes the model more permissive. A contradiction survives additional consistency requirements. An attaining solution demonstrates feasibility for this relaxed model alone. The model treats nominal reference frequencies as exact, and a median of multiple donor differences as a single effective difference.

## From a set of bands to a proof

Each bound has the form $|a_j-a_i-c|\le r+kq$ with nonnegative $r,k$. The unknown $q$ can be the per-reading tolerance or a common rate. Draw an arrow $i\to j$ of weight $c+r+kq$, and its reverse of weight $-c+r+kq$. Each arrow bounds the change of the unknown potential along it.

Adding the inequalities on a closed walk cancels every radio term. Its sum must be nonnegative. Conversely, if no negative cycle exists, shortest distances from an extra node with zero-weight arrows to all nodes give an assignment meeting every bound. Only potential differences are observed. Each disconnected component may take its own arbitrary origin. A difference between components has no finite interval.

Write a negative cycle's weight as $W+Kq$. If $K>0$ it proves $q\ge -W/K$. Raise $q$ to that exact fraction and repeat. Each step reaches a strictly larger threshold from a simple directed cycle. There are only finitely many. A negative cycle with $K=0$ contradicts every tolerance. When the search succeeds, the last cycle proves the lower limit and the final potentials attain it. [This implementation](../src/closure/repair.py) converts rational edge lengths to a common integer grid at each step. The algorithm can have many iterations. No polynomial bound on the number of jumps is assumed.

These are applications of classical difference constraints and temporal networks. See [Dechter, Meiri and Pearl (1991)](https://doi.org/10.1016/0004-3702(91)90006-6). The experimental question is which particular radio comparisons obstruct a common calibration.

## All least-cost omissions

A negative cycle must lose at least one measurement before any solution exists. Branch on each removable measurement in that cycle and remove both directions. A trusted calibration can never be dropped. Merge duplicate omission sets. Search in order of increasing number of omissions. The first depth with a feasible branch supplies the minimal number. Every minimal repair is reached because any feasible extension must meet the current negative cycle. This search counts observations equally.

The [independent checker](../experiments/repair_check.py) uses a stronger check for this example. For every subset with at most two removed edges, it either verifies a full assignment or finds a stored negative cycle that avoids the entire subset. It recomputes distances using all-pairs elimination and verifies the four tied best experiments. Exceeding a computation limit returns an error. No partial list of solutions is ranked as complete.

## Which new reading separates the alternatives?

Let $D(i,j)$ be the shortest path distance from $i$ to $j$. Every feasible potential difference $a_j-a_i$ belongs to $[-D(j,i),D(i,j)]$. Both ends are attained by distances from an endpoint. Convex combinations give every intermediate value. Under several repairs, keep the union of these intervals. Never silently fill holes.

For each proposed pair, take the smallest distance between any two repairs' intervals. An overlap has distance zero. Maximize this minimum over candidate pairs. If the new measurement has absolute error $u$, every possible answer distinguishes all surviving repairs exactly when the minimum gap is **strictly greater** than $2u$. Equality permits a shared endpoint. Answers outside all expanded intervals contradict the entire proposed family. If no candidate separates all possibilities the solver reports that explicitly.

## Predicting an individual missing report

One can use the same constraint graph with a node for a receiver offset and another for the negative unknown transmitted frequency of each burst. Their difference is the predicted reading. Connect a receiver across time only under a stated drift bound. [Register 021](bursts.md) uses just one slot at a time. Each report has a half-hertz tolerance. Add the query's own error to both ends of its interval.

With up to one arbitrary bad reading, check the intact graph and eligible single deletions. On an inconsistent graph only edges on a negative cycle need be tried. If the graph is consistent and a query is bounded, deleting an edge outside both certifying shortest paths cannot enlarge either bound. The code keeps a sufficient set of branches, including the intact case. One deletion can disconnect the query, making the union unbounded.

## A different design problem when there is one faulty report

Instead of naming the faulty link, one might want to minimize the **worst remaining diameter** of an unknown target. For a trusted extra reading $x$ of $a_v-a_u$ with error $e$, a shortest simple path in a feasible branch can use the added bound at most once. The upper bound on the target $a_j-a_i$ becomes

$$
 \min\{D(i,j),D(i,u)+e+x+D(v,j),D(i,v)+e-x+D(u,j)\}.
$$

Omit unreachable terms. Add any target reporting error. Reverse $i,j$ for an upper bound on the negative target. A branch permits $x$ in its own predicted interval, enlarged by $e$ on each side. Two different branches can realize the high and low extremes for the same $x$. For every ordered branch pair intersect the two allowed answer intervals. On that intersection the target diameter from these extremes is the lower envelope of at most nine affine functions. Its maximum occurs at an endpoint, a crossing, or a flat portion. Include unbounded cases. Maximizing over branch pairs gives the worst remaining diameter for a candidate. Choose the smallest such maximum. A useful diameter reduction need not identify the fault.

[The optional second solver](../experiments/mesh_lp.py) forms two copies of the network with only the new observation shared and maximizes their target difference. It uses floating-point optimization as a check. The field solver uses exact arithmetic. These guarantees require the declared error bounds, candidate list, fault count and measurement model.
