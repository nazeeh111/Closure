# When the short paths came back, the rest had changed

At 17:30 UTC on 11 January 2021, about one quarter of the reports in a HamSCI sample covered short paths. By 19:00 more than half did. At 20:30 the short share was back near one quarter. **The middle-distance share had risen from 25.6% to 40.1%.** Counting only the short paths would have missed that change.

[Try the three counts](#try-the-measurement) · [Verify the mathematics](mixture-method.md) · [Original experiments](path-maps.md) · [Grouped data](../src/closure/mixview/profiles.json) · [Check without installing Closure](../experiments/profile_check.py)

This study asks whether arbitrary changes in how much different groups report can explain a changing path distribution. It was designed **after** seeing the three [2021 HamSCI maps](path-maps.md). Times, groupings and allowances were explored on these same examples. The results are descriptive limits on measured fractions. There is no independent confirmation of a new atmospheric phenomenon.

## What changed

Take 20 m reports at roughly 400–2,400 km. Split the 10 km bins alternately between groups A and B. Use 32 successive 15-minute periods starting at 14:00 UTC each day. The following three rows come from B. The boundaries describe the original distance grid, with every other bin retained.

| Start UTC | 400–1,400 km | 1,400–1,800 km | 1,800–2,400 km | Total |
|---|---:|---:|---:|---:|
| 17:30 | 2,983 | 3,076 | 5,950 | 12,009 |
| 19:00 | 11,536 | 5,398 | 5,084 | 22,018 |
| 20:30 | 4,035 | 6,341 | 5,424 | 15,800 |

Suppose there are two fixed reporting profiles. Each has its own relative proportions of near, middle and far paths. Allow both the overall number of reports and the proportion coming from each profile to change arbitrarily every quarter. Every possible mixture lies on a single straight line in a triangle of proportions.

We let any fraction up to a stated limit move between the three bands in **each** quarter. The smallest such limit that admits two profiles across the day is **7.273305%** in B. In A it is **6.619799%**. Both groups identify the same three quarters above as sufficient to force their full-day limit. An explicit pair of profiles and 32 mixture weights attain each limit. This is a worst-quarter error bound. The fraction is continuous and has no assumed probability distribution.

Give the explanation another advantage. Allow 2% reassignment per quarter, then discard the most inconvenient quarters entirely. Even the best choice needs to discard **12 of 32 quarters** on 11 January in each group. Any 21 remaining quarters still contradict the two-profile explanation. The groups share times, operators and potentially both ends of links.

## Could three reporting services account for the change?

Each map combines Reverse Beacon Network, WSPR and PSK reports. Could the entire change result from arbitrary shifts in the proportions of these three services, if each service contributed a fixed distribution of path lengths? Four distance bands let us test that restriction. We do not know the actual service breakdown.

The entries below are the **smallest worst-quarter corrections**, in percent, under unrestricted mixing of the stated number of fixed profiles. Each line is a separate day and path group. Every bound has an explicit fit. Small changes in rounded numbers should be checked against the [exact fractions](../evidence/profile-check.json).

| Date in 2021 | Group | Two profiles, three bands | Three profiles, four bands | Four profiles, five bands |
|---|---|---:|---:|---:|
| 11 Jan | A | 6.619799 | 3.403417 | 1.647568 |
| 11 Jan | B | 7.273305 | 3.252123 | 1.721399 |
| 3 Nov | A | 2.067684 | 1.286355 | 0.828811 |
| 3 Nov | B | 2.495061 | 1.626266 | 0.763192 |
| 9 Dec | A | 3.936044 | 1.958289 | 1.426830 |
| 9 Dec | B | 3.647181 | 1.547997 | 1.000939 |

Four bands split at 1,100, 1,500 and 1,900 km. Five split at 1,100, 1,300, 1,500 and 1,800 km. The outside limits remain 400 and 2,400 km. Different columns therefore represent different observations. Do not read across a row as if only the number of profiles changed.

**At a 2% allowance, the three-service explanation with fixed profiles is incompatible with both January groups.** On the other two dates, there are feasible three-profile explanations at this resolution. Their components need not represent the three actual services. Within-service station turnover, distinct populations of operators, changes in interference or propagation, and the finite number of reports are all possible. Changes affecting the shape within any one service are outside this fixed-profile model.

No calibration here establishes that 2% is a realistic bound for volunteer participation. These are empirical counts. Even a completely stationary probabilistic system may fluctuate more than the allowed amount. A test of a population model would need sampling assumptions, independent repeats and a measure of dependence between reports.

## Which single count matters most?

Fit the 17:30 and 19:00 rows. Tell Closure that the third row totals 15,800. With the 2% allowance, **every** pair of compatible profiles permits only these replies.

| One count requested at 20:30 | All compatible counts | Observed | Effect |
|---|---:|---:|---|
| Near | 0–13,458 | 4,035 | A fit exists |
| Middle | **2,342–5,405** | **6,341** | Outside every fit |
| Far | 0–12,907 | 5,424 | A fit exists |

The middle count excludes 12,737 of 15,801 possible integer replies. This criterion does not assume a probability distribution over answers. The observed count exceeded the entire allowed set by **936** reports. Either other count alone leaves some two-profile explanation open. The feasible fits can differ between rows of this table.

## Try the measurement

Use a [source installation](reproduce.md#install). Run the following from the project root. First try the whole archive, then the two-row example.

```sh
closure mix --losses
closure mix --bands 4
closure mix --bands 5 --day 2021-12-09 --side A
closure mix examples/profiles/first-two.csv --total 15800 --predict before.json
closure mix examples/profiles/first-two.csv --reveal before.json --reading examples/profiles/middle.txt --out after.json
```

Use fresh output names. An identical repeated run checks the existing result. The example answer is public. For a new test, save the digest of `before.json` independently before accessing the count. At reveal, pass `--sha256` followed by that recorded digest. The command verifies the original file and regenerates the plan before opening the reading. A digest on its own cannot establish the time of issue.

* For your table, use a UTF-8 CSV of nonnegative integer counts. Enter `near,middle,far` and optionally `unknown`. The unknown reports may be allocated anywhere before the error allowance. Keep the same band definitions in every row. Supply positive totals and omit times with no sample. [Example](../examples/profiles/all-three.csv)
* `--percent 2` gives a maximum fraction per row. `--losses` also computes how many whole rows have to be omitted. `--total 1000` plans a new reading, optionally with `--known near=200`. The chosen band's count is a single unsigned integer in the file named by `--reading`.
* For four or five bands, provide distinct column names made of simple letters, numbers, hyphens or underscores beginning with a letter. No unclassified counts are supported for those two analyses. The solver reports a lower bound and explicitly states when no attaining model has been certified. Use `--out proof.json` for bounds, signed combinations, profiles and mixing weights.
* The reader accepts up to 256 rows and 1 MiB. Whole-row removal accepts up to 64 rows. The arithmetic checks a mathematical model on your measurements. It does not identify individual stations, height changes, moving fronts or the number of physical paths.

[Repeat every calculation](reproduce.md#repeat-the-stationary-profile-study) · [Data credits](path-maps.md#credit-and-prior-work) · [What to record next](mixture-method.md#how-to-test-the-interpretation)
