"""Charge controller rules CC-01 and CC-02: worked examples, edges, and properties."""

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from rule_bounds import BOUNDS, UNSOURCED_WAYS, unsourced, without

from nyata.rules.common import Facts
from nyata.rules.controller import array, cc01_current, cc02_voc, check_controller
from nyata.schema import Status

pure = settings(max_examples=150, deadline=None)
NONE = Facts()


def fx(**v):
    return Facts.from_values(v)


# ---- array -----------------------------------------------------------------------------------------


def test_array_defaults_to_one_panel_in_parallel():
    a = array(NONE)
    assert (a.count, a.series, a.parallel) == (1, 1, 1)
    assert "(assumed)" in a.text


def test_array_series_never_exceeds_count():
    a = array(fx(panel_count=2, series_count=4))
    assert (a.series, a.parallel) == (2, 1)


# ---- CC-01 PWM -------------------------------------------------------------------------------------


def test_cc01_pwm_undersized():
    c = fx(type="PWM", rated_current_a=20)
    x = cc01_current(c, fx(isc_a=9.0, pmax_w=200), fx(panel_count=2), NONE, BOUNDS)
    # 9 A x 2 parallel x 1.25 = 22.5 A > 20 A
    assert (x.status, x.reason) == (Status.UNSUPPORTED, "pwm-undersized")
    assert x.bound.name == "pv_isc_safety_factor"


def test_cc01_pwm_exactly_on_rating_passes():
    c = fx(type="pwm", rated_current_a=20)
    assert cc01_current(c, fx(isc_a=16), NONE, NONE, BOUNDS).status == Status.POSSIBLE
    over = cc01_current(c, fx(isc_a=math.nextafter(16, 17)), NONE, NONE, BOUNDS)
    assert over.status == Status.UNSUPPORTED


def test_cc01_pwm_series_panels_do_not_add_current():
    c = fx(type="pwm", rated_current_a=20)
    x = cc01_current(c, fx(isc_a=9), fx(panel_count=2, series_count=2), NONE, BOUNDS)
    assert x.status == Status.POSSIBLE


def test_cc01_pwm_needs_isc():
    x = cc01_current(fx(type="pwm", rated_current_a=20), fx(pmax_w=100), NONE, NONE, BOUNDS)
    assert x.reason == "missing-input"


@pytest.mark.parametrize("how", UNSOURCED_WAYS)
def test_cc01_pwm_factor_without_source_never_decides(how):
    x = cc01_current(
        fx(type="pwm", rated_current_a=10),
        fx(isc_a=30),
        NONE,
        NONE,
        unsourced("pv_isc_safety_factor", how),
    )
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "no-sourced-limit")


# ---- CC-01 MPPT ------------------------------------------------------------------------------------


def test_cc01_mppt_harvest_capped():
    c = fx(type="mppt", rated_current_a=20, battery_v=12)
    x = cc01_current(c, fx(pmax_w=200), fx(panel_count=3), NONE, BOUNDS)
    # cap = 20 x 12 x 1.225 = 294 W < 600 W
    assert (x.status, x.reason) == (Status.UNSUPPORTED, "harvest-capped")
    assert "harvest capped at 294 W" in x.substitution
    assert x.bound.unit == "W"


def test_cc01_mppt_uses_battery_voltage_from_the_battery():
    c = fx(type="mppt", rated_current_a=30)
    x = cc01_current(c, fx(pmax_w=400), NONE, fx(nominal_v=24), BOUNDS)
    assert x.status == Status.POSSIBLE


def test_cc01_mppt_without_any_voltage_is_missing_input():
    x = cc01_current(fx(type="mppt", rated_current_a=30), fx(pmax_w=400), NONE, NONE, BOUNDS)
    assert x.reason == "missing-input" and "battery_v" in x.substitution


def test_cc01_mppt_edge_on_cap_passes():
    c = fx(type="mppt", rated_current_a=20, battery_v=12)
    assert cc01_current(c, fx(pmax_w=294), NONE, NONE, BOUNDS).status == Status.POSSIBLE


def test_cc01_unknown_type_is_unverifiable():
    x = cc01_current(fx(rated_current_a=20), fx(pmax_w=100), NONE, NONE, BOUNDS)
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "unknown-type")


def test_cc01_needs_rating_and_panel():
    assert cc01_current(fx(type="pwm"), fx(isc_a=5), NONE, NONE, BOUNDS) is None
    assert cc01_current(fx(type="pwm", rated_current_a=5), NONE, NONE, NONE, BOUNDS) is None


def test_cc01_mppt_without_factor_is_unverifiable():
    c = fx(type="mppt", rated_current_a=20, battery_v=12)
    x = cc01_current(c, fx(pmax_w=200), NONE, NONE, without("mppt_charge_v_factor"))
    assert x.reason == "no-sourced-limit"


@pure
@given(st.floats(1, 100), st.floats(10, 1000), st.integers(1, 8))
def test_cc01_mppt_status_follows_the_cap(amps, watts, n):
    c = fx(type="mppt", rated_current_a=amps, battery_v=12)
    x = cc01_current(c, fx(pmax_w=watts), fx(panel_count=n), NONE, BOUNDS)
    assert (x.status == Status.UNSUPPORTED) == (watts * n > amps * 12 * 1.225)


# ---- CC-02 cold open-circuit voltage ---------------------------------------------------------------


def test_cc02_voc_above_max_at_25c():
    x = cc02_voc(fx(max_pv_voc_v=100), fx(voc_v=45), fx(panel_count=3, series_count=3), BOUNDS)
    assert (x.status, x.reason) == (Status.INCONSISTENT, "voc-above-max")


def test_cc02_cold_morning_pushes_over():
    # 2 x 48 V = 96 V at 25 C; at 0 C with -0.35 %/C: 96 x 1.0875 = 104.4 V > 100 V
    x = cc02_voc(
        fx(max_pv_voc_v=100), fx(voc_v=48), fx(panel_count=2, series_count=2, min_ambient_c=0), BOUNDS
    )
    assert (x.status, x.reason) == (Status.INCONSISTENT, "cold-voc-above-max")
    assert "104.4 V" in x.substitution


def test_cc02_panel_coefficient_wins_over_default():
    kit = fx(panel_count=2, series_count=2, min_ambient_c=0)
    x = cc02_voc(fx(max_pv_voc_v=100), fx(voc_v=48, temp_coeff_voc_pct_per_c=-0.1), kit, BOUNDS)
    # 96 x (1 + 0.025) = 98.4 V
    assert x.status == Status.POSSIBLE and "98.4 V" in x.substitution


def test_cc02_tropical_morning_is_fine():
    x = cc02_voc(fx(max_pv_voc_v=100), fx(voc_v=22.79), fx(min_ambient_c=20), BOUNDS)
    assert x.status == Status.POSSIBLE


def test_cc02_without_temperature_asks_for_it():
    x = cc02_voc(fx(max_pv_voc_v=100), fx(voc_v=22.79), NONE, BOUNDS)
    assert x.reason == "missing-input" and "min_ambient_c" in x.substitution


def test_cc02_without_default_coefficient_is_unverifiable():
    x = cc02_voc(fx(max_pv_voc_v=100), fx(voc_v=22), fx(min_ambient_c=5), without("voc_temp_coeff_default"))
    assert x.reason == "no-sourced-limit"


def test_cc02_needs_both_voltages():
    assert cc02_voc(NONE, fx(voc_v=22), NONE, BOUNDS) is None
    assert cc02_voc(fx(max_pv_voc_v=100), NONE, NONE, BOUNDS) is None


@pure
@given(st.floats(10, 60), st.integers(1, 4), st.floats(-20, 40))
def test_cc02_colder_never_lowers_the_voltage(voc, series, t):
    kit = fx(panel_count=series, series_count=series, min_ambient_c=t)
    x = cc02_voc(fx(max_pv_voc_v=1000), fx(voc_v=voc), kit, BOUNDS)
    at_25 = voc * series / 1000
    if t <= 25:
        assert x.margin >= round(at_25, 4) - 1e-4
    else:
        assert x.margin <= round(at_25, 4) + 1e-4


def test_check_controller_order():
    c = fx(type="mppt", rated_current_a=30, battery_v=12, max_pv_voc_v=100)
    ids = [
        x.rule_id for x in check_controller(c, fx(pmax_w=100, voc_v=22), fx(min_ambient_c=20), NONE, BOUNDS)
    ]
    assert ids == ["CC-01", "CC-02"]
