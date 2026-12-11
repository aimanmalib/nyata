"""Kit rules KT-01..KT-05: yield, load energy, the usage promise, start-up surge, the headline."""

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from rule_bounds import BOUNDS, without

from nyata.rules import kit as kit_rules
from nyata.rules.common import Facts
from nyata.rules.kit import (
    Estimate,
    Parts,
    check_kit,
    kt01_daily_yield,
    kt01_stated_yield,
    kt02_load_energy,
    kt03_usage,
    kt04_surge,
    kt05_headline,
)
from nyata.schema import Finding, Status

pure = settings(max_examples=150, deadline=None)
NONE = Facts()


def fx(**v):
    return Facts.from_values(v)


def parts(panel=NONE, battery=NONE, inverter=NONE, controller=NONE, kit=NONE, usage=NONE):
    return Parts(panel, battery, inverter, controller, kit, usage)


# A frozen load entry: the live config/loads.json is the owner's to change, so unit tests do not read it.
FAN = ("fan", {"watts": 50, "duty_cycle": 0.5, "surge_factor": 3, "source_url": "https://example.org/fan"})
NO_SURGE = (
    "pump",
    {"watts": 400, "duty_cycle": 1, "surge_factor": None, "source_url": "https://example.org/p"},
)


@pytest.fixture
def fan(monkeypatch):
    monkeypatch.setattr(kit_rules, "load_entry", lambda u: FAN if u.text("load") == "fan" else None)


# ---- KT-01 daily yield -----------------------------------------------------------------------------


def test_kt01_yield_with_unknown_controller():
    y = kt01_daily_yield(parts(panel=fx(pmax_w=100), kit=fx(panel_count=2, peak_sun_hours=4.8)), BOUNDS)
    assert isinstance(y, Estimate)
    assert y.wh == pytest.approx(576)
    assert "performance_ratio_unknown" in y.text


@pytest.mark.parametrize(("kind", "pr"), [("mppt", 0.7), ("pwm", 0.57)])
def test_kt01_ratio_follows_controller_type(kind, pr):
    p = parts(panel=fx(pmax_w=100), kit=fx(peak_sun_hours=5), controller=fx(type=kind))
    assert kt01_daily_yield(p, BOUNDS).wh == pytest.approx(100 * 5 * pr)


def test_kt01_record_cap_limits_an_impossible_panel():
    # 300 W on 0.5 m2 is above the record; the yield uses 0.344 x 0.5 x 1000 = 172 W
    p = parts(panel=fx(pmax_w=300, length_mm=1000, width_mm=500), kit=fx(peak_sun_hours=4))
    y = kt01_daily_yield(p, BOUNDS)
    assert y.wh == pytest.approx(172 * 4 * 0.6)
    assert "PV-01 record cap" in y.text


def test_kt01_mppt_cap_limits_an_oversized_array():
    c = fx(type="mppt", rated_current_a=10, battery_v=12)
    p = parts(panel=fx(pmax_w=400), controller=c, kit=fx(peak_sun_hours=5))
    y = kt01_daily_yield(p, BOUNDS)
    assert y.wh == pytest.approx(10 * 12 * 1.225 * 5 * 0.7)
    assert "CC-01 harvest cap" in y.text


def test_kt01_needs_sun_hours():
    y = kt01_daily_yield(parts(panel=fx(pmax_w=100)), BOUNDS)
    assert isinstance(y, Finding) and y.reason == "missing-input"


def test_kt01_without_ratio_is_unverifiable():
    p = parts(panel=fx(pmax_w=100), kit=fx(peak_sun_hours=5))
    assert kt01_daily_yield(p, without("performance_ratio_unknown")).reason == "no-sourced-limit"


def test_kt01_stated_yield_above_estimate():
    p = parts(panel=fx(pmax_w=100), kit=fx(peak_sun_hours=5, daily_yield_wh=1000))
    x = kt01_stated_yield(p, BOUNDS)
    assert (x.rule_id, x.status, x.reason) == ("KT-01", Status.UNSUPPORTED, "yield-above-estimate")


def test_kt01_stated_yield_on_the_estimate_passes():
    p = parts(panel=fx(pmax_w=100), kit=fx(peak_sun_hours=5, daily_yield_wh=300))
    assert kt01_stated_yield(p, BOUNDS).status == Status.POSSIBLE


def test_kt01_no_stated_yield_no_finding():
    assert kt01_stated_yield(parts(panel=fx(pmax_w=100), kit=fx(peak_sun_hours=5)), BOUNDS) is None


# ---- KT-02 load energy -----------------------------------------------------------------------------


def test_kt02_from_stated_watts():
    e = kt02_load_energy(parts(usage=fx(load_w=100, hours=5)), BOUNDS)
    assert e.wh == 500


def test_kt02_from_the_loads_file(fan):
    e = kt02_load_energy(parts(usage=fx(load="fan", hours=4)), BOUNDS)
    assert e.wh == pytest.approx(50 * 0.5 * 4)


def test_kt02_unknown_load(fan):
    x = kt02_load_energy(parts(usage=fx(load="hair dryer", hours=1)), BOUNDS)
    assert (x.rule_id, x.status, x.reason) == ("KT-02", Status.UNVERIFIABLE, "unknown-load")


def test_kt02_needs_hours():
    assert kt02_load_energy(parts(usage=fx(load_w=100)), BOUNDS) is None


def test_kt02_live_loads_have_the_documented_shape():
    from nyata import config

    data = config.load("loads")
    for key, e in data["loads"].items():
        assert e["watts"] > 0 and 0 < e["duty_cycle"] <= 1, key
        assert e["source_url"].startswith("https://"), key
        assert e["surge_factor"] is None or e["surge_factor"] >= 1, key
    assert set(data["aliases"].values()) <= set(data["loads"])


# ---- KT-03 usage promise ---------------------------------------------------------------------------

SET = {
    "panel": fx(pmax_w=100),
    "kit": fx(panel_count=2, peak_sun_hours=4.8),
    "battery": fx(chemistry="lead acid", nominal_v=12, capacity_ah=100),
}


def test_kt03_shortfall_with_factor():
    x = kt03_usage(parts(**SET, usage=fx(load_w=320, hours=8)), BOUNDS)
    # need 2560 Wh; supply 576 + 600 = 1176 Wh
    assert (x.status, x.reason) == (Status.UNSUPPORTED, "shortfall")
    assert x.margin == pytest.approx(2560 / 1176, abs=1e-4)
    assert "short x2.2" in x.substitution


@pytest.mark.parametrize(("period", "supply"), [("night", 576), ("day", 576), (None, 1176)])
def test_kt03_supply_depends_on_when(period, supply):
    u = {"load_w": supply, "hours": 1} | ({"period": period} if period else {})
    edge = kt03_usage(parts(**SET, usage=fx(**u)), BOUNDS)
    assert edge.status == Status.POSSIBLE
    u["load_w"] = math.nextafter(supply, supply + 1)
    assert kt03_usage(parts(**SET, usage=fx(**u)), BOUNDS).status == Status.UNSUPPORTED


def test_kt03_battery_only():
    b = fx(chemistry="lifepo4", energy_wh=1000)
    x = kt03_usage(parts(battery=b, usage=fx(load_w=100, hours=9)), BOUNDS)
    assert x.status == Status.POSSIBLE  # 900 Wh usable


def test_kt03_unknown_chemistry_takes_the_kindest_depth():
    b = fx(energy_wh=1000)
    x = kt03_usage(parts(battery=b, usage=fx(load_w=100, hours=9)), BOUNDS)
    assert x.status == Status.POSSIBLE and "lifepo4_usable_dod" in x.substitution


def test_kt03_nothing_to_supply_is_missing_input():
    x = kt03_usage(parts(usage=fx(load_w=100, hours=1)), BOUNDS)
    assert x.reason == "missing-input"


def test_kt03_unknown_load_passes_through_kt02(fan):
    x = kt03_usage(parts(**SET, usage=fx(load="kettle", hours=1)), BOUNDS)
    assert (x.rule_id, x.reason) == ("KT-02", "unknown-load")


@pure
@given(st.floats(1, 3000), st.floats(0.5, 24))
def test_kt03_unsupported_exactly_when_need_exceeds_supply(w, h):
    x = kt03_usage(parts(**SET, usage=fx(load_w=w, hours=h)), BOUNDS)
    assert (x.status == Status.UNSUPPORTED) == (w * h > 1176 + 1e-9)


# ---- KT-04 surge -----------------------------------------------------------------------------------


def test_kt04_surge_above_peak(fan):
    x = kt04_surge(parts(inverter=fx(peak_w=100), usage=fx(load="fan", hours=1)), BOUNDS)
    assert (x.status, x.reason) == (Status.UNSUPPORTED, "surge-above-peak")


def test_kt04_surge_on_peak_passes(fan):
    x = kt04_surge(parts(inverter=fx(peak_w=150), usage=fx(load="fan")), BOUNDS)
    assert x.status == Status.POSSIBLE


def test_kt04_no_surge_source(monkeypatch):
    monkeypatch.setattr(kit_rules, "load_entry", lambda u: NO_SURGE)
    x = kt04_surge(parts(inverter=fx(peak_w=3000), usage=fx(load="pump")), BOUNDS)
    assert x.reason == "no-sourced-limit" and "loads.pump.surge_factor" in x.substitution


def test_kt04_needs_peak(fan):
    x = kt04_surge(parts(inverter=fx(continuous_w=1000), usage=fx(load="fan")), BOUNDS)
    assert x.reason == "missing-input"


def test_kt04_no_inverter_no_finding(fan):
    assert kt04_surge(parts(usage=fx(load="fan")), BOUNDS) is None


# ---- KT-05 headline --------------------------------------------------------------------------------


def test_kt05_headline_is_the_inverter():
    p = parts(panel=fx(pmax_w=100), kit=fx(headline_w=2000, panel_count=2), inverter=fx(continuous_w=2000))
    x = kt05_headline(p, BOUNDS)
    assert (x.status, x.reason) == (Status.INCONSISTENT, "headline-ambiguity")
    assert "is the inverter continuous" in x.substitution and "(10%)" in x.substitution


def test_kt05_headline_is_the_battery():
    p = parts(panel=fx(pmax_w=100), kit=fx(headline_w=1200), battery=fx(energy_wh=1200))
    assert kt05_headline(p, BOUNDS).reason == "headline-ambiguity"


def test_kt05_headline_matches_panels():
    p = parts(panel=fx(pmax_w=100), kit=fx(headline_w=200, panel_count=2))
    assert kt05_headline(p, BOUNDS).status == Status.POSSIBLE


def test_kt05_headline_within_tolerance_passes():
    p = parts(panel=fx(pmax_w=100), kit=fx(headline_w=105))
    assert kt05_headline(p, BOUNDS).status == Status.POSSIBLE
    p = parts(panel=fx(pmax_w=100), kit=fx(headline_w=math.nextafter(105, 106)))
    assert kt05_headline(p, BOUNDS).reason == "headline-unexplained"


def test_kt05_needs_headline_and_panel():
    assert kt05_headline(parts(kit=fx(headline_w=100)), BOUNDS) is None


# ---- check_kit -------------------------------------------------------------------------------------


def test_check_kit_reports_missing_sun_hours_once():
    p = parts(panel=fx(pmax_w=100), usage=fx(load_w=50, hours=2))
    ids = [(x.rule_id, x.reason) for x in check_kit(p, BOUNDS)]
    assert ("KT-01", "missing-input") in ids
