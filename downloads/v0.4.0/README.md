# Closure 0.4.0 downloads

[Echo lab online](https://nazeeh111.github.io/Closure/echo.html) · [Pulse online](https://nazeeh111.github.io/Closure/pulse.html) · [Field Lab online](https://nazeeh111.github.io/Closure/lab.html) · [GitHub release](https://github.com/nazeeh111/Closure/releases/tag/v0.4.0) · [Source at v0.4.0](https://github.com/nazeeh111/Closure/tree/v0.4.0) · [Checksums](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/SHA256SUMS)

Open any of the five HTML files locally in a recent browser. They run without a server. Try the [eclipse exercise](https://github.com/nazeeh111/Closure/blob/v0.4.0/docs/echo-workshop.md), [two-channel calibration](https://github.com/nazeeh111/Closure/blob/v0.4.0/docs/calibration-bench.md) or [field workshop](https://github.com/nazeeh111/Closure/blob/v0.4.0/docs/workshop.md) alone or with a club.

| Download | Contents |
|---|---|
| [Echo lab](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-echo.html) | Predict an echo, compare Austin, inspect the spectrum and lose a calibration frequency |
| [Echo study](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-echo-study.pdf) | Eight pages on the eclipse measurements, a filter counterexample and sharp phase limits |
| [The 15:27 pulse](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-pulse.html) | Replay 15 amateur receivers and GOES-17 and try 64 transmitter assignments on the globe |
| [Pulse study](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-pulse-study.pdf) | Seven pages on the radio and satellite test, uncertainty in path locations and the latest launch of a wave |
| [Field Lab](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-field-lab.html) | Solve missing timestamps, correct clock drift, test survey bias and compare two radars offline |
| [Receiver study](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-research-note.pdf) | Seven pages on radio measurements and ambiguity |
| [Radar study](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-radar-study.pdf) | Seven pages on matched data, competing explanations and the effect of gaps |
| [CSV tables](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-observations.zip) | 19 tables, column guide and upstream credits |
| [Archive replay](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-observatory.html) | Explore archived measurements, controls and station forecasts |
| [Simulated array](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/Closure-0.4.0-simulated-array.html) | Use a simulated network with a known injected wave |
| [Python wheel](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/closure_ionosphere-0.4.0-py3-none-any.whl) | Install the receiver and coordinator tools |
| [Source archive](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.4.0/closure_ionosphere-0.4.0.tar.gz) | All software, experiment definitions, evidence and tests |

To verify a complete set, save the twelve files and the checksums together and run `shasum -a 256 -c SHA256SUMS` or `sha256sum -c SHA256SUMS`. To install the wheel, use a new environment with Python 3.11 or later.

```sh
python -m pip install ./closure_ionosphere-0.4.0-py3-none-any.whl
closure demo first-run
```

Open `first-run/report.html` to explore a simulated wave. Run `closure echo-calibrate` for the six recommended frequencies. From the extracted source directory, `python -I -S experiments/phase_certificate.py` checks the sharp design limits without additional packages. Installation downloads NumPy and the checksum-pinned QuartzLab 0.1.0 wheel. The source distribution includes the [reproduction guide](https://github.com/nazeeh111/Closure/blob/v0.4.0/docs/reproduce.md). It identifies 378 original files. Source recordings stay with the [data providers](https://github.com/nazeeh111/Closure/blob/v0.4.0/NOTICE.md).
