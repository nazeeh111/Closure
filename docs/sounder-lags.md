# Which instrument moved first?

When the critical frequency changed at the reference instruments, the Scranton delay often changed in the opposite direction. A shift in time makes a large difference to the strength of this pattern. **The strongest comparison used later Scranton data. It cannot be used as an early warning.**

This [exploratory analysis](../experiments/ion_contrast.py) uses the same 20 days as the [original prediction test](ion-results.md). The high band and reference variable were selected after seeing the scores. It does not change the original decisions. The different choices of time offset and change interval are dependent.

## One comparison with the clock reversed

Fix a reference issue time, for example 17:00 UTC. Its target combines the available Digisonde profiles at 17:07:30, 17:15:00 and 17:22:30. Use the middle of that schedule as the nominal reference time.

* The **earlier** Scranton hour runs from 16:00 up to 17:00. Its midpoint is 45 minutes before the reference centre.
* The **later** Scranton hour runs from 17:30 up to 18:30. Its midpoint is 45 minutes after the centre.
* In each case, measure the change from the corresponding hour **90 minutes earlier**. At the remote site use the change in critical frequency over the same 90-minute span. Compare changes on two dates at the same UTC. A larger increase in apparent height predicts a larger decrease in critical frequency. Score a match as one and any tie as half.

Use the raw Scranton median height saved to nine decimal places before clipping, or the saved echo fraction. Subtract the two source values and round to six places, breaking halfway ties to even. Take reference differences in integer billionths of a MHz. These are calculation precisions.

For each reference epoch, require usable Scranton heights at **every** tested offset from −135 to +135 minutes in 30-minute steps, at both ends of the change. This selection depends on data through three hours **after** the original issue, even in the early column and for echo fraction. Thus the same pairs enter the entire curve. Among these, 133 dates and times qualify at the source, and 128 also qualify at each reference. Membership can differ between stations. The exposure times are midpoints. Changing detection within the hour can move the effective time of the median.

| Nominal Scranton midpoint relative to remote centre | Millstone Hill · 851 pairs | Alpena · 853 pairs |
|---|---:|---:|
| −135 min | 49.18% | 46.19% |
| −105 min | 38.13% | 43.02% |
| −75 min | 31.84% | 42.97% |
| **−45 min** | **35.43%** | **43.67%** |
| −15 min | 52.64% | 49.71% |
| +15 min | 67.69% | 57.03% |
| **+45 min** | **70.92%** | **65.36%** |
| +75 min | 62.57% | 65.36% |
| +105 min | 53.64% | 60.38% |
| +135 min | 49.71% | 52.34% |

After deleting any two calendar dates the later advantage ranges from 29.08 to 40.03 percentage points at Millstone Hill and 17.14 to 26.86 at Alpena. Let the unmeasured changes take arbitrary values and use the [shared-outcome bound](joint-ranks.md). The possible difference stays inside **31.65 to 36.75** and **17.70 to 22.48** percentage points, respectively, on 921 potential pairs. These outer endpoints relax consistency between adjacent changes. These checks concern different uncertainties and are applied separately.

## What if only the source history were available?

We [recounted the early estimate](../evidence/time-support.json) under four eligibility rules. The first three use only Scranton data available by issue according to the timestamps. The same two later reference blocks are required to score a case. These are exploratory tests after reveal.

| Scranton requirement | Millstone Hill, height order | Alpena, height order |
|---|---:|---:|
| Only the two earlier estimates, all possible hours | 35.41% of 2,111 | 43.97% of 2,007 |
| Only the two earlier estimates, restrict issue to 16:00–20:00 UTC | 36.49% of 1,036 | 43.50% of 1,038 |
| Same hours, require estimates every half-hour from three hours earlier through issue | 35.28% of 863 | 43.23% of 864 |
| Also require availability through three hours after issue | 35.43% of 851 | 43.67% of 853 |

Future selection had a small effect on the early height score here. The last restriction removed one source row from the preceding line. Retaining nine places for changes on the last line alters three pair scores at Millstone Hill and four at Alpena. Aggregate scores become 35.49% and 43.67%. Using echo fraction across all hours with attempts at both times, without a height requirement, gives 48.88% of 2,229 and 54.27% of 2,106.

## Are the two hours actually independent?

The earlier change uses the source at offsets −135 and −45. The later change uses it at −45 and +45. This puts the same central reading on opposite sides of a subtraction. A single excursion can strengthen one curve and weaken the other. There is no physical independence assumption in the arithmetic.

We also checked intervals that do not reuse that exact endpoint. With changes over 180 minutes, the two sets of source hours are disjoint. The later advantage was 32.00 and 28.81 percentage points, rounded. Changing the interval changes the eligible rows. Using the fraction of echoes in place of height at 90 minutes changed the later advantage to +8.75 at Millstone Hill and **−6.33** at Alpena. [All intervals and supports](../evidence/ion-contrast.json) include 30, 60, 90, 120 and 180 minutes and the untransformed levels.

## What would settle it?

A disturbance crossing the sites, a common change in illumination with different local responses, group retardation, a receiver’s selection of returns or an unrecognized station timing error could each affect the ordering. A shift giving the best comparison does not measure travel time. The [Scranton code](https://github.com/HamSCI/hamsci_ionosonde/blob/f522da801f468718447d0d2e17d73c7445779013/hamsci_data.py) reads times from file names. We have no simultaneous raw timing reference here.

An informative repeat would record the returned waveform and independent UTC check at Scranton, with a local profile measured on the same clock and a geographically separate held site. Lock a direction and time offset before scoring the held site. Compare the observed changes with the same times on another date and with the opposite time direction. Save all attempted observations so selection can be measured.

[Recount these comparisons](reproduce.md#the-scranton-sounder) · [Detector sensitivity](count-floor.md) · [Data providers and terms](ion-method.md#sources-and-scope)
