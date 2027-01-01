# The minimum number of reports that can change a result

[Measured results](path-maps.md) · [Solver](../src/closure/range_budget.py) · [Independent calculation](../experiments/spot_budget_check.py) · [Exact alternative reports](../evidence/spot-sensitivity.json)

How many held radio reports would have to change their distance bin before a registered test failed? Keep group A and its forecasts fixed. Each edit moves one report from an occupied B bin to any other B bin in the same 15-minute quarter. All totals and times stay fixed. The same revised quartile must work in every comparison containing that quarter.

| Test | Fewest edits | New score | Strongest control | New lead | Lead required |
|---|---:|---:|---:|---:|---:|
| Simultaneous | **1,266** | 59.5/76 | 52.5/76 | 9.21 points | 10 points |
| Next quarter | **31** | 47/73 | 44/73 | 4.11 points | 5 points |

Only three quarters are needed for the 31 edits. Move 13 reports in the quarter beginning 17:45 UTC on 11 January, two at 20:45 on 3 November and 16 at 14:45 on 9 December. The [precise moves](../evidence/spot-sensitivity.json) use B indices, where index $k$ means original distance column $41+2k$. A move records old index, new index and report count.

There were 1,196,805 held reports in the analysis bands. Extreme changes concentrated in a few quarters can matter. This arithmetic is a sensitivity analysis of aggregated counts. One operator could generate many reports, and a time shift or an omitted receiver need not preserve totals. Nothing here estimates an atmospheric probability or identifies a faulty station.

## One quarter

Let $N$ be the total, $r=\lceil N/4\rceil$ the desired rank and $F_i$ the cumulative **count** through bin $i$, with $F_{-1}=0$. The quartile is $i$ if $F_{i-1}<r\le F_i$. To place the quartile in bin $i$ requires exactly

$$
 c_i=\max(0,F_{i-1}-r+1,r-F_i)
$$

edits. If the current quartile is below the target bin, move the excess reports from lower bins into it. If the current quartile is higher, move the missing number from higher bins. Each report can change a relevant count by at most one. This proves necessity and sufficiency. In particular the most adverse value under a fixed budget is found from the two ranks $r-b$ and $r+b$, clipped to the range of possible bins if needed.

## A shared quarter counts once

Each direction is a sign of the difference of two quartile indices. A correct prediction earns one, a tie half and an error zero. If $p$ is an issued sign, $y$ the measured direction and $h$ a control, twice the prediction's score is $1+py$ and twice its lead is $(p-h)y$. Thus each gate is an integer threshold on a sum of signed edge contributions. A rotated forecast or volume control depends only on frozen A values and the matched calendar.

For a fixed gate, connect the earlier and later quarters in every scored comparison. Each time occurs at most once as an earlier endpoint and once as a later endpoint. The result is a set of chains. For every possible final bin and total score on a partial chain, keep the smallest number of edits. Extending a chain tries an earlier quartile below, equal to or above the current one. Running prefix and suffix minima avoid a quadratic scan over all possible earlier bins. Pay the current bin's cost only once. At day boundaries combine the chains by minimizing the total cost for each sum of scores.

The least cost over all failing thresholds and all ten controls gives the exact answer. Backtracking supplies the alternative assignments. For the simultaneous comparison the binding control rotates A by −4 matched positions. For the next interval it rotates by +4. Both altered forecasts retain positive leads and fail the required margins.

The [second calculation](../experiments/spot_budget_check.py) keeps a different state. At a fixed final bin, discard an assignment only if another uses no more edits and achieves an equally low or lower score. It checks that no gate can fail with one fewer edit and directly applies the original solver's attaining moves. [Small examples](../tests/test_range_budget.py) enumerate all quartile paths.

## Can a simple daily turn explain much of the record?

A piecewise monotone profile with at most one change of direction can fall and rise, or rise and fall. It may have flat stretches. Count the edits needed to make the whole eight-hour B series consistent with a constant, a monotone change or one turn. These are full-sequence fits after seeing the data.

| 2021 | Reports | Constant | Monotone | One turn |
|---|---:|---:|---:|---:|
| 11 January | 436,069 | 30,696 | 18,955 | 1,125 |
| 3 November | 327,482 | 11,545 | 2,482 | 67 |
| 9 December | 433,254 | 22,781 | 8,569 | 130 |

The original solver tracks the last direction, position and turns already spent. The independent calculation tries each possible turning time, meeting two monotone fits at a common bin. A turning-point model is a competitor for the reported paths. It does not assign a source to the changes. A large daily displacement and small cost for a single bend can coexist.
