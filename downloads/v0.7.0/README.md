# Closure 0.7.0 downloads

[Sweep lab online](https://nazeeh111.github.io/Closure/trace.html) · [Field guide](https://github.com/nazeeh111/Closure/blob/v0.7.0/docs/trace-reader.md) · [Source](https://github.com/nazeeh111/Closure/tree/v0.7.0) · [Checksums](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/SHA256SUMS)

Open any of the nine HTML pages locally in a recent browser. At Millstone Hill choose **Weight**, then **Reveal measurement**. Try **Recover gaps** and compare **Cheapest** with **Swap one**. These are hypothetical additions to a real Arctic record. The original test lacks enough observations.

| Download | Contents |
|---|---|
| [Sweep lab](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-sweep.html) | Reveal a real ionosonde forecast or test your own incomplete sweep |
| [The next 15 minutes](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-sweep-study.pdf) | Eight illustrated pages on group-range direction, a remote miss and an Arctic data gap |
| [Tone lab](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-tones.html) | Choose a frequency, reveal the carrier test and see which omission allows a fit |
| [Measurement study](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-uncertainty-study.pdf) | Ten illustrated pages on the receiver measurements, the tests that failed and the next observations |
| [Broadcast clock](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-clock.html) | Recover possible times from a local recording and choose the seconds worth saving |
| [Comparison lab](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-compare.html) | Try a forecast comparison with missing outcomes, uncertain clocks or alternative pair lists |
| [Echo lab](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-echo.html) | Predict an echo, compare Austin, inspect the spectrum and lose a calibration frequency |
| [Echo study](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-echo-study.pdf) | Eight pages on the eclipse measurements, a filter counterexample and sharp phase limits |
| [The 15:27 pulse](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-pulse.html) | Replay 15 amateur receivers and GOES-17 and try 64 transmitter assignments on the globe |
| [Pulse study](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-pulse-study.pdf) | Seven pages on the radio and satellite test, uncertainty in path locations and the latest launch of a wave |
| [Field Lab](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-field-lab.html) | Solve missing timestamps, correct clock drift, test survey bias and compare two radars offline |
| [Receiver study](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-research-note.pdf) | Seven pages on radio measurements and ambiguity |
| [Radar study](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-radar-study.pdf) | Seven pages on matched data, competing explanations and the effect of gaps |
| [CSV tables](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-observations.zip) | 35 tables, column guide and upstream credits |
| [Archive replay](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-observatory.html) | Explore archived measurements, controls and station forecasts |
| [Simulated array](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/Closure-0.7.0-simulated-array.html) | Use a simulated network with a known injected wave |
| [Python wheel](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/closure_ionosphere-0.7.0-py3-none-any.whl) | Install the receiver and coordinator tools |
| [Source archive](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.7.0/closure_ionosphere-0.7.0.tar.gz) | All software, experiment definitions, evidence and tests |

To verify a complete set, save the eighteen files and the checksums together and run `shasum -a 256 -c SHA256SUMS` or `sha256sum -c SHA256SUMS`. To install the wheel, use a new environment with Python 3.11 or later.

```sh
python -m pip install ./closure_ionosphere-0.7.0-py3-none-any.whl
closure signs
closure demo first-run
closure clock --word '011011?0000?00000??001010010100' --minutes 4 --fade 5 --wrong 1
```

The practice sweep suggests 4,550,000 Hz as the next reading. Start a new session with `closure ionogram station.xml --predict before.json`. Check the [source replay](https://github.com/nazeeh111/Closure/blob/v0.7.0/docs/reproduce.md), [measurement catalogue](https://github.com/nazeeh111/Closure/blob/v0.7.0/docs/tables.md) and [station credits](https://github.com/nazeeh111/Closure/blob/v0.7.0/docs/trace-results.md#acknowledgements-and-reuse). The 922 raw source inputs remain with their providers.
