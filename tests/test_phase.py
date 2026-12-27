import numpy as np

from closure.geometry import BEACONS, Site, slowness
from closure.phase import array_window
from experiments.external import hourly


def test_phase_and_aliases():
    sites = [Site.grid(g) for g in ("EN91fh", "FN21ei", "EM73sj")]
    tx = BEACONS["WWV"]
    points = [tx.at(s) for s in sites]
    o = Site.from_unit(sum(q.unit for q in points))
    t = np.arange(120) + 0.5
    x = np.array(
        [
            np.cos((t - (o.xy(q) @ slowness(140, 80)) / 60) * 2 * np.pi / 30) + 0.01 * t
            for q in points
        ]
    )
    x[0, 4:9] = np.nan
    r = array_window(x, sites, tx)
    assert r["period_min"] == 30
    assert r["models"][0]["coherence"] > 0.99999
    assert r["models"][0]["rival_coherence"] > 0.95
    assert array_window(x[:2], sites[:2], tx)["status"] == "no 2-D aperture"
    x[1, :100] = np.nan
    assert array_window(x, sites, tx)["status"] == "insufficient support"


def test_nonoverlap():
    x = np.full(288, np.nan)
    x[12:] = 100
    assert hourly(x, 0, 12) is None
    assert hourly(x, 13, 25)
