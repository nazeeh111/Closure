# What the measurements need to rule out

A research map for Closure, updated 2 January 2027. The papers and archives below motivate choices in the instrument. They are separate from the results of [Closure’s own tests](results.md).

## A Doppler peak does not identify a moving layer

A time-standard carrier reaches the antenna through ground, reflected and sometimes scattered paths. A moving ionized layer changes the phase of the field, but so can a change in which return dominates. The [Grape data paper](https://doi.org/10.5194/essd-15-1403-2023) describes the citizen network and the single-frequency measurements. The [HamSCI network analysis](https://hamsci.org/publications/2021/hf-doppler-observations-of-traveling-ionospheric-disturbances-in-the-wwv-signal-0) already studies disturbances in WWV Doppler. Closure contributes a test of which combinations survive an explicit error model and a record of failed holdouts. It makes no claim to the first use of amateur stations to observe these waves.

[Chum and Podolská (2018)](https://doi.org/10.1029/2018GL079695) use multiple heights to study three-dimensional propagation. In [Chum et al., posted 24 December 2026](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-7596/), the authors separate the ordinary and extraordinary components by polarization. Their example on 5 June 2026 reports a 1,660 s lag between systems in Czechia and Spain. Multiplying their 8.9° latitude difference by about 111.2 km per degree and dividing by the delay gives roughly 596 m/s **if the wave travels south**. One delay constrains the projection of horizontal slowness on one baseline. It cannot fix both horizontal components. A second nonparallel baseline or another direction measurement is valuable. This example is a calculation from the authors’ published numbers, not a reanalysis of their recordings.

The Chum work is a preprint. Its [linked replication archive](https://doi.org/10.34810/DATA3961) is described as derived Doppler series, scaled ionograms and HF interferometry. Closure has not validated its two-voltage calibration against those measurements. A mathematical plus or minus port needs measured antenna axes, the propagation direction, local magnetic field and leakage checks before a physical mode assignment. A shift between two port signals is a more limited claim than a height difference.

## What an echo separation can test

Multiple reflections and the splitting of ionospheric returns have long been observed. The [ionogram interpretation manual](https://data.ngdc.noaa.gov/instruments/remote-sensing/active/profilers-sounders/ionosonde/documentation/UAG_23A_indexed.pdf) describes the complications in reading the traces. The [Learmonth case](https://www.annalsofgeophysics.eu/index.php/annals/article/view/4457) shows how an antenna problem can corrupt polarization tags and affect automated scaling.

[Joint O/X inversion](https://doi.org/10.3389/fspas.2025.1510602) uses the complementary information in the ordinary and extraordinary modes to reconstruct an electron density profile. [PyRayHF](https://doi.org/10.1029/2026RS008702) compares forward operators and the approximation of converting oblique soundings to vertical ones. These are important steps once a trace can be assigned to a path. The [new continuous Doppler work](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-7596/) also shows why testing a polarization difference could matter for tracking a disturbance.

Our [register 024](ladder.md) addresses an earlier decision. Can the separation between two channel labels on neighboring frequencies predict the same signed difference at a longer delay? Forming a difference removes a delay common to both channels of a gate. Differencing across frequencies removes a constant channel disparity. Allowing a varying disparity restores some competing explanations. The [full response sets](echo-order.md) combine classical partial orders, [violations of a Lipschitz bound](https://madhavjha.com/files/lipschitz-FOCS2011.pdf) and [extension from incomplete observations](https://arxiv.org/abs/1505.00290) to quantify that trade. A successful prediction still needs path and calibration checks before any physical interpretation.

## A test across separated frequencies

The [NIST description](https://www.nist.gov/pml/time-and-frequency-division/time-services/wwvwwvh-scientific-modulation-working-group) and [HamSCI recording instructions](https://hamsci.org/wwv) give the broadcast schedule. The [archived waveform](https://doi.org/10.5281/zenodo.5602094) defines the four audio frequencies in the tone train. The [2026 HamSCI non-refereed workshop contribution](https://www.hamsci.org/publications/2026/study-of-hf-channel-conditions-using-wwv-wwvh-test-modulation-signals) describes a year of channel measurements with the scientific modulation. The [N6GN archive](https://doi.org/10.5281/zenodo.5715673) describes a line-of-sight recording. The two radio frequencies and receiving sites in our comparison are different.

[Recent work on disjoint frequency bands](https://arxiv.org/abs/2602.18086) studies the dependence of two-path delay estimation on gap geometry and the limits of local error analysis in a Wi-Fi setting. It does not test this HF measurement. [Closure's calculation](two-copies.md) asks which additional tone must change under a deterministic error budget after eliminating a fixed frequency response and allowing all delay aliases. The [miss](carrier.md) and [dependence on alignment](path-reader.md) make field calibration especially important.

## Can extra lines identify extra paths?

[The HamSCI eclipse sounder experiment](https://doi.org/10.3389/fspas.2026.1723511) already compared chirp beats and autocorrelation, considered alternative paths and used Austin ionosonde heights. [Earlier work on the recordings](https://hamsci.org/publications/2024/analysis-of-the-hamsci-solar-eclipse-high-frequency-time-difference-of-arrival) describes the envelope and matched-filter approach. Our [comparison](echo-results.md) fixes a prediction on the first noise burst before measuring the later sweeps, and checks how much evidence the data supply for more complicated explanations.

An amplifier driven by two tones can create outer intermodulation products. [Two-tone circuit characterization](https://catalogimages.wiley.com/images/db/pdf/9781394248124.excerpt.pdf#page=23) also discusses asymmetries in those products. The [gain test](gain.md) uses a restricted mathematical model with a common real sinusoidal modulation. Unknown filtering, frequency choices, time-varying components and actual receiver settings all matter. The radio archive cannot localize a nonlinear element.

## Which frequencies deserve a calibration measurement?

[NASA’s work on spurious VLBI calibration signals](https://ntrs.nasa.gov/citations/20240006860) describes tones compromised by interference and phase breaks. Robust selection of experiments also has a long history. [Dette and colleagues](https://arxiv.org/abs/1309.4652) study robust criteria for discriminating regression models, and [work on missing observations](https://www.sciencedirect.com/science/article/pii/S0022519304000293) studies how missing data affect the efficiency of a design.

The [specific design question here](calibration.md) uses nine fixed all-pass responses, unknown affine phase, arbitrary bounded circular error and known missing bins. A weighted triple gives a lower bound on discrimination. An explicit pair of indistinguishable recordings in phase space gives the matching upper bound. The result is scoped to that finite problem. It makes no priority claim about phase closure, clock cancellation or optimal experimental design.

## What could the January 2022 crest be?

The eruption is known in advance. The [US multilayer observations](https://doi.org/10.1029/2023AV000870) and [secondary-wave simulations and comparisons](https://doi.org/10.1029/2023JA031408) motivate more than one explanation. A prescribed circular front, a change in solar illumination and several secondary waves need not predict the same crest. The [HamSCI sunrise comparison](https://hamsci.org/sites/default/files/pages/hamsci_workshop_2025/posters/HamSCI_2025_P05_Griffiths_Sunrise_V1%20-%20HamSCI.pdf) also motivates mode and sidescatter alternatives. We retained the solar and simultaneous predictions and explicitly scored whether each event still lay in the future at issue. We did not use eruption time as proof of a source.

## What counts as independent agreement?

The [2026 global comparison of the May 2024 storm](https://doi.org/10.1029/2026GL123318) uses satellite neutral density and electron content measured along satellite paths. It reports a timing offset between large-scale disturbances sampled in these different quantities. Even on the same storm, time, height, ray geometry and the measured physical quantity matter. We compare local radio and magnetic effects as context. We score arrival only against a target defined before reveal.

The [SuperDARN index methodology](https://doi.org/10.1002/2015JA022168) and [archive](https://doi.org/10.5281/zenodo.22697960) use radar observations with a specific field of view and integration window. A two-hour radar summary cannot certify the minute of an HF crest. Our comparison keeps failed coverage checks, period disagreement and bearing error. The [T-FORS forecasting work](https://esc.pithia.eu/acquisitions/Acquisition_T-FORS_LSTID_Forecasting_TFT/) supplies a different setting for testing propagation-related activity at a second station. Nearest-filled source series prevent interpreting this as a real-time latency test.

## What survives a receiver change?

Time stretch and mixing frequency can both appear as offset in narrowband signals. [Kenney et al. on distributed synchronization](https://doi.org/10.1049/rsn2.12687) provide a broader reference for timing and frequency errors. We use a distinct property of the archive. An offset seen in April predicted the rate of drift of the amplitude lag in May, without identifying the faulty clock. [Modilim and Stubbs, 2026 workshop](https://www.hamsci.org/publications/2026/geographic-correlation-analysis-of-wwv-ionospheric-propagation-phase-stability) describe uncorrelated fading on a roughly 32 km baseline in their measurements. This is a reason to test shared fading directly. It is not a universal distance cutoff.

The [HamSCI physics software](https://github.com/HamSCI/hamsci-physics/tree/e993d3905732b7943a8689e4ec3f8c218e2fee13) includes carrier-phase products referenced to satellite navigation measurements. Where such a reference is present it can add a useful constraint. Closure tests what is left without that reference. In particular the [missing-band result](results.md#a-missing-band) warns against imposing a common dispersive path across several bands. Our [power-only study](spacing.md) asks a smaller question about the distance between peaks and gives up the absolute frequency and sign.

## Which new station should observe?

[Blackburn et al.](https://arxiv.org/abs/1910.02062) derive noise relationships among closure measurements in radio interferometry. Their visibility model and this time-standard network have different observables. The shared lesson is to account for reused noisy links. The rank calculation here applies to the declared receiver and transmitter columns and the retained paths of each epoch.

[Goal-oriented optimal design](https://doi.org/10.1137/21M1466542) targets information about a quantity of interest. [Design under model discrepancy](https://doi.org/10.1016/j.jcp.2025.114469) asks what happens when the forward model itself needs correction. We use those ideas to frame a finite decision. Enumerate the competing whole-cycle counts and bounce choices, carry the old stations’ correlated errors into candidate predictions, and find which actual set of sites separates the hardest different counts. The [mathematical notes](theory.md) give the construction and its limits. The result remains conditional on the supplied propagation models and costs.

## Which conclusions travel across instruments?

[Heard signals can disagree on direction](https://amt.copernicus.org/articles/18/1909/2025/) even when radio and other measurements are associated with the same event. Short baselines, different sampled volumes and the selection of a dominant component can change the estimated bearing. The [SuperDARN study](https://doi.org/10.1002/2015JA022168) reports a preferred equatorward direction and strong seasonal structure. A high raw fraction of similar bearings is therefore hard to interpret. [Register 007](../experiments/RADARS.md) pairs dates from the same observing season and asks whether swapping their labels changes the agreement. The power comparison and the direction comparison have different physical meanings.

## Which transmitter produced the pulse?

[Collins et al.](https://essd.copernicus.org/articles/15/1403/2023/essd-15-1403-2023.html) describe the Grape network and the October 2021 flash. We use that known event to test cross-station timing and signal loss against held radio files and an independent irradiance record. In [register 010](flash.md), the X-ray timing failed the joint threshold. A prompt change in radio propagation could be driven across widely separated paths without a wave traveling horizontally between them.

The [WWV](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv) and [WWVH](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwvh) stations share 10 MHz. Their [seconds markers](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv/wwv-and-wwvh-digital-time-code) differ. A label on a receiver cannot establish which carrier produced the largest change. The [spherical calculation](rings.md) therefore enumerates the transmitter assignments and asks which ones could change the physical interpretation. Marker reception alone cannot tie one of those carriers to a Doppler peak.

## Data reuse

Each study retains input identifiers and the exact scoring code. See [source attributions and radar acknowledgments](../NOTICE.md), [reproduction](reproduce.md) and the [issue tags](https://github.com/nazeeh111/Closure/tags).

## Repeated noise and calibration

[NIST and HamSCI](https://www.nist.gov/pml/time-and-frequency-division/time-services/wwvwwvh-scientific-modulation-working-group) describe the characterization broadcasts. [Collins and collaborators](https://doi.org/10.5281/zenodo.5602094) provide the reference signal design. [Nguyen’s timing study](https://hamsci.org/publications/2022/an-algorithm-for-determining-the-timing-of-components-within-the-hamsci-wwv) and [public recording repository](https://github.com/hopper19/wwv-experimental-signal-timing/tree/548ed14b873db4721ab1555acc090a88db3a34a6) precede this analysis. [Weitzen, Frechette and Lebsack](https://hamsci.org/publications/2026/study-of-hf-channel-conditions-using-wwv-wwvh-test-modulation-signals) report multipath and Doppler profiles at the 2026 HamSCI workshop. These are important precedents for measuring propagation with this signal.

Closure’s [paired measurement](shape-method.md) uses crossed products of signed-band responses and asks how far they are from a model with arbitrary gain and delay. An independent checker encloses the entire continuous delay search. The [published prediction](shape.md) tests identity on different noise samples within a single recorded pair. These results do not establish priority or an independently calibrated propagation change.
