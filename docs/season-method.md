# Deciding a comparison before every gap has been filled

[Winter experiment](season.md) · [Planner](../src/closure/recover.py) · [Independent count check](../experiments/season_check.py) · [Independent policy check](../experiments/season_policy.py)

## Why a hit can be worth two points against one competitor and nothing against another

A pair has a prediction $p$ and competitor $c$, each equal to $+1$ for second or $-1$ for first. Its true direction $z$ can also be zero for a tie. Count in half points. The prediction earns $w=1+pz$. A miss, tie or hit is worth 0, 1 or 2.

Against a second prediction $q$ the difference in half points is $(p-q)z$. It vanishes when both predictions agree. Where they disagree the difference in **points** is $w-1$. Write $D(q)$ for the set of pairs where the two predictions differ. The lead in points is therefore

$$
 \sum_{i\in D(q)}w_i-|D(q)|.
$$

The five rules become requirements on sums of half points. For a schedule of $N$ pairs, a minimum fraction $a$ and a required lead fraction $b$ over the two constants, they are

| Goal | Contributing pairs | Half points required |
|---|---|---|
| Score floor | All | $\lceil 2aN\rceil$ |
| Beat first by the lead | $p=+1$ | Group size plus $\lceil bN\rceil$ |
| Beat second by the lead | $p=-1$ | Group size plus $\lceil bN\rceil$ |
| Strictly beat the competitor | $p\ne c$ | Group size plus one |
| Strictly beat its opposite | $p=c$ | Group size plus one |

Subtract measured half points from each goal. A nonpositive requirement can be removed. A requirement above twice the number remaining in its set makes a pass impossible. As long as neither boundary decides the test, it remains open. Assigning every missing reply to match the main predictor simultaneously maximizes all margins. Opposing it simultaneously minimizes them. These completions describe possible signs under the rules. They do not assume the same atmospheric field can realize all of them.

## Two goals suffice on the winter archive

On 221 planned pairs with 195 known answers, the residual requirements in table order are **18, 6, 3, 0, 18** half points. Denote by $D$ the 14 unresolved pairs differing from the inverse coverage control, and by $L$ the 12 predicting the second day.

* Earning 18 on $D$ guarantees 18 overall. Only four of those 14 also belong to $L$. At most eight of the required 18 half points can come from them. At least ten must then come from predictions of the first day, more than the three required.
* The six on $L$ remain necessary. It is possible to get 18 on $D$ entirely from its ten first-day calls. Conversely, the eight members of $L$ outside $D$ can supply six without any success on $D$.

This leaves 9 points on $D$ and 3 on $L$. Four of the 26 unknown pairs are outside both. For a general schedule, requirement $A$ is redundant if some other requirement $B$ already demands at least $r_A+2|B\setminus A|$ half points, where $r_A$ is the remaining amount on $A$. Remove implied goals one at a time. This safe simplification need not identify every possible redundancy.

## Minimum cost to force either decision

Partition pending cases by the four signs $(p,c)$. Every case in a class contributes to the same goals. Choose how many cases in each class to recover. To force a pass, let the chosen replies all be hits and all remaining replies misses. If even this favorable set cannot guarantee a pass then no other answers on that set can. To force a failure, swap the roles of hits and misses.

For a fixed count in each class choose its cheapest cases. Enumerating the products of the four count ranges gives the exact least favorable-answer cost for each decision, or reports that the decision is impossible. Ties cannot yield a cheaper certificate because they lie between a miss and a hit in every margin. The [direct check](../evidence/season-check.json) instead enumerates 2,475 grouped binary completion patterns and calculates the scores against all five rules. Those patterns are not equally probable.

## Expected cost of the next observation

This is a different optimization. Specify three common probabilities for miss, tie and hit. Assume independent replies and known additive recovery costs. Let $V$ be the least expected remaining cost. A fixed verdict has $V=0$. Otherwise, for candidate $i$ with cost $k_i$ and state $S$, write $S_{i,j}$ for the state after receiving $j$ half points. Then

$$
 V(S)=\min_i\left[k_i+\sum_{j=0}^2 \Pr(j)V(S_{i,j})\right].
$$

A class can be processed in increasing cost order. For two interchangeable cases, swap their names throughout a decision tree that asks for the more expensive first. The outcome distribution is unchanged. Branches asking for both have unchanged cost. Branches asking for only one are no more expensive. A case outside every remaining goal cannot affect the answer and has no predictive value for other answers under independence.

Use a state consisting of the remaining class counts and residual goals. Evaluate recursively with memoization. With integer weights summing to $B$, multiply each value by $B^m$ where $m$ is the remaining number of missing pairs. Child costs then combine by integer additions and multiplications. No numerical comparison tolerance affects the selected order. Break equal expected costs by smaller immediate cost and then ID. The cheapest-first comparison uses immediate cost and ID with the same goal reduction and stopping rules.

The [second implementation](../experiments/season_policy.py) checks the two-goal reduction over all 28,917 grouped half-point assignments and solves a separate bottom-up table for independent fair binary outcomes. It obtains the same least expected cost, $15117889/1048576$ daily fits. A one-day recovery contributing only to $D$ and a one-day recovery contributing to both can be equally good first choices. The first listed ID is a tie break.

If failed recoveries are possible, costs are shared, or nearby outcomes are correlated, this expected-cost analysis does not certify the best order. The logical decision checks remain valid for all possible replies. The example has no validated model for reconstructing absent data. An observation acquired under a changed definition requires a separate experiment.
