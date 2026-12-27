# Closure 0.1.0 downloads

[Use the observatory online](https://nazeeh111.github.io/Closure/) or download an HTML file below and open it locally. All seven files are in this repository. The [release](https://github.com/nazeeh111/Closure/releases/tag/v0.1.0) links to this set. No input archive or private recording is bundled.

| Download | Contents |
|---|---|
| [Offline observatory](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.1.0/Closure-0.1.0-observatory.html) | Archived measurements, forecasts, competing directions and peak spacing |
| [Research note](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.1.0/Closure-0.1.0-research-note.pdf) | Seven pages of methods, original figures and limits |
| [Tables for spreadsheets](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.1.0/Closure-0.1.0-observations.zip) | Five CSVs plus definitions and data credits |
| [Simulated network](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.1.0/Closure-0.1.0-simulated-array.html) | Explore an injected wave with known direction and speed |
| [Python wheel](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.1.0/closure_ionosphere-0.1.0-py3-none-any.whl) | Install the receiver and coordinator tools |
| [Source distribution](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.1.0/closure_ionosphere-0.1.0.tar.gz) | All scientific code, tests, experiment definitions and evidence |
| [SHA-256 checksums](https://github.com/nazeeh111/Closure/raw/refs/heads/main/downloads/v0.1.0/SHA256SUMS) | Compare the bytes of each downloaded file |

The wheel requires Python 3.11 or later. In a new virtual environment, run

```sh
python -m pip install ./closure_ionosphere-0.1.0-py3-none-any.whl
closure demo first-run
```

It installs NumPy and a pinned QuartzLab wheel. Open `first-run/report.html` to check the synthetic 48-minute signal. For the real archive experiments, unpack the source distribution and follow the [reproduction guide](../../docs/reproduce.md). For interpretation see the [table guide](../../docs/tables.md) and [research results](../../docs/results.md).

Use `shasum -a 256 -c SHA256SUMS` or `sha256sum -c SHA256SUMS` in a directory with all six artifacts and the checksums file. The build input is [source tag v0.1.0](https://github.com/nazeeh111/Closure/tree/v0.1.0). The wheel was built from the source distribution. The released recordings viewer, simulated viewer and PDF match the files under `docs` and `output/pdf` at that tag.
