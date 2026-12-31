# The same 65 hits can pass or miss

**Tromsø did not supply enough observations for either registered test.** The predictor got 58 of 89 changes right, against 51 for a vote. It needed 100 comparisons. A second test had 52 of the required 80.

That shortfall led to a useful question. If a station could recover a few missing measurements, would it matter **which ones**? Here two recovery plans would each bring the predictor to 65 hits in 100 comparisons. One would pass and one would miss. The deciding difference is a single success by the control.

[Try both schedules](https://nazeeh111.github.io/Closure/trace.html#recover) · [Prediction rules](../experiments/ARCTIC.md) · [Public decisions](https://github.com/nazeeh111/Closure/tree/predictions-018a) · [Recorded results](../evidence/arctic-outcome.json) · [Hypothetical additions](../evidence/arctic-design.json) · [Reproduce](reproduce.md#repeat-the-arctic-experiment)

## What the station measured

We used the entire five-day TR169 example in [pi-tgo's archive](https://github.com/pi-tgo/digisonde24h/tree/a718663dd91a3eacfa011ce0a5ca206160e16354/data). The [rules](https://github.com/nazeeh111/Closure/tree/predictions-018) and [file identifiers](../experiments/arctic.json) were public before we acquired the 476 soundings. We read the ordinary F2 Doppler signs and their frequencies. We then published 141 direction forecasts and 334 abstentions before interpreting the range fields. See the project checks [before acquisition](../evidence/arctic-readback.json) and [before scoring](../evidence/arctic-local-readback.json). This was a historical replay of public data without an independent custodian.

We applied the [Millstone Hill rule](trace-method.md) unchanged to a high-latitude observatory with an older file format. The [SAO-4 reader](../src/closure/sao4.py) translates the integer code at each frequency through that sounding's table. It checks nominal frequency and UTC time. It skips interpolated points with zero amplitude. The measured group range represents an apparent distance. It can change without vertical motion of a layer.

| April 2020 UTC | Directions issued | Comparable | Correct | Vote points | Three-scan comparisons |
|---|---:|---:|---:|---:|---:|
| 4 | 27 | 20 | 15 | 8 | 8 |
| 5 | 29 | 23 | 19 | 13.5 | 15 |
| 6 | 34 | 21 | 10 | 15 | 14 |
| 7 | 33 | 20 | 11 | 11.5 | 13 |
| 8 | 18 | 5 | 3 | 3 | 2 |
| Total | **141** | **89** | **58** | **51** | **52** |

**Primary test.** Accuracy was 65.2%. The strongest control scored 57.3%. The minimum was 100 cases including 24 on each of two days. Even the busiest day had only 23. Support failed, so no pass or miss is assigned. The machine-readable flag `supported: false` takes precedence over the Boolean `pass` flag.

**Direction of time.** At the same exact frequencies across three scans, the sign rule agreed with the next change 35 times and the previous change 29 times. Reversing the previous direction gave 23. This needed 80 triples with 20 on each of two days. It is also untested. These tests do not determine the arrival time of a traveling disturbance.

Of 475 same-day opportunities, four lacked a scan, 141 had no usable signs and 189 had too few signs. Among the 141 predictions, 12 lacked a usable range endpoint, 31 had too few shared frequencies and nine had exactly zero median change. The archive supplied no usable extraordinary F2 sequence for a polarization comparison.

## What a second measurement could settle

The following **post-reveal** calculation asks about missing data. The additional readings do not exist in the published evidence. We do not relabel the original outcomes.

Keep all forecasts, original range values, ties and existing comparisons fixed. At any of the 43 issued intervals without a measured change, suppose a second calibrated record could supply a missing range at a frequency measured at the other endpoint. Count one additional range at one time and frequency as one reading. Keep exactly 16 pairs in each restored interval. Assume each new range could be **anything from 100 to 900 km**. No smoothness, fitted profile or interpolation is assumed.

* **4 April, 03:45 UTC** has 15 pairs. Whatever the sixteenth value, the median would be between −12.5 and −10 km. One more valid measurement would suffice to certify a decrease.
* **8 April, 06:30 UTC** also has 15 pairs. The median can be as low as −2 km or as high as +0.5 km. A sixteenth value can change the answer. It cannot be counted in advance as a guaranteed direction.

**Thirteen intervals** have a nonzero direction that is guaranteed for every placement and value of their missing counterparts at 16 matches. The other **30** admit both directions at every placement. We checked frequency spans explicitly. The narrowest possible 16-channel set spans at least 750 kHz here, above the 500 kHz minimum.

## What changes the verdict?

Choose only intervals whose directions are guaranteed. Require 100 comparisons with 24 or more on two days. No previously scored or tied median may change. Other unselected gaps must remain unsupported. The first two rows give the cheapest schedules of each kind, in individual missing readings.

| Hypothetical schedule | New readings | Cases | Predictor | Strongest control | Required lead met |
|---|---:|---:|---:|---:|---|
| Cheapest to reach support | 28 | 100 | 65 | 61 | No |
| Cheapest that could pass | 30 | 100 | 65 | 60 | Yes, exactly |
| All guaranteed intervals | 39 | 102 | 66 | 62 | No |

The first two plans share ten restored intervals. Exchange **7 April at 06:00 UTC** for **5 April at 13:30 UTC**. The first requires four extra readings, the second six. Both intervals favor the predictor. The vote is right only on the first. That one point determines whether the required five percentage point lead holds.

Of **86** schedules reaching both support requirements, **35** would pass. All 35 require both 5 April at 13:30 and 8 April at 06:00 UTC. These frequencies and times identify a sensitivity of the comparison. The fraction 35/86 is a count over choices, with no probability model. All 14 schedules adding 12 or 13 intervals would miss.

**For a new campaign, choose the recovery order before examining the outcomes.** Publish the eligible intervals, missing-channel rule, limits and stopping schedule. Retain failed and unavailable comparisons. An analyst choosing the apparent winner afterward can change the finding even with a fixed predictor, fixed score threshold and no fabricated readings.

## Why those bounds and costs are exact

Let $m$ be the number of existing matches and $k=16-m$. Keep the $m$ measured differences. Every eligible frequency has exactly one recorded endpoint. If the earlier range is $a$, its new difference lies in $[100-a,900-a]$. If only the later range $b$ is known, the interval is $[b-900,b-100]$. Denote their lower endpoints by $L_i$. Their upper endpoints are $L_i+800$ in km.

The median is monotone in each input. For any placement of $k$ new readings, setting all differences to their lower or upper endpoints realizes its minimum or maximum. Across placements the smallest possible minimum uses the $k$ smallest lower endpoints, and the largest possible maximum uses the $k$ largest upper endpoints. Those are the **outer bounds**. If both share a strict sign, every completion has that sign.

To show that *every placement* permits both directions, use the $k$ largest lower endpoints and $k$ smallest upper endpoints instead. If the resulting minimum is negative and the resulting maximum is positive, even the least favorable placements allow either sign. These **inner bounds** prove the other 30 cases. The range model does not require that all these assignments be compatible with a single electron-density profile.

One restored cell could in principle benefit two adjacent intervals. The only adjacent pair among the 13 guaranteed intervals starts at 13:15 and 13:30 on 5 April. No frequency exists at both outer scans and is absent from the middle one. No one-sided recovery can pay two deficits. Adding the deficits gives a lower bound.

The [search](../src/closure/range_design.py) constructs a 39-cell schedule for the entire pool. Removing the requests for unwanted intervals realizes every eligible subset at its lower bound. The [separate reader](../experiments/arctic_check.py) checks each eligible projection on the original timestamps and frequency sets. In the 30-reading plan an unselected neighboring comparison grows from 9 to 12 shared frequencies. It stays below 16. If **no** additional matches in unselected intervals are allowed, the 13:30 interval cannot qualify. It needs six and has only three isolated counterparts. Under that stricter condition no passing schedule exists.

The [design record](../evidence/arctic-design.json) stores the slots, bounds, schedule cells, adjacent effects and recalculated controls. Slots count UTC quarter hours from 4 April 00:00. Cells are pairs of slot and integer hertz. Divide `inner` and `outer` values by 2,000,000 to get kilometres. `margin` counts twentieths of a hit beyond the required lead. No range precision is implied.

## Credit and scope

Thanks to [Tromsø Geophysical Observatory, UiT The Arctic University of Norway](https://site.uit.no/spaceweather/data-and-products/ionospheric-conditions/ionospheric-soundings/), pi-tgo and the Digisonde teams. We used the [SAO-4 documentation](https://ulcar.uml.edu/~iag/SAO-4.htm) and checked decoding on a separate [AS00Q test record](https://github.com/breid-phys/dgsraw/tree/HEAD/testdata). Source data remain with the providers under their terms. No new instrument deployment, live forecast or external review is claimed.
