# Closure

**Can a group of imperfect radios tell a moving ionosphere from a drifting clock?**

Closure is an open-source, receive-only high-frequency (HF) radio observatory. It turns recordings into time-stamped measurements, finds combinations that cancel receiver and transmitter errors, and reports when the network cannot separate the sky from the hardware. It looks for traveling ionospheric disturbances (TIDs), waves in the density of free electrons above Earth. It builds on [QuartzLab](https://github.com/nazeeh111/QuartzLab) and uses public HamSCI observations.

[Explore the real recordings](https://nazeeh111.github.io/Closure/) · [Try the synthetic network](https://nazeeh111.github.io/Closure/array.html) · [Research note (PDF)](output/pdf/closure-research-note.pdf) · [All results](docs/results.md) · [Download Closure 0.1.0](downloads/v0.1.0/)

[![Measured relative lag on May 10 and 11 follows the transferred clock model. Coverage falls from 41 to 15 of 48 half-hours.](docs/timing.svg)](https://nazeeh111.github.io/Closure/#clock)

## Can two radios recover a lost timestamp?

In the [sixth prediction register](https://github.com/nazeeh111/Closure/tree/predictions-006), two Dutch receivers matched the right quarter hour 46 times out of 96, including 23 in a row. A second pair in Ohio got 23 out of 96 all day. Neither pair improved on the midpoint for predicting a later peak. [Inspect the held receivers, timing and daylight checks](docs/neighbors.md).

## Try the measurement

Open the replay, select **May 11**, and move the time slider. The model continues across the day. Blue points disappear when the receivers no longer support a timing estimate. Switch to **Station holdouts**, compare the prediction with the issue time and reveal the measurement. Under **Wave geometry**, change the wave model and watch which directions could have produced the same three phases.

The most convincing result so far is a **relative clock correction**. Two overlapping 10 MHz streams exhibited a lag change of about 12 seconds per day. On May 10 and 11, 2024, 681 of 789 eligible minutes with split carrier peaks still yielded a confirmed differential beat near the predicted offset. Only one matched minute in the shifted control did.

The [peak-spacing replay](https://nazeeh111.github.io/Closure/#spacing) tests a measurement that needs only signal power. On all six site–frequency combinations with enough two-peak spectra, power oscillations recovered the frequency spacing more often than both controls. Only 1,170 of 11,442 candidates had a qualifying comparison. Just one combination passed a short persistence test. [Inspect the results, rival explanations and replication target](docs/spacing.md).

The station forecasts failed an important test. Across 176 future windows, 28 of 81 alerts timed a peak within five minutes, compared with 31 for a fixed midpoint on those alerts. **Closure is a research instrument.** The archive tests do not establish a TID warning service or a new atmospheric discovery. No new receiver network was installed.

## Run a five-station experiment

Use Python 3.11 or newer. Installation fetches NumPy and a checksum-pinned QuartzLab wheel. Replay needs no account, receiver, cloud service or GPU.

```sh
git clone https://github.com/nazeeh111/Closure.git
cd Closure
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
closure demo first-run
```

Open `first-run/report.html` in your browser. The simulated wave has a **48 min** period, **450 m/s** apparent phase speed and **165°** travel bearing. The records include oscillator wander, lost packets and competing lines. The JSON report gives the rank, alternatives, late-window residuals and follow-up observations.

```sh
closure check examples/array.json
closure design examples/phase.json --sites 3 --out suggestions.json
python -m experiments.data train
closure node examples/grape.json N0000007 --timing-s 2 \
  --grape work/data/2022-01-15T000000Z_N0000007_G1_EN91fh_FRQ_WWV10.csv.bz2 \
  --out station.ndjson
closure collect examples/grape.json local.sqlite station.ndjson
closure solve examples/grape.json local.sqlite --html station.html
```

If large public GitHub downloads are unavailable over the default transport, see the [alternate command](docs/reproduce.md#run-the-studies). The one-beacon example should say **no independent contrasts**. Its unknown receiver clock can absorb every observed frequency. Add simultaneous paths before interpreting a direction. The two-second time bound is an example input for this replay, not a timing certification of the original node.

## What is in the repository?

| If you want to… | Start here |
|---|---|
| Inspect the historical forecasts before reveal | [First register](https://github.com/nazeeh111/Closure/tree/predictions-001), [independent validation](https://github.com/nazeeh111/Closure/tree/predictions-002), [missing band](https://github.com/nazeeh111/Closure/tree/predictions-003) and [power-only spacing](https://github.com/nazeeh111/Closure/tree/predictions-004) |
| Audit all misses, controls and gaps | [Results](docs/results.md), [per-window evidence](evidence/) and [experiment protocols](experiments/) |
| Test a prediction on fresh recordings | [Open February 2027 replication](experiments/REPLICATION.md) and [fixed predictions](evidence/future.json) |
| Practice a forecast without a radio | [A two-batch rehearsal](docs/practice.md) |
| Process your own recording | [Observe, collect and score](docs/field.md) |
| Test a competing physical explanation | [Mathematical foundations](docs/theory.md) and [phase design example](examples/phase.json) |
| Check a polarization split | [Calibration and uncertainty](docs/polarization.md) and [recorded-envelope tests](evidence/polarimeter.json) |
| Study the underlying research | [Source papers and open questions](docs/literature.md) |
| Work in a spreadsheet | [CSV tables and column guide](docs/tables.md) |
| Separate spectral interference from clock effects | [Follow-up using phase controls](experiments/PHASE_CONTROL.md) |
| Recompute the archive studies | [Reproduction guide](docs/reproduce.md) |
| Build on the work | [Contributing](CONTRIBUTING.md), [citation](CITATION.cff) and [data credits](NOTICE.md) |

Closure is independent of HamSCI, NIST, NRC and SuperDARN. Its [GPL-3.0-or-later license](LICENSE) covers the software. Public input recordings retain their own licenses. The repository supplies file identifiers and downloaders, without republishing the input archives.
