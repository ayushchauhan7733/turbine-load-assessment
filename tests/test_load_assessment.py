import math

import pytest

from load_assessment import check_extremes, check_fatigue, check_turbulence, load_design, read_csv, weibull_shares

DESIGN = {"Tower": {"extreme": 1000.0, "fatigue": 100.0, "slope": 4.0}}


def test_safety_factor_can_change_which_case_governs():
    loads = [dict(component="Tower", load_case="normal", load=700, safety_factor=1.35),
             dict(component="Tower", load_case="fault", load=-800, safety_factor=1.1)]
    r = check_extremes(loads, DESIGN)["Tower"]
    assert r["case"] == "normal" and r["use"] == pytest.approx(0.945)


def test_lifetime_load_by_hand():
    speeds = [5, 15]
    loads = [dict(component="Tower", wind_speed=v, equivalent_load=x) for v, x in zip(speeds, (50, 120))]
    a, b = weibull_shares(speeds, 8, 2)
    r = check_fatigue(loads, DESIGN, 8, 2)["Tower"]
    assert r["load"] == pytest.approx((a * 50**4 + b * 120**4) ** 0.25)
    assert r["life"] == pytest.approx(20 / (r["load"] / 100) ** 4)


def test_bins_cover_the_right_share_of_the_year():
    # Bins centred on 1, 3, 5 ... 59 run from 0 to 60 m/s, which is the whole year
    assert sum(weibull_shares(list(range(1, 60, 2)), 8, 2)) == pytest.approx(1)


def test_turbulence_limit():
    # Class B at 15 m/s: 0.14 x (0.75 + 5.6 / 15)
    limit = 0.14 * (0.75 + 5.6 / 15)
    r = check_turbulence([dict(wind_speed=15, turbulence_intensity=limit + 0.001)], "B")[0]
    assert r["allowed"] == pytest.approx(limit) and not r["ok"]


def test_example_finds_the_tower():
    design = load_design("examples/design_loads.csv")
    r = check_fatigue(read_csv("examples/fatigue_loads.csv"), design, 7.6, 1.9)
    assert set(r) == set(design) and all(math.isfinite(x["life"]) for x in r.values())
