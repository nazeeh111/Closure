# All the echo multipliers the data permit

[What we measured](ladder.md) · [Algorithm](../src/closure/echo_order.py) · [Independent check](../experiments/echo_set_check.py) · [Tests against enumeration](../tests/test_echo_order.py)

A best fit can land between two very different possible explanations. A more useful question in the field is whether **any** explanation with a proposed multiplier survives the measurement errors. We can answer that for a continuum of multipliers without selecting the bad echoes first.

## Assumptions

For observed frequency $f_i$, let $x_i$ be an early estimate of a signed gap and $y_i$ the later measurement. Treat the estimates as fixed. At least $k$ rows have to obey

$$
|y_i-g x_i-b(f_i)|\le e,\qquad |b(u)-b(v)|\le L|u-v|.
$$

Here $g$ is a common multiplier between zero and four. Each file has its own bias curve $b$ with arbitrary offset. A rate $L$ limits its change per frequency unit. The tolerance $e$ applies to each retained gap. All other observations may be arbitrarily wrong. No independence or noise distribution is assumed. A frequency bound alone cannot handle time variation within a sweep unless the combined change satisfies the same bound.

## A check for a single multiplier

Set $r_i=y_i-gx_i$. Two observations are incompatible exactly when

$$
|r_j-r_i|>2e+L|f_j-f_i|.
$$

Necessity follows by subtracting their two equations. Conversely, suppose every pair in a nonempty set $S$ passes. Define

$$
b(f)=\min_{i\in S}\left(r_i+e+L|f-f_i|\right).
$$

Every term changes at most at rate $L$, so the minimum has the same bound. At $f_j$ the term for $j$ is $r_j+e$, and every term is at least $r_j-e$ by the pairwise check. This single function satisfies the entire set. A list of surviving rows plus this curve proves feasibility.

Orient every failed pair toward the larger residual. Two successive strict increases together exceed the end-to-end threshold by the triangle inequality. The arrows therefore give a strict partial order. Feasible sets are exactly its *antichains*, sets with no two elements connected by the order. A *chain* is a group of mutually incompatible observations. A partition into $p$ chains proves that no more than $p$ observations can survive.

Build a bipartite graph with a left and a right copy of every row. Each arrow goes from its left start to its right end. A matching of size $m$ links rows into $n-m$ chains since the order has no cycles. A maximum matching gives a minimum partition and a largest antichain of the same size by [Dilworth's theorem](https://www.maths.tcd.ie/EMIS/monographs/Diestel/en/GraphTheoryII.pdf#page=49). The tool returns both lists and a bias curve for each requested rival. Check every chain and every fitted gap to verify both directions of the bound without trusting the search.

## Preserve isolated values

For a pair with $x_i\ne x_j$, either arrow changes only at

$$
g=\frac{y_j-y_i\ \pm\ (2e+L|f_j-f_i|)}{x_j-x_i}.
$$

There are at most two events per pair. Sort the exact rational events together with the limits 0 and 4. At a boundary, remove all arrows ending there, query the maximum, then insert the arrows starting there and query the open interval. Equality is allowed. Each feasible open interval has feasible endpoints. An isolated point may also be feasible. A numerical grid can miss such a solution or join bands that ought to stay apart. Equal early gaps impose a constant comparison.

Matching starts from the last valid partial matching and searches for augmenting paths until none remain. For multiple files, first merge each file's intervals. At a shared boundary, count new arrivals before removing departures, so that one file contributes at most one vote and exact ties survive.

For the converse question at fixed $g,e$, increasing $L$ can only remove conflicts. Test zero and the positive ratios $(|r_i-r_j|-2e)/|f_i-f_j|$ at distinct frequencies. The first admissible value per file gives the critical rate. Sort those rates to determine the minimum needed to support any required count of files.

## Which reading distinguishes two surviving explanations?

For a proposed frequency $f_*$ with known early gap $x_*$ and a trusted new reading of tolerance $e_*$, each old observation allows an interval for the new measured gap. Its center and radius are

$$
r_i+g x_*,\qquad e+e_*+L|f_*-f_i|.
$$

At a proposed answer, keep only rows whose intervals contain that answer, then ask whether their induced order still has an antichain of size at least $k$. Sufficiency follows from the same minimum construction, giving the new point its own tolerance. Scanning the endpoints yields the **union** of attainable replies, including all alternative subsets. Taking only the extreme values would fill real holes in the answer set.

For two proposed multipliers, take the smallest distance between their two unions. A positive value guarantees that no single allowed reading fits both. Select the candidate with largest such distance. This optimizes one reading, with availability assumed and an unchanged allowance on existing bad rows. The [example](ladder.md#try-a-measurement) also shows when the test can reject both hypotheses.

## A second route to the answer

The verifier independently decodes [the archive](../experiments/ladder_check.py). Map each observation to $(r_i-Lf_i,r_i+Lf_i)$. An arrow requires a strict increase exceeding $2e$ in **both** coordinates. Sort right endpoints by first coordinate. Make a left candidate eligible once it clears the first-coordinate threshold. For the current right endpoint consume the eligible candidate with the **largest** second coordinate still strictly below the second threshold.

To see why this works, consider an optimum that uses another candidate. The unused smaller candidate will remain eligible by first coordinate for every later endpoint. If the larger one was reserved for a later endpoint, the smaller one can take its place there. An optimum skipping the present match can likewise move a later match forward or add one. Repeated exchange gives the greedy matching. This calculation rebuilds each event from scratch, using exact scaled integers. It checks hashes of every file's intervals at all ten settings, the joint bands and twenty critical rates. Run both [standard-library checks](reproduce.md#repeat-the-polarization-gap-test).

The mathematical ingredients have precedent. See [Jha and Raskhodnikova on Lipschitz violations](https://madhavjha.com/files/lipschitz-FOCS2011.pdf) and [Kyng and collaborators on Lipschitz learning](https://arxiv.org/abs/1505.00290). The contribution here is a measurement procedure combining the signed interleaved observation, continuous multiplier sweep, separate file offsets, arbitrary omissions and exact feasible replies for planning. We make no claim to a new matching theorem.
