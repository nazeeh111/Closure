# From contradictory measurements to an experiment

[Worked radio example](bridge.md) · [Two-frequency equations](mesh-method.md) · [Solver](../src/closure/conflicts.py) · [Independent validator](../experiments/fault_check.py)

[See the correction for shared report errors](shared-errors.md). The following argument applies to the original, relaxed graph.

## A small collection of contradictions can certify a huge result

Let $G_e$ be all the source IDs used by comparison $e$. A set of omitted sources $S$ discards precisely those comparisons for which $S\cap G_e$ is nonempty. One can choose IDs representing comparisons, receivers or individual reports. Choose one convention for the whole calculation. Trusted constraints have no removable IDs.

Each retained comparison bounds an offset difference. As in the [two-frequency solver](mesh-method.md#from-a-set-of-bands-to-a-proof), it supplies a directed edge for each sign. The sum around a negative cycle is impossible. For every such cycle $C$ we must therefore remove a source in

$$
 H_C=\bigcup_{e\in C}G_e .
$$

Each $H_C$ is a set that all feasible repairs must hit. A family of disjoint such sets gives a lower bound on the number of removals. The more precise calculation solves the complete hitting-set problem on a **growing finite collection** of witnessed cycles.

1. Start with no cycles. Find all smallest collections of sources that intersect the known sets.
2. For each candidate, omit all comparisons touched by it and check consistency of the remaining graph. A new negative cycle contradicts that candidate. Keep the new requirement, discarding any redundant supersets. An entirely trusted negative cycle rules out an explanation.
3. Repeat until every smallest candidate passes. Every failed round permanently excludes at least one candidate. Since the set of sources is finite the unrestricted procedure terminates.

At termination the minimum for the witnessed cycles is a lower bound for the actual graph. Every family member attains it. Any other feasible optimum must also hit those cycles, and hence already occurs in the family. An implementation with work limits must refuse to certify a result when interrupted. Worst-case search is combinatorial.

## Why we can count millions of possibilities

Put two sources into the same class only when they affect exactly the same set of comparisons. A smallest repair cannot contain both. It could drop one without restoring a single comparison. Replace each class with one representative. For any minimum set of representatives, multiply the sizes of its selected classes. This gives the exact number of original sets it stands for. Different selected class lists represent disjoint families. Sum the products. Several class lists can still leave identical retained comparisons, so we group once more by the actual remaining table when making predictions.

The [proof file](../evidence/bridge-faults.json) stores the incidence, interchangeable IDs, witnessed cycles, compressed solutions, multiplicities, one fitting assignment and the diagnostic designs. The [separate verifier](../experiments/fault_check.py) reconstructs the classes, verifies every negative directed walk, independently enumerates the smallest covers, then checks every distinct retained table using exact all-pairs elimination. The [archive audit](../experiments/bridge_check.py) checks reuse of reports up to renaming. The validator needs no scientific packages.

## A guarantee with no assumed distribution

For each retained graph, shortest paths give an attainable closed interval for the proposed offset. If its endpoints are disconnected, allow the whole real line. Enlarge each finite interval by the measurement error bound $u$ at both ends. Give a graph weight $w_i$ equal to the number of concrete sets it represents, or one when counting distinct tables. Write $I_i$ for its enlarged interval.

$$
 G=\sum_i w_i - \max_{z\in\mathbb R}\sum_{i:z\in I_i}w_i .
$$

For **any** reply $z$, at least $G$ explanations are excluded. The bound is sharp because the maximum overlap is attained, including when intervals meet at just one endpoint. [The algorithm](../src/closure/next_offset.py) sweeps the sorted endpoints, adding all starts before removing any ends at a tie. The independent calculation instead subtracts the number of intervals already ended strictly before each start. The displayed recommendation maximizes $G$ over available pairs. This order concerns a single trusted direct measurement. It is conditional on the stated noise allowance and the chosen family of minimum repairs.

## How the conclusion depends on error

For a fixed set of omissions the full graph has a least common tolerance proved by a tight directed cycle and an attaining potential assignment. Any **strictly better** set of additional omissions must touch that cycle. [The sensitivity search](../src/closure/thresholds.py) follows only those branches to find an optimum for every requested removal count. Ties need not be enumerated for this calculation. The [checker](../experiments/bridge_check.py) proves every lower bound by following all branches on the certified cycles. See [the resulting tolerances](../evidence/bridge-limits.json).

This is an analysis of compatibility. Real errors may be correlated. Permitting separate proportional terms and independent error choices in each comparison gives additional freedom even where a source was reused. Marking an input questionable drops every affected comparison conservatively. These assumptions are part of the experiment.
