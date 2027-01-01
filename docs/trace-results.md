# Can the signs in one radio sweep predict the next echo?

**At Millstone Hill, yes for direction.** The first sweep told us whether the ordinary F2 echo would usually take longer or less time to return on the next sweep. Keeping just the Doppler sign at each usable frequency gave **241 correct decisions in 341 comparisons**. Ignoring where the signs occurred and taking a vote gave 204.

**The forecast from 1,000 km away failed.** Using the timing of a large change at Alpena to predict when a large change would arrive at Millstone Hill gave 11 hits. Always choosing the final interval gave 15.

[Read the illustrated study](../output/pdf/closure-sweep-study.pdf) · [Open the sweep](https://nazeeh111.github.io/Closure/trace.html) · [Bring a recording](trace-reader.md) · [Original plan](../experiments/TRACES.md) · [Physics and proofs](trace-method.md) · [Every decision](../evidence/trace-outcome.json) · [Reproduce](reproduce.md#repeat-the-ionogram-experiment)

[Test the same rule at Tromsø](arctic.md). Both Arctic comparisons fell short of their required sample sizes.\n\n## Two questions, two public records

An ionosonde sweeps a radio signal across frequencies. From returning echoes it reports a group range, the distance light would travel in half the measured delay. We followed the ordinary polarization trace assigned to the F2 layer, near the top of the ionosphere's main electron density peak. The measured path can lengthen even if no layer moves bodily upward.

We used 2–5 September 2025. [NOAA reported G2 storm conditions](https://www.spaceweather.gov/news/g2-moderate-geomagnetic-storm-levels-reached-0) late on 1 September. [BGS describes activity](https://geomagnetism.bgs.ac.uk/data_service/space_weather/alerts/update_2025-09-03.html) into early 2 September. The four days form one short record with changing conditions.

1. We tried several rules on 764 Alpena scans. The chosen local rule scored 197/294 there. We [published the rules and the 48 remote decisions](https://github.com/nazeeh111/Closure/tree/predictions-017) and [checked the public bytes](../evidence/trace-readback.json) before acquiring the 768 Millstone Hill scans.
2. We ran only the sign reader on Millstone Hill, [published the local decisions](https://github.com/nazeeh111/Closure/tree/predictions-017a) and [checked that record](../evidence/trace-local-readback.json) before measuring the held ranges. The parser read XML containing range text. It did not interpret that text as measurements during prediction.

Both sites had appeared in other work on different dates. This was a replay of public historical data. The ordering is documented by the project itself. No independent custodian kept the answers secret. The automatic scaler had already chosen the traces using the echoes. Its decisions can couple which frequencies survive, their Doppler signs and their ranges.

## The local prediction passed

On each quarter hour, ask whether negative Doppler signs tend to occur at higher frequencies than positive ones. If so, predict an increase. Reverse the prediction for the opposite ordering. On an exact tie, use the opposite of the sign majority. A completely tied decision abstains.

We compared the next scan at exactly the frequencies held in common. The answer was the sign of the median of the individual changes. Of 380 same-day opportunities, 363 received a direction, 14 of those lacked a usable change and eight more gave exactly zero. **341 were scored.** The test required 100, including at least 24 on each of two days.

| Millstone Hill UTC | Correct / scored | Accuracy | Vote alone |
|---|---:|---:|---:|
| 2 September | 66/82 | 80.5% | 54/82 |
| 3 September | 46/77 | 59.7% | 42/77 |
| 4 September | 68/90 | 75.6% | 55/90 |
| 5 September | 61/92 | 66.3% | 53/92 |
| Combined | **241/341** | **70.7%** | **204/341** |

| Control on the same 341 cases | Points | Accuracy |
|---|---:|---:|
| Take the opposite of the sign majority | 204 | 59.8% |
| Best of repeating or reversing the preceding change | 194.5 | 57.0% |
| Best constant direction | 185 | 54.3% |
| Median of six within-day shifts | 168 | 49.3% |

The requirements were at least 60% correct and at least five percentage points clear of **each** control. The smallest lead was **10.85 percentage points**. The vote and preceding-change controls get half credit on ties or unavailable history. The six rotations scored 181, 163, 157, 161, 173 and 175. They shift by matched positions, so they do not test six exact elapsed times.

* On 134 outright disagreements with the vote, the frequency rule won **85**. Throwing away the fallback entirely gave 232/329 against 195/329 for the vote.
* On 318 cases with a measured previous direction, the rule scored 223 against 183 for persistence. On 288 decisions that survive any one input sign flip, it scored 211.
* Given the exact frequency support and a choice of which signs to retain **after reading them**, 18,879 of 52,167 signs suffice to prove all 341 decisions. This omits the cost of identifying those positions.

Adjacent changes share a scan. Daytime, processing and the evolving plasma can affect many comparisons together. The four daily scores are important. Counting 341 independent trials would overstate the evidence. No probability of successful transfer to another site follows from this table.

## The remote prediction failed

In each two-hour block, Alpena picked the largest absolute change among three successive 15-minute intervals. We predicted the same position in a window beginning one hour later at Millstone Hill. The required lead was ten percentage points over the best fixed position.

| Scheduled | Issued | Both peaks clear | Hits | First / second / third fixed | Timing and sign |
|---:|---:|---:|---:|---:|---:|
| 48 | 34 | 31 | **11** | 6 / 10 / **15** | 5 |

There were 8, 3, 10 and 10 usable blocks on the four days. The minimum gap between the last source and first target **scan starts** was 900 seconds. Scan completion and reporting latency were unavailable. On the 28 blocks that also admit the zero-delay comparison, the one-hour hypothesis scored 10 against 7 at zero delay. That smaller comparison cannot rescue the registered failure. These measurements do not identify a propagating disturbance.

## What would change the conclusion?

After revealing the results we let every missing or zero range change take either direction or stay unscored. We also allowed recorded nonzero directions to be reversed. We kept the sign observations and all issued predictions fixed, recomputed the previous-change control and let the matched positions move.

**Any three reversals still pass. Four can fail.** One [explicit hypothetical example](../evidence/trace-sensitivity.json) reverses 09:15, 10:30, 12:30 and 16:15 UTC on 2 September and assigns adverse directions to gaps. The rule then scores 244/363 against 227/363 for persistence. A 4.68-point lead misses the threshold. This says how fragile the stated margin is. It does not assert that any of those readings are wrong.

[Check the independent calculation](../experiments/trace_budget_check.py) or [read the derivation](trace-method.md#how-many-answers-have-to-change).

## Acknowledgements and reuse

The two [pinned files](../experiments/trace.json) came from [Shibaji Chakraborty's public research archive](https://github.com/shibaji7/LWS_AGW_TID_Analysis/tree/96f3e4d3f0a9cade8e8a2245a079534a51ac5cf2/rt_mstid_2025/obs). We thank the Millstone Hill (MHJ45) and Alpena (AL945) operators, the Lowell GIRO Data Center and the ARTIST team. This study uses ionospheric data from the USSF SSC NEXION Digisonde network at Alpena. Its program manager is Annette Parsons. See the [provider list](https://giro.uml.edu/didbase/acknowledgements.html), [GIRO resource record](http://spase.info/SMWG/Observatory/GIRO) and B. W. Reinisch and I. A. Galkin, [Global ionospheric radio observatory (GIRO)](https://doi.org/10.5047/eps.2011.03.001), *Earth, Planets and Space* 63, 377–381 (2011).

Closure publishes its derived predictions, comparisons and checks. Original XML and individual source range profiles stay with the archive. Data retain their providers' terms. See the [GIRO rules](https://giro.uml.edu/didbase/RulesOfTheRoad.html) on noncommercial use, acknowledgement, current accounts for sharing, share-alike and involving the station teams before scientific publication. The Closure software license covers its code. No observatory endorsement or review is implied.
