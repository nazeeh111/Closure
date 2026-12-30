# Register 014 · Will a change in spectral shape repeat?

This is a held-out **measurement on previously studied files**. The spectral question uses two other sections of the same characterization signal. Both WAV files were available locally. The [time-code experiment](CLOCK.md), including the [sparse measurements](../docs/one-pulse.md), already analyzed these signals for other purposes. Filename labels, calendar decisions, signal lengths and some marker spectra were known. No independent party concealed the samples. The order here is method, spectral choice, then spectral readback. It is a within-recording replication, with no prospective time-order claim.

## Inputs fixed before the spectral comparison

The [manifest](clock-holdout.json) pins the input WAVs. We use the [Cuong Nguyen archive](https://github.com/hopper19/wwv-experimental-signal-timing/tree/548ed14b873db4721ab1555acc090a88db3a34a6). The 42-second reference matches the published [WWV/H characterization signal](https://doi.org/10.5281/zenodo.5602094). Its two noise passages at 10 and 37 seconds match sample for sample. [NIST describes the schedule](https://www.nist.gov/pml/time-and-frequency-division/time-services/wwvwwvh-scientific-modulation-working-group).

| Key | Radio | UTC on 15 November 2021 | Nominal minute starts in file | Use |
|---|---|---|---:|---|
| iq-open | N6GN, 15 MHz | 19:08 | 10.310 s | Pilot, examined both halves |
| iq-b | W2NAF, 10 MHz | 19:08 | 23.640 s | Main contrast against N6GN |
| iq-a | Local KiwiSDR, 10 MHz | 00:08 | 277.160 s | Separate within-radio comparison |

The minute positions are from the earlier [receiver study](../docs/clock-holdout.md), including the ordinary-minute test for W2NAF. They are approximate reading positions. Two different carrier frequencies and receivers are involved. We cannot use this design to attribute the change to one site, a transmitter, an antenna, a path, polarization, a moving disturbance or the ionosphere alone.

## Measurement and separation

For each copy of the two-second noise segment, locate the template in the first second over 100–900 ms with a search radius of 60 ms. Use the normalized magnitude of complex correlation with the real, mean-subtracted template, band limited to 500–4,500 Hz at the native sample rate. An interior peak must reach 0.08 and at least twice the peak against the same passage in reverse. A maximum at the search boundary fails. Quantize correlations to millionths before testing. Keep the same lag for all later spectral measurements.

Only the first second of each copy supplies the band selection. After posting the choice, take four corresponding 200 ms windows in the second second. The windows start at 100, 300, 500 and 700 ms within each second. The second second gets its own alignment diagnostic and reversal control. Its fitted positions never move the issued spectral windows. All input reads are recorded. Whole-file availability, WAV headers, input digests and prior calendar analysis are outside this separation. The pilot served to check the template, frequency ranges and implementation.

After removing the complex mean and applying a Hann window, measure both signs of baseband frequency in 16 bands. Each contains 50 consecutive bins on the nominal 5 Hz grid, from index 100 through 899. Band 0 starts at 500 Hz, band 15 at 4250 Hz. Divide the observed sum of squared magnitudes by the reference sum in that band. Express as ten times the base-ten logarithm, in decibels, and average the two signs. This equals the decibel value of a geometric mean of amplitude ratios. It avoids assuming which channel convention yields a positive frequency. An ancillary result uses least-squares projection magnitudes.

For each sign and each copy, require the magnitude of the normalized complex inner product with the template in that band to have minimum at least 0.250 and median at least 0.550 over the four windows. Round the four values to thousandths first. Keep a band only when both signs on both copies pass and both copies have a valid template lock. Apply the same rule again on held windows. Loss of a chosen band on the second pass is a miss.

## Primary test

Use W2NAF minus N6GN. Let $A_{r,t,k}$ be one measured decibel value for radio $r$, copy $t$ and band $k$ in a particular window. Define

$$
q_k=(A_{W,2,k}-A_{W,1,k})-(A_{N,2,k}-A_{N,1,k}).
$$

A description $A_{r,t,k}=u_{r,t}+v_{r,k}+w_{t,k}$ permits arbitrary overall gains, arbitrary static colors per receiving chain, and arbitrary band changes common to the two signals. Under this description $q_k-q_l=0$ for any bands $k,l$. The calculation removes fixed band factors and scalar gains at the level of these measured band amplitudes. It cannot remove a changing passband, differential transmitter behavior, interfering signals or a frequency shift across bin boundaries. A constant complex rotation has no effect. A waveform shifted inside a finite taper need not preserve measured magnitude.

Round amplitudes to millidecibels. For every ordered pair of usable bands calculate the four signed values $q_k-q_l$. Choose the pair with the greatest second-smallest value, then the greatest sum, then the lowest ordered indices. The second-smallest is the margin reached by at least three windows. Issue a positive prediction only if this margin reaches **3.000 dB**. No alternative pair may be substituted at scoring.

**Pass** requires an issued pair, both bands still usable, and the same signed contrast reaching **3.000 dB in at least three of the four held windows**. Otherwise the test fails. This is one finite challenge with a chosen effect size. Adjacent windows and opposite sidebands are correlated. They are not independent replications or a basis for a significance level.

## Secondary questions

* Choose two pairs sharing no band, maximizing their weaker margin, then their stronger margin. Break remaining ties by the weaker and stronger pair rankings, respectively. The resilience test requires both signed predictions to pass unchanged. If successful, any one missing band leaves at least one check.
* Repeat selection and scoring within each receiver by using its later-minus-earlier change alone. This is a different model, which assumes no changing band factor at the source. N6GN has already been examined as a pilot.
* Report peak offsets, reversal scores, coverage and the alternative projection statistic for every case. None can rescue the primary result.

For either calculation, waveform sections in the same second of the two copies are compared. The first copy's held section occurs before the second copy's selection section. This procedure does not forecast a future atmospheric event.
