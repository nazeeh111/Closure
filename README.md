# Closure

Closure is a receive-only network experiment for ionospheric Doppler sounding, built on [QuartzLab](https://github.com/nazeeh111/QuartzLab).

Read the [measured results and failed forecasts](docs/results.md). The first register records the [experiment protocol](experiments/PROTOCOL.md), [predictions](evidence/forecast.json) and [source file identifiers](experiments/sources.json) before station reveal. The records are historical. The [second register](experiments/EXTERNAL.md) records the independent radar and cross-station tests.

Use Python 3.12, NumPy 2.3.5, h5py 3.16.0 and the [QuartzLab 0.1.0 wheel](https://github.com/nazeeh111/QuartzLab/releases/download/v0.1.0/quartzlab-0.1.0-py3-none-any.whl). From this directory run the issue phase.

```sh
export PYTHONPATH=src
python -m experiments.data train
python -m experiments.data transfer
python -m experiments.forecast work/my-forecast.json
```

Public data remain at their sources. See [credits](NOTICE.md) and [GPL-3.0-or-later](LICENSE).

A separate [half-hourly arrival protocol](experiments/PULSES.md) covers every held Grape path. Its [predictions](evidence/pulses.json) and the primary forecast are bound by the [commitment](evidence/commitment.sha256).
