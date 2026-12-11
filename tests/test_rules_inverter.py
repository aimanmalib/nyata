"""Inverter rules IN-01 and IN-02: worked examples, edges exactly on the limit, and properties."""

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from rule_bounds import BOUNDS, UNSOURCED_WAYS, unsourced, without

from nyata.rules.common import Facts
from nyata.rules.inverter import check_inverter, connection, in01_peak_as_rated, in02_dc_current
from nyata.schema import Status

pure = settings(max_examples=150, deadline=None)


def inv(**v):
    return Facts.from_values(v)


# ---- IN-01 peak used as the rating ------------------------------------------------------------------


def test_in01_headline_is_peak():
    x = in01_peak_as_rated(inv(headline_w=3000, continuous_w=1500, peak_w=3000), BOUNDS)
    assert (x.status, x.reason) == (Status.INCONSISTENT, "peak-as-rated")
    assert x.margin == 2.0
    assert "headline = peak 3000 W" in x.substitution


def test_in01_headline_above_continuous_without_peak():
    x = in01_peak_as_rated(inv(headline_w=2000, continuous_w=1000), BOUNDS)
    assert (x.status, x.reason) == (Status.INCONSISTENT, "headline-above-continuous")


def test_in01_headline_equal_to_continuous_is_possible():
    x = in01_peak_as_rated(inv(headline_w=2000, continuous_w=2000, peak_w=4000), BOUNDS)
    assert x.status == Status.POSSIBLE and x.reason is None


def test_in01_one_step_above_continuous_is_inconsistent():
    x = in01_peak_as_rated(inv(headline_w=math.nextafter(1000, 2000), continuous_w=1000), BOUNDS)
    assert x.status == Status.INCONSISTENT


@pytest.mark.parametrize("values", [{"headline_w": 3000}, {"continuous_w": 1500}, {}])
def test_in01_needs_both_numbers(values):
    assert in01_peak_as_rated(inv(**values), BOUNDS) is None


@pure
@given(st.floats(10, 10_000), st.floats(1, 10))
def test_in01_status_follows_the_ratio(cont, k):
    x = in01_peak_as_rated(inv(headline_w=cont * k, continuous_w=cont), BOUNDS)
    assert (x.status == Status.POSSIBLE) == (cont * k <= cont)


# ---- IN-02 DC current and the accessory socket ------------------------------------------------------


@pytest.mark.parametrize(
    ("word", "key"),
    [
        ("cigarette lighter", "accessory_socket"),
        ("Pemantik rokok", "accessory_socket"),
        ("garden hose", None),
    ],
)
def test_connection_words(word, key):
    assert connection(inv(connection=word)) == key


def test_in02_socket_cannot_carry_the_current():
    x = in02_dc_current(inv(continuous_w=1500, battery_v=12, connection="accessory_socket"), BOUNDS)
    assert (x.status, x.reason) == (Status.IMPOSSIBLE, "above-socket")
    assert x.bound.name == "accessory_socket_max_a"
    assert "= 138.9 A > socket 20 A" in x.substitution


def test_in02_small_inverter_fits_the_socket():
    x = in02_dc_current(inv(continuous_w=150, battery_v=12, connection="cigarette lighter"), BOUNDS)
    assert x.status == Status.POSSIBLE and x.bound is not None


def test_in02_exactly_on_the_socket_limit_passes():
    # 20 A x 10 V x 0.9 = 180 W (10 V keeps the float arithmetic exact)
    edge = in02_dc_current(inv(continuous_w=180, battery_v=10, connection="accessory_socket"), BOUNDS)
    assert edge.status == Status.POSSIBLE
    over = in02_dc_current(
        inv(continuous_w=math.nextafter(180, 300), battery_v=10, connection="accessory_socket"), BOUNDS
    )
    assert over.status == Status.IMPOSSIBLE


def test_in02_terminals_get_a_cable_note():
    x = in02_dc_current(inv(continuous_w=2000, battery_v=12), BOUNDS)
    assert (x.status, x.reason) == (Status.POSSIBLE, "cable-and-fuse")
    assert "185.2 A" in x.substitution


def test_in02_uses_battery_voltage_when_inverter_has_none():
    x = in02_dc_current(inv(continuous_w=2000), BOUNDS, Facts.from_values({"nominal_v": 24}))
    assert "92.6 A" in x.substitution
    assert x.inputs_used[1].name == "nominal_v"


def test_in02_without_any_voltage_is_missing_input():
    x = in02_dc_current(inv(continuous_w=2000), BOUNDS)
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "missing-input")


def test_in02_without_efficiency_is_unverifiable():
    x = in02_dc_current(inv(continuous_w=2000, battery_v=12), without("inverter_efficiency_dc"))
    assert x.reason == "no-sourced-limit"


@pytest.mark.parametrize("how", UNSOURCED_WAYS)
def test_in02_socket_limit_without_a_source_never_decides(how):
    x = in02_dc_current(
        inv(continuous_w=1500, battery_v=12, connection="accessory_socket"),
        unsourced("accessory_socket_max_a", how),
    )
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "no-sourced-limit")


@pure
@given(st.floats(1, 5000), st.sampled_from([12, 24, 48]))
def test_in02_impossible_only_above_the_socket(p, v):
    x = in02_dc_current(inv(continuous_w=p, battery_v=v, connection="accessory_socket"), BOUNDS)
    assert (x.status == Status.IMPOSSIBLE) == (p / (v * 0.9) > 20)


def test_check_inverter_skips_rules_without_numbers():
    assert check_inverter(inv(), BOUNDS) == []
    ids = [x.rule_id for x in check_inverter(inv(headline_w=1, continuous_w=1, battery_v=12), BOUNDS)]
    assert ids == ["IN-01", "IN-02"]
