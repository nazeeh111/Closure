# Save a fifth of the samples and estimate a rate

Which clips you keep can bias a rate in either direction. In these recordings, choosing the highest-priority clip exaggerated how often the frequency estimate changed sharply. On one real receiver, the selected clips crossed a 0.5 Hz threshold **81.1%** of the time. Across the complete recording the fraction was **70.8%**. A randomized survey of the same size estimated **69.1%**.

Use [ordinary retention](retain.md) when looking for examples. Use a survey if the goal is to learn about all the clips in the recording. This page concerns a property of an estimator, not the occurrence of atmospheric disturbances.

## Make a survey

Write down your station, channel, start and stop time, rules for lost data and one threshold **before** running the survey. For a first exercise use the two [10 MHz recordings](retain.md#try-two-real-recordings). Use fresh output names and record the printed inventory SHA-256 separately.

```sh
closure retain work/radios/single work/draw --survey
closure retain work/radios/single work/draw --survey --verify
closure rates work/draw --threshold-hz 0.5
```

Append `--receipt` and the 64-character inventory SHA-256 to the last command to check the inventory against your original record. The inventory binds the exact output metadata, including byte order, and the sample checksum. The size check uses the longest possible indices under any draw so the choice cannot affect acceptance near the file limit. The first command draws once and saves the complex samples, their UTC timestamps, inclusion probabilities and source hashes. The second verifies the saved result against the original using those same draws. The last command needs only the retained bundle. Keep the original until you have verified it. Rerunning into a fresh directory makes a **different draw**. Do not shop among draws or stop early when the result looks interesting.

Survey mode requires an integer rate of 2 to 250,000 complex samples per second. It uses every complete finite UTC minute inside a capture. Missing minutes, partial captures and minutes with nonfinite values are outside the population. Check the reported skip count and the source schedule. If the receiver stops during a storm, a perfect survey of its remaining samples still misses the storm. The analysis pools all qualifying clips in the bundle. Use a single channel and setting when that is what you want to describe.

## Read the output

The measure $J$ is a mean absolute frequency second difference at a four-second lag. We estimate each second's frequency from the average principal phase increment within that second. See [calculation and failure modes](retain.md#does-strength-on-one-receiver-select-a-change-on-another). Any zero sample or exactly ambiguous half-turn in that calculation marks the clip unresolved. Values near wrapping or near zero can still be noise dominated.

- **`estimated_over_fraction`** estimates the share of *all candidate clips* that are resolved and strictly above your threshold.
- **`estimated_over_or_unresolved_fraction`** also counts unresolved clips as possible exceedances. The two estimates address different outcomes. Neither divides by the number that happened to be resolved.
- **`outer_95`** accounts for the random draw and allows either classification for every unresolved clip. It is conditional on this fixed population and one threshold. It does not cover receiver errors, recording gaps, future days or a threshold chosen from the results.
- **`bounds_without_randomization`** only uses what was saved. The missing four fifths can take any value. Use these wide bounds if the draw cannot be trusted. Even a matching hash cannot certify a random choice or complete coverage.

Individual weighted estimates can fall outside zero to one on small samples. We leave them untrimmed to preserve the expectation. The displayed interval endpoints are limited to the possible range.

## Comparison with full data

The following is an exploratory check after the original measurements were known. We used the first draws, then enumerated all ten tickets for each minute and inspected the entire population. The threshold is illustrative. The Tokyo values are calculated from published frequency averages, while W2NAF uses native complex samples.

| Source | Total clips | Resolved and over | Unresolved | Always keep the priority clip | Expected unweighted survey | Weighted expectation |
|---|---:|---:|---:|---:|---:|---:|
| Tokyo, Dec 3–10 | 57,560 | 17,639 | 0 | 42.36% | 36.50% | 30.64% |
| May 10, W2NAF multiband | 7,200 | 4,363 | 142 | 69.93% | 65.26% | 60.60% |
| May 10, W2NAF single | 7,190 | 5,090 | 0 | 81.08% | 75.94% | 70.79% |

| W2NAF stream | Kept | Saved over / unresolved | Full possible range | First weighted estimates | 95% outer interval |
|---|---:|---:|---:|---:|---:|
| Multiband | 1,440 | 961 / 31 | 60.60–62.57% | 62.18–63.94% | 55.02–71.09% |
| Single | 1,438 | 1,099 / 0 | 70.79% | 69.12% | 61.96–76.29% |

The intervals cover the respective complete-record ranges in these two examples. Two cases cannot measure a coverage rate. The expectations equal the observed full fractions by construction, which checks the implementation. The two receiver estimates need not be equal.

[Actual draws](../evidence/clip-tickets.json) · [Counts, estimates and sample hashes](../evidence/clip-survey.json) · [Reconstruction from original arrays](../experiments/clip_survey.py)

After `python -m experiments.data storm`, run `python -m experiments.clip_survey`. It replays the two original ticket strings from the 2024-05-10 archive. Each digit corresponds to one consecutive complete finite minute as exported for that receiver. It reconstructs the two sample payloads without using the retention writer and checks the published hashes and statistics. The Tokyo calculation uses the [issued priorities](../evidence/tokyo-choices.csv) and [revealed scores](../evidence/tokyo-labels.csv). No Tokyo survey draw is represented as observed.

## Why the estimates work

Treat the entire recording as fixed. Each of $n$ minutes contains five clips. Let $p_j$ be the chance of saving clip $j$ in that minute. To bound the inverse weighting, require $1/(5p_j)\le 2$. Each clip must then receive at least one ticket out of ten. Assign the other five tickets to the highest-priority clip. With a unique preferred clip, this maximizes expected priority subject to that constraint, since moving any spare probability to a larger score never decreases the expectation. The priority clip has six tickets. If the ranking ties at the top or a whole second has zero level, use two tickets per clip. In this fallback case we give up any further gain in priority. The software calls the operating system's random source once per eligible minute and records each draw.

For a binary indicator $y_j$ let $I$ denote the selected index and compute

$$
Z=\tfrac12 + \frac{y_I-\tfrac12}{5p_I}.
$$

The expectation over the lottery is

$$
\mathbb E Z=\tfrac12 + \sum_{j=1}^{5}p_j\frac{y_j-\tfrac12}{5p_j}
=\frac15\sum_{j=1}^{5}y_j .
$$

Averaging $Z$ over minutes therefore estimates the full clip fraction without selection bias, even if the ranking is bad or consecutive minutes are similar. This is [Horvitz–Thompson weighting](https://doi.org/10.1080/01621459.1952.10483446) applied to the deviation from a known constant. It relies on the stated sampling probabilities. It is unnecessary to assume independence of the radio signal.

Apply the formula separately to two indicators, one for resolved exceedances and one for exceedances or unresolved clips. Their population means bracket any completion of the unknown classifications. The value of $Z$ lies between −0.5 and 1.5 in a priority minute and between 0 and 1 in a uniform minute. Write $w_i$ for the width, respectively 2 or 1. With independent tickets, a one-sided [Hoeffding bound](https://doi.org/10.1080/01621459.1963.10500830) for each mean and a union bound give the common margin

$$
r=\frac{\sqrt{\tfrac12\log(40)\sum_i w_i^2}}{n}.
$$

The chance the lower estimate minus $r$ is too high is at most 1/40. The chance the upper estimate plus $r$ is too low is also at most 1/40. Together the two failure probabilities sum to at most 5%. A uniform random minute has width 1 for **every** ticket. For the preferred design the width is 2 even when the favorite was selected. Substituting the observed weight for this worst-case width would invalidate the argument.
