# Software and data

Closure is licensed under GPL-3.0-or-later, without warranty. [QuartzLab v0.1.0](https://github.com/nazeeh111/QuartzLab/tree/v0.1.0) provides the SigMF reader and spectral metrology under GPL-3.0-or-later. NumPy, h5py and ReportLab are separate dependencies. The GPL text is retained from QuartzLab.

The repository includes new code, study specifications, summary measurements and predictions. It does not redistribute the input archives. Scientific data and third-party software retain their own terms. The [manifest](experiments/sources.json) identifies each upstream file by repository, revision, path, byte count and Git blob ID.

- The [HamSCI Grape analysis demonstration](https://github.com/HamSCI/grape_analysis_demo/tree/9fccf34e76ebc1dea72dcf0b26b7c2fe6aaf0041) supplies the Grape daily files. Credit Kristina Collins and the Grape and Personal Space Weather Station volunteers, including nodes 1, 2, 3, 4, 7, 8, 14, 15, 22, 24, 30 and 35. See the [instrument data paper](https://doi.org/10.5194/essd-15-1403-2023).
- Robert Mattaliano and Gwyn Griffiths provide the [four-station PSWS Digital RF analysis](https://github.com/N6RFM/psws-drf-tid-tools/tree/50be685413ba2d4d88272e2ce8fb9163533b3cb6) and derived station traces. The upstream project uses the MIT license. Its demonstration uses manual or algorithmic track selection that can differ between products.
- Credit [HamSCI Digital RF Plot](https://github.com/HamSCI/HamSCI_DRF_Plot/tree/39f1fe733f0c5327c5d260680f7445c46582596c), W2NAF, N8GA, G4HZX and the Grape and WSPRDaemon teams for the mixed receiver files. [HamSCI mag_lab](https://github.com/HamSCI/mag_lab) supplies the independent W2NAF magnetometer record.
- Rebecca Potter, Gwyn Griffiths and Nathaniel Frissell provide the [Gannon storm materials](https://doi.org/10.5281/zenodo.20466479). The specific tables used here are pinned to a public [repository revision](https://github.com/HamSCI/ke2ebi_hf_doppler_undergrad_thesis/tree/b46789ab1d32159ad7c43dd82a3f6ecbe69a9a85). Credit WDC for Geomagnetism, Kyoto and NASA OMNI for SYM-H.
- Konstantinos Themelis and collaborators provide the [T-FORS research data](https://github.com/themelis/LSTIDs_forecasting/tree/72eb719ffc6449a7682d4c30ab261606ca3863dd). Credit the Digisonde operators, HF Interferometry and DLR GNSS activity providers. See [forecasting system metadata](https://esc.pithia.eu/acquisitions/Acquisition_T-FORS_LSTID_Forecasting_TFT/).
- Thanks to NIST WWV and NRC CHU. Closure is independent of these agencies and HamSCI. No endorsement is implied.

## Eclipse sounder

The [HamSCI HF-TDOA release](https://doi.org/10.5281/zenodo.17326808) by Stephen A. Cerwin and colleagues provides the April 2024 eclipse sounder data, technical reference waveforms and the AU930 Austin ionosonde table. Credit the transmitting station WA5FRF and the AB5YO, N5DUP and N6RFM receiving stations. The [published article](https://doi.org/10.3389/fspas.2026.1723511) presents the original experiment and physical models. The [specific repository version](https://github.com/HamSCI/HF-TDOA-Frontiers-2025/tree/9466da06373a72e7c431eecc7589f47f90f875a8) supplies a [GPL v3 licence](https://github.com/HamSCI/HF-TDOA-Frontiers-2025/blob/9466da06373a72e7c431eecc7589f47f90f875a8/LICENSE). The [manifest](experiments/echo.json) pins individual files. Closure generates its own prefix predictions, delay measurements and competing geometries. The raw audio stays with the provider.

## Receiver time code

Credit Michael James Hauan, AC0G-B4 and [HamSCI hf-timestd](https://github.com/HamSCI/hf-timestd/tree/2d2f768678ba5921c2562eeb897fb264b1b4db4b) for the three real September 2026 envelope examples and their published descriptions. The [input manifest](experiments/clock.json) identifies the public test data. The 20 ms tone magnitudes and time symbols in Closure are derived measurements. Original audio and receiver metadata stay with the project. WWV and WWVH use the [NIST broadcast format](https://www.nist.gov/pml/time-and-frequency-division/time-distribution/radio-station-wwv/wwv-and-wwvh-digital-time-code).

MIT License

Copyright (c) 2025 Michael James Hauan

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Additional time-code recordings

The [separate catalogue](experiments/clock-holdout.json) pins the WAV inputs by blob ID. Credit [KE7KUS](https://github.com/KE7KUS/WWV-Decoder/tree/dfb323d11ae6f6861b6fdefd19ac0b137cf0bb10), [synandro](https://github.com/synandro/wwv-decoder/tree/264826c084c0d9d2c2c62b47daa3e601b1cb609d) and [Cuong Nguyen](https://github.com/hopper19/wwv-experimental-signal-timing/tree/548ed14b873db4721ab1555acc090a88db3a34a6) for the source repositories. The N6GN development example is described in the [KiwiSDR archive](https://zenodo.org/records/5715673). Retain the providers’ licensing terms. Closure distributes its own estimates, metadata references and code. No WAV files from these collections are bundled.

## Radio and satellite observations

Credit Shibaji Chakraborty and the [Geomagnetic Crochet archive](https://github.com/shibaji7/magnetic_crochet/tree/299dea80156f5c20c9a489dfd0c7603ed5683c2b), the [HamSCI Grape network](https://hamsci.org/GRAPE-science), participating stations and NOAA NCEI for [GOES-17 EXIS X-ray fluxes](https://www.ncei.noaa.gov/products/goes-r-extreme-ultraviolet-xray-irradiance). The [separate manifest](experiments/flash.json) specifies the versions. Closure reduces the 28 October 2021 radio records to UTC minutes and retains quality-screened satellite values. The 29 October satellite file is a format check only. We do not republish the source station headers. See the [upstream MIT license](experiments/crochet-LICENSE.txt).

## Tokyo receiver

Kenji Rikitake, JJ1BDX, released the [Tokyo Grape 1 measurement tables](https://github.com/jj1bdx/hamsci-202112-freqdata/tree/5c9d5be72f7a0df2a1b4e65dfe0a6d04396529a5) under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Closure uses the published level and frequency measurements for the December 2021 HamSCI campaign. See the [input manifest](experiments/tokyo.json) and [original recording metadata](https://doi.org/10.5281/zenodo.5774479).

## Radar data

The [seventh register](experiments/RADARS.md) and [Oregon replication](experiments/CALENDAR.md) also use the ground-scatter spectra and strongest reported wave parameters from ten winters. Closure selects four daily slots, retains exclusions, rounds numeric fields, and calculates conditional pair comparisons. The radar tables and derived radar measurements retain the upstream [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license. Credit Nathaniel A. Frissell, *SuperDARN MSTID Index, North American sector, 2010–2022*, [v1.0.0](https://doi.org/10.5281/zenodo.22697960).

The independent comparisons use N. A. Frissell’s [SuperDARN MSTID index, v1.0.0](https://doi.org/10.5281/zenodo.22697960), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), calculated using [DARNtids](https://github.com/w2naf-academia/DARNtids) and defined in [Frissell et al. (2016)](https://doi.org/10.1002/2015JA022168). Closure computes within-winter percentiles and comparisons to its own HF estimates. The following acknowledgment comes from the [data provider](https://github.com/w2naf-academia/superdarn-mstid-index-na-2010-2022/blob/43ed1b644284d5ce48ec359b79d3d61e4c173724/README.md).

> The authors acknowledge the use of SuperDARN data. SuperDARN is a collection of radars funded by
> national scientific funding agencies of Australia, Canada, China, France, Italy, Japan, Norway,
> South Africa, United Kingdom, and the United States of America. The Blackstone, Fort Hays East,
> Fort Hays West, Goose Bay, and Kapuskasing radars are maintained and operated by Virginia Tech
> with support from NSF under AGS-2426200. The Christmas Valley East and Christmas Valley West
> radars are maintained and operated by Dartmouth College with support from NSF under AGS-2426199.
> The Prince George and Saskatoon radars are maintained and operated by SuperDARN Canada. SuperDARN
> Canada operations are supported by funding from the Canada Foundation for Innovation (CFI), the
> Canadian Space Agency's (CSA) Geospace Observatory (GO) Canada program, and Innovation
> Saskatchewan. The Wallops Island radar is maintained and operated by JHU Applied Physics
> Laboratory with support from NSF under AGS-2426201.

## Report font

The unmodified [Geist variable font](https://github.com/google/fonts/tree/0d11d80dc5c949c0c8e6157fd18d79d6f786c334/ofl/geist) © 2024 The Geist Project Authors is distributed under the [SIL Open Font License 1.1](src/closure/view/OFL.txt). The same license is embedded in offline reports.

## Field lab

Cartography is simplified and quantized from [Natural Earth at 1:50 million](https://github.com/nvkelso/natural-earth-vector/tree/ca96624a56bd078437bca8184e78163e5039ad19/geojson), [public domain](https://www.naturalearthdata.com/about/terms-of-use/). The map uses land, lakes, country boundaries and selected subdivision boundaries. It is for orientation only. The light estimate uses [NOAA's solar equations](https://www.gml.noaa.gov/grad/solcalc/solareqns.PDF). The display contains derived ten-second medians, windowed spectra and short normalized amplitude envelopes. Source recordings stay with the providers above. See the [additional station manifest](experiments/neighbors.json).

## Scranton and independent soundings

The [HamSCI low-cost ionosonde project](https://github.com/HamSCI/hamsci_ionosonde/tree/f522da801f468718447d0d2e17d73c7445779013) by Gerard Piccini and colleagues supplies the public Scranton measurements and links the independent Digisonde profiles used in [register 012](experiments/ION.md). Credit the Scranton team, Millstone Hill, Alpena and the Lowell GIRO Data Center. This work uses the USSF SSC NEXION Digisonde network at Alpena. The [NEXION acknowledgment](https://giro.uml.edu/didbase/acknowledgements.html) credits program manager Annette Parsons. See [Reinisch and Galkin (2011)](https://doi.org/10.5047/eps.2011.03.001) and the [persistent GIRO identifier](http://spase.info/SMWG/Observatory/GIRO).

The [input manifest](experiments/ion.json) identifies the original products for noncommercial research. Closure publishes predictions and derived comparisons. It does not redistribute the source records or individual GIRO target readings. Under [LGDC's terms](https://giro.uml.edu/didbase/RulesOfTheRoad.html), GIRO observations retain CC BY-NC-SA 4.0 conditions, with limits on sharing the underlying data and requests for provider participation in any resulting scientific publication. The software license does not replace these terms.

## Comparison lab

The offline comparison lab includes unmodified IBM Plex Sans and IBM Plex Mono by IBM Corp., copyright 2017. The [upstream fonts](https://github.com/IBM/plex/tree/63f350c122ddcf6d36be39d1a363bb623e45533a) and [SIL Open Font License 1.1](src/closure/compareview/OFL.txt) are included in the source tree and in the standalone page. The four examples adapt the credited W2NAF, Austin and SuperDARN results above. The Oregon table is adapted from Frissell's CC BY 4.0 data. Matching, rounding and analysis choices are documented in the comparison guide. No Scranton reference observations are bundled in these examples.

## Amateur path maps and fitted oscillations

We thank William Engelke, AB4EJ, HamSCI, the Reverse Beacon Network, WSPRNet, PSKReporter and the contributing operators. The [four source maps](experiments/spots.json) remain in [HamSCI's example repository](https://github.com/HamSCI/spot_curve_analysis/tree/11e5d6b2db7a877220cd4d6483934e59db0745fa). Closure supplies grouped counts and derived comparisons. The four-winter signs use [Diego Sanchez's fitted-amplitude archive](https://github.com/kd2rlm/lstid_hamSpots_driverSearch/tree/c84a641dacca55094806ad2b367f4b8eee4d4cd0), © 2024 Diego Sanchez, [MIT license](https://github.com/kd2rlm/lstid_hamSpots_driverSearch/blob/c84a641dacca55094806ad2b367f4b8eee4d4cd0/LICENSE). Original fit files remain upstream. We acknowledge the [SuperDARN contributors](#radar-data) for the paired measurements. Eligibility, sign reductions and additional tests are Closure's.

## WSPR spots

Credit the operators, WSPRNet and [jnthek's WSPR analysis archive](https://github.com/jnthek/wspr-analysis/tree/69b326a5506dcff0c462e75aba1689b249e5be7c) for [the source file](experiments/burst.json). Original reports remain upstream. Closure's masked predictions and aggregated evaluations omit callsigns and station positions. See [WSPR Live](https://wspr.live/) for context on unverified volunteer reports.

## Paired Digisonde returns

The [LabeledIonoTracks collection](https://github.com/berng/LabeledIonoTracks/tree/ea0707bdbd4920710b852e56c815af7786c7c99b) was prepared by O. I. Berngardt and S. N. Ponomarchuk. Credit the Lowell GIRO Data Center, Reinisch and Galkin [2011](https://doi.org/10.5047/eps.2011.03.001) and the contributing observatories. See [full acknowledgments](experiments/LADDER-CREDITS.md), [data rules](https://giro.uml.edu/didbase/RulesOfTheRoad.html) and the [file manifest](experiments/ladder.json). The original GIRO data and modifications to them retain CC BY-NC-SA 4.0 terms. The original files are not included. The software license covers the Closure code.
