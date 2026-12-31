# Register 018 · Does the Millstone Hill result survive in Tromsø?

**We predict the next 15-minute change in apparent range at a high-latitude station.** This is a new historical transfer test of [register 017](TRACES.md). We will also test whether the rule is more successful going forward than looking back. These are separate decisions.

## What is held out

All 476 files for TR169, 4–8 April 2020 UTC, in the [Tromsø archive](https://github.com/pi-tgo/digisonde24h/tree/a718663dd91a3eacfa011ce0a5ca206160e16354/data). The [file list](arctic.json) totals 1,735,795 bytes. We inspected filenames, sizes, object identifiers, directory metadata, the upstream decoder and the [SAO-4 specification](https://ulcar.uml.edu/~iag/SAO-4.htm). We have not downloaded the soundings, inspected plots or used their reported values. Another copy of the directory did not provide a pilot. The legacy decoder was exercised on synthetic inputs and one unrelated 2003 [AS00Q sample](https://github.com/breid-phys/dgsraw/tree/HEAD/testdata). The previous stations and other experiments were known during design.

1. Publish and read back `predictions-018` with the code, input identifiers and these hypotheses. Only then acquire the data. The archive is publicly accessible. There is no independent custodian.
2. Extract frequency, amplitude eligibility and Doppler signs for ordinary F2. The bytes include range fields. Skip their numeric interpretation along with the fitted heights and other scaled quantities. Publish and check every local forecast and abstention under `predictions-018a` before computing any range changes.
3. Reproduce the exact issue record, open the range fields, score both predictions and report any unsupported test. A format mismatch that stops processing must be reported. An amended reader or analysis cannot quietly replace this version.

Credit [Tromsø Geophysical Observatory at UiT](https://site.uit.no/spaceweather/data-and-products/ionospheric-conditions/ionospheric-soundings/) and the pi-tgo contributors. Inputs remain upstream under their providers' terms. Share the derived measurements and calculation. These are ionosonde traces, with no assumed storm status or identified wave.

## Frozen measurements

Use the [SAO-4 reader](../src/closure/sao4.py). Check station and UTC date against each filename. Group 3 provides the time. Group 11 gives frequency in MHz, group 9 positive relative amplitude and group 10 the zero-based Doppler index into group 6. Exclude code 9 and zero or missing shift. For range, use group 7 in km with positive amplitude. Never substitute true heights. Missing groups give empty measurements. Do not infer missing channel values.

Use the [same prediction and scoring code](../src/closure/trace_forecast.py) and [same sign rule](../src/closure/trace_sign.py) as at Millstone Hill. Select the nearest sweep within 180 seconds of each UTC quarter hour, breaking ties earlier. Use at least 20 measured signs spanning 800 kHz. Positive signs centered at lower frequencies than negative ones predict an increase. On exact balance take the opposite of the sign majority. Abstain if still tied. The outcome is the sign of the median of the next-minus-current changes at identical frequencies. Require at least 16 pairs spanning 500 kHz with each range in 100–900 km. Exclude tied or unavailable changes and never cross UTC midnight.

## Two decisions

**Primary, direction transfer.** Across the 475 scheduled within-day intervals require 100 scored cases with at least 24 on each of two days. Predict at least 60% correct, with at least a five percentage point advantage over each of the four original controls. They are the better constant, negative sign vote with half credit on ties, the better of repeating and reversing the preceding same-day direction with half credit on missing or tied history, and the median of six within-day rotations by ±4, ±8, ±12 in matched order.

**Secondary, orientation in time.** For a forecast at time $t$ compare its alignment with the change ending at $t$ and the change beginning at $t$. Keep the original forecast fixed. For both changes use **the same exact frequencies across all three scans**, with the range gates above. Require nonzero medians on both sides of $t$ and keep the whole triple in one UTC day. Predict that forward hits exceed the better of alignment and anti-alignment with the preceding change by at least **five percentage points**. Require 80 usable triples, including 20 on each of two days. See [implementation](../src/closure/trace_time.py).

This second test was designed after the September results. Millstone Hill met its threshold in development with 223/314 forward against 191/314 looking back. Alpena missed at 168/259 against 157/259. Those are development comparisons only. An orientation pass would establish a directional asymmetry on these triples. Dependence, sweep timing and automatic processing would remain potential explanations.

Insufficient support means untested for that question. Do not pool sites, alter time steps or substitute polarizations. The remote timing failure in register 017 stands regardless of either result.
