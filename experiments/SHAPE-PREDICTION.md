# Prediction 014a · Two different radio responses

At 19:08 UTC on 15 November 2021, WWV played the same noise twice, 27 seconds apart. W2NAF recorded at 10 MHz and N6GN at 15 MHz. In the first second of each copy we measured a different relationship between their spectra. How well can those relationships identify the second seconds?

[Decision rule](SHAPE.md) · [Measurements used for selection](../evidence/shape-issue.json) · [Original abstention](../evidence/repeat-issue.json)

**Prediction.** In both cases the second second will match the first second of its own copy by a margin of at least 0.10, even when the competing copy is allowed any gain, phase and linear delay. Both correct scores must reach 0.60, while the two held responses must score at most 0.80 against each other. Template checks must pass. Higher means more alike, with a maximum of one.

The two first-second responses scored **0.521** against one another. Correcting the carrier and retaining phase made this test possible. The uncorrected protocol remains a miss. The nominal offsets here are in the recorded I/Q coordinates. Positive and negative signs indicate opposite sides of the carrier.

| Separate test | Three band centers, Hz | Smallest absolute phase departure in selection | Held requirement |
|---|---|---:|---:|
| First | −1850, +1150, +4150 | 172.879° | Over 80° |
| Disjoint backup | +3450, +3850, +4250 | 159.396° | Over 80° |

Both triples must also pass the amplitude gates. We chose them from 270 eligible triples. This second test cannot rescue a failed primary result.

The waveform files are public. Earlier work already established approximate minute positions. All first-second spectra were available and the N6GN file served as a pilot. This is an internal test on separate signal intervals. It cannot establish the origin of an effect or predict a future storm.
