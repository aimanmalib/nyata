"""Battery rules BT-01..BT-04: worked examples, edges exactly on the limit, and properties."""

import math

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from rule_bounds import BOUNDS, UNSOURCED_WAYS, plus, unsourced, without

from nyata.rules.battery import (
    bt01_energy,
    bt02_gravimetric,
    bt03_volumetric,
    bt04_discharge,
    check_battery,
    chemistry,
    pack_voltages,
)
from nyata.rules.common import Facts
from nyata.schema import Status

pure = settings(suppress_health_check=[HealthCheck.function_scoped_fixture], max_examples=150, deadline=None)
SEVERITY = {Status.POSSIBLE: 0, Status.UNVERIFIABLE: 1, Status.INCONSISTENT: 2, Status.IMPOSSIBLE: 3}


def facts(**v):
    return Facts.from_values(v)


def lfp(**v):
    return facts(**{"chemistry": "lifepo4", "nominal_v": 12, "capacity_ah": 100, **v})


# ---- chemistry and pack voltage ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("word", "key"),
    [
        ("LiFePO4", "lifepo4"),
        ("LFP", "lifepo4"),
        ("AGM", "lead_acid"),
        ("lead-acid", "lead_acid"),
        ("asid plumbum", "lead_acid"),
        ("NMC", "nmc"),
        ("graphene", None),
    ],
)
def test_chemistry_words_map_to_bound_keys(word, key):
    assert chemistry(facts(chemistry=word)) == key


@pytest.mark.parametrize(
    ("v", "want"),
    [(12, [12, 12.8]), (24, [24, 25.6]), (48, [48, 51.2]), (12.8, [12.8]), (36, [36, 38.4])],
)
def test_lfp_pack_voltages_are_whole_cells(v, want):
    got = pack_voltages(facts(chemistry="lifepo4", nominal_v=v), BOUNDS)
    assert got == pytest.approx(want)


def test_lead_acid_pack_voltage_is_the_label():
    assert pack_voltages(facts(chemistry="agm", nominal_v=12), BOUNDS) == [12]


# ---- BT-01 -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("wh", "status"),
    [
        (1280, Status.POSSIBLE),
        (1200, Status.POSSIBLE),
        (1344, Status.POSSIBLE),
        (1345, Status.INCONSISTENT),
        (2560, Status.INCONSISTENT),
        (1000, Status.INCONSISTENT),
    ],
)
def test_bt01_lfp_12v_label_is_checked_against_12_8v(wh, status):
    assert bt01_energy(lfp(energy_wh=wh), BOUNDS).status == status


def test_bt01_reports_the_closest_voltage_and_gap():
    x = bt01_energy(lfp(capacity_ah=300, energy_wh=3840), BOUNDS)
    assert x.status == Status.POSSIBLE
    assert x.substitution.startswith("12.8 V x 300 Ah = 3840 Wh")
    assert x.margin == 0


def test_bt01_lead_acid_has_no_lithium_allowance():
    x = bt01_energy(facts(chemistry="agm", nominal_v=12, capacity_ah=100, energy_wh=1280), BOUNDS)
    assert (x.status, x.reason) == (Status.INCONSISTENT, "wh-not-v-times-ah")


def test_bt01_missing_inputs_and_missing_tolerance():
    assert bt01_energy(facts(energy_wh=1280), BOUNDS).reason == "missing-input"
    assert (
        bt01_energy(lfp(energy_wh=1280), without("battery_capacity_tolerance")).reason == "no-sourced-limit"
    )
    assert bt01_energy(lfp(), BOUNDS) is None


@pure
@given(
    v=st.sampled_from([6, 12, 24, 36, 48]),
    ah=st.floats(5, 1000),
    chem=st.sampled_from(["lifepo4", "agm", "nmc"]),
)
def test_bt01_v_times_ah_is_always_consistent(v, ah, chem):
    x = bt01_energy(facts(chemistry=chem, nominal_v=v, capacity_ah=ah, energy_wh=v * ah), BOUNDS)
    assert x.status == Status.POSSIBLE


@pure
@given(v=st.sampled_from([12, 24, 48]), ah=st.floats(5, 1000), factor=st.floats(1.2, 5))
def test_bt01_inflated_energy_is_always_inconsistent(v, ah, factor):
    x = bt01_energy(
        facts(chemistry="lifepo4", nominal_v=v, capacity_ah=ah, energy_wh=v * ah * factor), BOUNDS
    )
    assert x.status == Status.INCONSISTENT


# ---- BT-02 -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("chem", "kg", "status", "reason"),
    [
        ("lifepo4", 1280 / 160, Status.POSSIBLE, None),  # exactly typical
        ("lifepo4", 1280 / 200, Status.UNVERIFIABLE, "above-typical"),
        ("lifepo4", 1280 / 240, Status.UNVERIFIABLE, "above-typical"),  # exactly hard
        ("lifepo4", 1280 / 241, Status.IMPOSSIBLE, "above-hard"),
        ("agm", 1280 / 46, Status.POSSIBLE, None),
        ("agm", 1280 / 100, Status.UNVERIFIABLE, "above-typical"),
        ("agm", 1280 / 171, Status.IMPOSSIBLE, "above-hard"),
        ("nmc", 1280 / 300, Status.UNVERIFIABLE, "above-typical"),
        ("nmc", 1280 / 361, Status.IMPOSSIBLE, "above-hard"),
    ],
)
def test_bt02_chemistry_bands(chem, kg, status, reason):
    x = bt02_gravimetric(facts(chemistry=chem, energy_wh=1280, mass_kg=kg), BOUNDS)
    assert (x.status, x.reason) == (status, reason)


def test_bt02_one_step_above_hard_is_impossible():
    kg = math.nextafter(1280 / 240, 0)
    x = bt02_gravimetric(facts(chemistry="lifepo4", energy_wh=1280, mass_kg=kg), BOUNDS)
    assert x.status == Status.IMPOSSIBLE
    assert x.bound.name == "lifepo4_wh_per_kg_hard" and x.bound.source_url.startswith("https://")


def test_bt02_uses_v_times_ah_when_wh_is_not_stated():
    x = bt02_gravimetric(facts(chemistry="agm", nominal_v=12, capacity_ah=100, mass_kg=26), BOUNDS)
    assert x.status == Status.POSSIBLE
    assert "12 V x 100 Ah = 1200 Wh / 26 kg = 46.2 Wh/kg" in x.substitution


def test_bt02_unknown_chemistry():
    soft = bt02_gravimetric(facts(chemistry="graphene", energy_wh=1280, mass_kg=6), BOUNDS)
    assert (soft.status, soft.reason) == (Status.UNVERIFIABLE, "unknown-chemistry")
    hard = bt02_gravimetric(facts(energy_wh=3840, mass_kg=9), BOUNDS)
    assert (hard.status, hard.reason) == (Status.IMPOSSIBLE, "above-every-chemistry")
    assert hard.bound.name == "nmc_wh_per_kg_hard"


def test_bt02_missing_inputs():
    assert bt02_gravimetric(facts(chemistry="lifepo4", energy_wh=1280), BOUNDS) is None
    assert bt02_gravimetric(facts(chemistry="lifepo4", mass_kg=10), BOUNDS).reason == "missing-input"


@pytest.mark.parametrize("how", UNSOURCED_WAYS)
def test_bt02_unsourced_limit_is_unverifiable_never_impossible(how):
    x = bt02_gravimetric(
        facts(chemistry="lifepo4", energy_wh=3840, mass_kg=9), unsourced("lifepo4_wh_per_kg_hard", how)
    )
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "no-sourced-limit")


@pytest.mark.parametrize("how", UNSOURCED_WAYS)
def test_bt01_unsourced_tolerance_is_unverifiable(how):
    x = bt01_energy(lfp(energy_wh=1280), unsourced("battery_capacity_tolerance", how))
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "no-sourced-limit")


def test_bt02_missing_limit_is_unverifiable():
    x = bt02_gravimetric(
        facts(chemistry="lifepo4", energy_wh=3840, mass_kg=9), without("lifepo4_wh_per_kg_hard")
    )
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "no-sourced-limit")


@pure
@given(
    wh=st.floats(100, 20000),
    k1=st.floats(0.5, 200),
    k2=st.floats(0.5, 200),
    chem=st.sampled_from(["lifepo4", "agm", "nmc"]),
)
def test_bt02_lighter_is_never_judged_milder(wh, k1, k2, chem):
    heavy, light = max(k1, k2), min(k1, k2)
    a = bt02_gravimetric(facts(chemistry=chem, energy_wh=wh, mass_kg=heavy), BOUNDS)
    b = bt02_gravimetric(facts(chemistry=chem, energy_wh=wh, mass_kg=light), BOUNDS)
    assert SEVERITY[a.status] <= SEVERITY[b.status]


@pure
@given(
    wh=st.floats(100, 20000), density=st.floats(1, 600), chem=st.sampled_from(["lifepo4", "lead_acid", "nmc"])
)
def test_bt02_matches_an_independent_band_oracle(wh, density, chem):
    kg = wh / density
    x = bt02_gravimetric(facts(chemistry=chem, energy_wh=wh, mass_kg=kg), BOUNDS)
    got = wh / kg
    typ = BOUNDS[f"{chem}_wh_per_kg_typical"]["value"]
    hard = BOUNDS[f"{chem}_wh_per_kg_hard"]["value"]
    want = Status.IMPOSSIBLE if got > hard else Status.UNVERIFIABLE if got > typ else Status.POSSIBLE
    assert x.status == want


# ---- BT-03 -----------------------------------------------------------------------------------------


def test_bt03_has_no_sourced_limit_yet():
    x = bt03_volumetric(lfp(energy_wh=1280, length_mm=321, width_mm=152, height_mm=197), BOUNDS)
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "no-sourced-limit")
    assert "lifepo4_wh_per_litre_hard" in x.substitution


def test_bt03_uses_a_limit_once_one_is_sourced():
    b = plus(
        lifepo4_wh_per_litre_typical=(300, "Wh/L", "typical"),
        lifepo4_wh_per_litre_hard=(500, "Wh/L", "limit"),
    )
    ok = bt03_volumetric(lfp(energy_wh=1280, length_mm=321, width_mm=152, height_mm=197), b)
    assert ok.status == Status.POSSIBLE
    tiny = bt03_volumetric(lfp(energy_wh=1280, length_mm=100, width_mm=100, height_mm=100), b)
    assert tiny.status == Status.IMPOSSIBLE


def test_bt03_skips_without_size():
    assert bt03_volumetric(lfp(energy_wh=1280), BOUNDS) is None


# ---- BT-04 -----------------------------------------------------------------------------------------


def inv(w):
    return facts(continuous_w=w)


def test_bt04_inverter_within_bms():
    x = bt04_discharge(lfp(max_continuous_discharge_a=200), inv(1000), BOUNDS)
    assert x.status == Status.POSSIBLE
    assert x.substitution.startswith("1000 W / (12 V x 0.9) = 92.6 A")


def test_bt04_inverter_above_bms_is_unsupported():
    x = bt04_discharge(lfp(max_continuous_discharge_a=100), inv(2000), BOUNDS)
    assert (x.status, x.reason) == (Status.UNSUPPORTED, "above-bms")
    assert x.margin == pytest.approx(2000 / (12 * 0.9) / 100, abs=1e-4)


def test_bt04_bms_edge():
    at = bt04_discharge(lfp(max_continuous_discharge_a=100), inv(100 * 12 * 0.9), BOUNDS)
    assert at.status == Status.POSSIBLE
    over = bt04_discharge(lfp(max_continuous_discharge_a=100), inv(1081), BOUNDS)
    assert over.status == Status.UNSUPPORTED


def test_bt04_lfp_without_bms_uses_typical_c_rate_and_only_asks():
    ok = bt04_discharge(lfp(), inv(1000), BOUNDS)
    assert ok.status == Status.POSSIBLE and ok.bound.value == 100 and ok.bound.unit == "A"
    ask = bt04_discharge(lfp(), inv(2000), BOUNDS)
    assert (ask.status, ask.reason) == (Status.UNVERIFIABLE, "above-typical-c-rate")


def test_bt04_lead_acid_has_no_sourced_c_rate():
    x = bt04_discharge(facts(chemistry="lead_acid", nominal_v=12, capacity_ah=100), inv(2000), BOUNDS)
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "no-sourced-limit")
    assert "185.2 A" in x.substitution


def test_bt04_skips_without_an_inverter_or_battery():
    assert bt04_discharge(lfp(), facts(), BOUNDS) is None
    assert bt04_discharge(facts(), inv(1000), BOUNDS) is None


@pure
@given(w=st.floats(50, 5000), bms=st.floats(10, 400), v=st.sampled_from([12, 24, 48]))
def test_bt04_matches_the_current_formula(w, bms, v):
    x = bt04_discharge(
        facts(chemistry="lifepo4", nominal_v=v, max_continuous_discharge_a=bms), inv(w), BOUNDS
    )
    want = Status.UNSUPPORTED if w / (v * 0.9) > bms else Status.POSSIBLE
    assert x.status == want


def test_check_battery_without_inverter_skips_bt04():
    got = check_battery(lfp(energy_wh=1280, mass_kg=14), None, BOUNDS)
    assert [x.rule_id for x in got] == ["BT-01", "BT-02"]
