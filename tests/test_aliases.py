import numpy as np
import pytest

from closure.aliases import design


def request():
    return {
        "beacon": "WWV",
        "period_s": 3360,
        "speed_m_s": [80, 1200],
        "fractions": [0.5, 0.25, 0.75],
        "observations": [
            {"grid": s, "delay_s": v * 60, "sigma_s": 120}
            for s, v in zip(["EN91fh", "FN21ei", "EM73sj"], [-1.89, -11.59, 27.39], strict=True)
        ],
        "candidates": {
            "copy": {"grid": "EN91fh", "sigma_s": 120},
            "novel": {"grid": "EN34", "sigma_s": 120},
        },
    }


def test_all_aliases_reproduce_actual_phases_and_new_site_distinguishes():
    obj = request()
    a = design(obj)
    assert len(a["worlds"]) >= 4
    assert all(w["error_s"] < 1e-7 for w in a["worlds"])
    assert a["recommendation"] == "novel"
    assert a["ranking"][-1]["score"] < 1e-15
    for v in a["ranking"]:
        for w, r in zip(a["worlds"], v["by_world"], strict=True):
            d = np.array([a["delay_s"] for a in obj["observations"]])
            d[1:] += np.array(w["winding"]) * obj["period_s"]
            error = (r["weights"] @ d - r["delay_s"]) / obj["period_s"]
            assert error == pytest.approx(round(error))


def test_no_unavailable_action():
    obj = request()
    obj["candidates"]["novel"]["availability"] = 0
    assert design(obj)["recommendation"] is None


def test_wrapped_minimum_and_shared_covariance():
    import itertools

    from closure.aliases import joint_design

    obj = request()
    obj["candidates"] = {
        "a": {"grid": "EN52", "sigma_s": 120},
        "b": {"grid": "EN34", "sigma_s": 100},
    }
    full = design(obj)
    recommendations = joint_design(obj, max_sites=2)
    assert recommendations[0]["score"] == pytest.approx(full["ranking"][0]["score"])
    assert (
        recommendations[1]["worst_alias_sigma"] >= recommendations[0]["worst_alias_sigma"] - 1.0e-8
    )
    # Separate direct search includes four entire phase turns on either side.
    scores = []
    for i, j in itertools.permutations(range(len(full["worlds"])), 2):
        if full["worlds"][i]["winding"] == full["worlds"][j]["winding"]:
            continue
        q = full["ranking"]
        d = np.array([r["by_world"][i]["delay_s"] - r["by_world"][j]["delay_s"] for r in q])
        b = np.array([r["by_world"][i]["weights"] for r in q])
        cov = (b @ b.T) * 120**2 + np.diag(
            [obj["candidates"][r["candidate"]]["sigma_s"] ** 2 for r in q]
        )
        h = np.linalg.inv(cov)
        for k in itertools.product(range(-4, 5), repeat=2):
            delta = d + obj["period_s"] * np.array(k)
            scores.append(delta @ h @ delta)
    assert recommendations[1]["worst_alias_sigma"] == pytest.approx(np.sqrt(min(scores)))
