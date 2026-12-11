"""Panel rules PV-01..PV-04: worked examples, edges exactly on the limit, and properties."""

import math

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from rule_bounds import BOUNDS, UNSOURCED_WAYS, plus, unsourced, without

from nyata.rules.common import Facts
from nyata.rules.panel import check_panel, pv01_efficiency, pv02_electrical, pv03_cells, pv04_mass
from nyata.schema import Status

pure = settings(suppress_health_check=[HealthCheck.function_scoped_fixture], max_examples=150, deadline=None)
SEVERITY = {Status.POSSIBLE: 0, Status.UNVERIFIABLE: 1, Status.INCONSISTENT: 2, Status.IMPOSSIBLE: 3}


def facts(**v):
    return Facts.from_values(v)


def square(pmax, side_mm=1000.0, **more):
    return facts(pmax_w=pmax, length_mm=side_mm, width_mm=side_mm, **more)


# ---- PV-01 -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("pmax", "status", "reason"),
    [
        (200, Status.POSSIBLE, None),
        (250, Status.POSSIBLE, None),  # exactly eta_commercial_max
        (260, Status.UNVERIFIABLE, "record-class"),
        (294, Status.UNVERIFIABLE, "record-class"),
        (336, Status.UNVERIFIABLE, "record-class"),
        (344, Status.UNVERIFIABLE, "record-class"),  # exactly the small-module record
        (345, Status.IMPOSSIBLE, "above-single-junction"),
        (600, Status.IMPOSSIBLE, "above-single-junction"),
    ],
)
def test_pv01_bands_for_a_one_square_metre_panel(pmax, status, reason):
    x = pv01_efficiency(square(pmax), BOUNDS)
    assert (x.status, x.reason) == (status, reason)


def test_pv01_large_panels_use_the_large_module_record():
    side = 1200.0  # 1.44 m2 >= 1.4 m2
    area = 1.44
    at_record = pv01_efficiency(square(0.294 * area * 1000, side), BOUNDS)
    assert at_record.status == Status.UNVERIFIABLE
    above = pv01_efficiency(square(0.30 * area * 1000, side), BOUNDS)
    assert above.status == Status.IMPOSSIBLE
    assert above.reason == "above-record"
    assert above.bound.name == "eta_certified_max_large"


def test_pv01_small_panel_at_the_same_efficiency_is_only_record_class():
    x = pv01_efficiency(square(0.30 * 1000), BOUNDS)
    assert x.status == Status.UNVERIFIABLE and x.bound.name == "eta_commercial_max"


def test_pv01_one_step_above_the_record_is_impossible():
    p = math.nextafter(344.0, math.inf)
    assert pv01_efficiency(square(p), BOUNDS).status == Status.IMPOSSIBLE


def test_pv01_impossible_cites_the_sourced_record_and_margin():
    x = pv01_efficiency(square(600, 1000.0), BOUNDS)
    assert x.bound.source_url.startswith("https://")
    assert x.bound.value == 0.344
    assert x.margin == pytest.approx(0.6 / 0.344, abs=1e-4)
    assert "0.6 > 0.344" in x.substitution


def test_pv01_shows_inputs_with_claim_ids():
    x = pv01_efficiency(square(300), BOUNDS)
    assert [i.name for i in x.inputs_used] == ["pmax_w", "length_mm", "width_mm"]


def test_pv01_without_size_asks_for_it():
    x = pv01_efficiency(facts(pmax_w=300), BOUNDS)
    assert x.status == Status.UNVERIFIABLE and x.reason == "missing-input"
    assert "length_mm" in x.substitution


def test_pv01_skips_when_no_power_is_stated():
    assert pv01_efficiency(facts(length_mm=1000, width_mm=500), BOUNDS) is None


def test_pv01_missing_limit_says_unverifiable_not_a_guess():
    x = pv01_efficiency(square(600), without("eta_certified_max"))
    assert x.status == Status.UNVERIFIABLE and x.reason == "no-sourced-limit"
    assert "eta_certified_max" in x.substitution


@pytest.mark.parametrize("how", UNSOURCED_WAYS)
def test_pv01_unsourced_limit_is_unverifiable_never_impossible(how):
    x = pv01_efficiency(square(600), unsourced("eta_certified_max", how))
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "no-sourced-limit")
    assert "eta_certified_max" in x.substitution


@pure
@given(
    side=st.floats(300, 2500),
    other=st.floats(300, 1300),
    eta=st.floats(0.01, 0.9),
)
def test_pv01_matches_an_independent_band_oracle(side, other, eta):
    area = side * other / 1e6
    p = eta * area * 1000
    x = pv01_efficiency(facts(pmax_w=p, length_mm=side, width_mm=other), BOUNDS)
    got = p / (area * 1000)
    record = 0.294 if area >= 1.4 else 0.344
    want = Status.IMPOSSIBLE if got > record else Status.UNVERIFIABLE if got > 0.25 else Status.POSSIBLE
    assert x.status == want


@pure
@given(p1=st.floats(10, 2000), p2=st.floats(10, 2000), side=st.floats(400, 2400))
def test_pv01_more_power_on_the_same_panel_is_never_judged_milder(p1, p2, side):
    lo, hi = sorted((p1, p2))
    a = pv01_efficiency(square(lo, side), BOUNDS)
    b = pv01_efficiency(square(hi, side), BOUNDS)
    assert SEVERITY[a.status] <= SEVERITY[b.status]


# ---- PV-02 -----------------------------------------------------------------------------------------


def label(pmax=100, vmp=18.0, imp=5.56, voc=21.6, isc=6.0):
    return facts(pmax_w=pmax, vmp_v=vmp, imp_a=imp, voc_v=voc, isc_a=isc)


def test_pv02_consistent_label_is_possible():
    x = pv02_electrical(label(), BOUNDS)
    assert x.status == Status.POSSIBLE and x.reason is None
    assert x.margin == pytest.approx(100 / (21.6 * 6.0) / 0.86, abs=1e-4)


def test_pv02_voc_times_isc_label_is_named():
    x = pv02_electrical(label(pmax=129.6), BOUNDS)
    assert (x.status, x.reason) == (Status.INCONSISTENT, "voc-isc-label")


@pytest.mark.parametrize(
    ("ff", "status", "reason"),
    [
        (0.86, Status.POSSIBLE, None),
        (0.87, Status.INCONSISTENT, "ff-above-record"),
        (0.969, Status.INCONSISTENT, "ff-above-record"),
        (0.97, Status.INCONSISTENT, "voc-isc-label"),
        (0.65, Status.POSSIBLE, "ff-below-typical"),
    ],
)
def test_pv02_fill_factor_edges(ff, status, reason):
    x = pv02_electrical(facts(pmax_w=ff * 100, voc_v=10, isc_a=10), BOUNDS)
    assert (x.status, x.reason) == (status, reason)


def test_pv02_vmp_imp_must_give_pmax():
    x = pv02_electrical(label(pmax=100, vmp=18.0, imp=6.0 * 0.9), BOUNDS)  # 97.2 W: 2.8% gap
    assert x.status == Status.POSSIBLE
    y = pv02_electrical(label(pmax=120, vmp=18.0, imp=5.56), BOUNDS)  # 100 W vs 120 W, FF 0.93
    assert y.status == Status.INCONSISTENT
    z = pv02_electrical(facts(pmax_w=120, vmp_v=18.0, imp_a=5.56), BOUNDS)
    assert (z.status, z.reason) == (Status.INCONSISTENT, "vmp-imp-mismatch")


def test_pv02_tolerance_edge():
    ok = pv02_electrical(facts(pmax_w=100, vmp_v=21.0, imp_a=5.0), BOUNDS)  # 105 W, exactly 5%
    assert ok.status == Status.POSSIBLE
    bad = pv02_electrical(facts(pmax_w=100, vmp_v=21.2, imp_a=5.0), BOUNDS)  # 106 W
    assert (bad.status, bad.reason) == (Status.INCONSISTENT, "vmp-imp-mismatch")


def test_pv02_working_point_outside_the_curve():
    x = pv02_electrical(label(pmax=100, vmp=20.0, imp=5.0, voc=19.0, isc=7.0), BOUNDS)
    assert (x.status, x.reason) == (Status.INCONSISTENT, "mpp-outside-iv")


def test_pv02_needs_some_electrical_values():
    assert pv02_electrical(facts(pmax_w=100), BOUNDS) is None
    assert pv02_electrical(facts(voc_v=21, isc_a=6), BOUNDS) is None


@pure
@given(ff=st.floats(0.97, 1.5), voc=st.floats(5, 60), isc=st.floats(0.5, 20))
def test_pv02_any_pmax_near_voc_times_isc_is_flagged(ff, voc, isc):
    x = pv02_electrical(facts(pmax_w=ff * voc * isc, voc_v=voc, isc_a=isc), BOUNDS)
    assert x.status == Status.INCONSISTENT


@pure
@given(
    voc=st.floats(10, 60),
    isc=st.floats(1, 20),
    vfrac=st.floats(0.75, 0.88),
    ifrac=st.floats(0.88, 0.97),
)
def test_pv02_a_physical_label_is_never_flagged(voc, isc, vfrac, ifrac):
    vmp, imp = voc * vfrac, isc * ifrac
    x = pv02_electrical(facts(pmax_w=vmp * imp, vmp_v=vmp, imp_a=imp, voc_v=voc, isc_a=isc), BOUNDS)
    assert x.status == Status.POSSIBLE


# ---- PV-03 / PV-04 ---------------------------------------------------------------------------------


def test_pv03_cells_that_fit():
    x = pv03_cells(
        facts(cells=36, cell_length_mm=125, cell_width_mm=125, length_mm=1200, width_mm=540), BOUNDS
    )
    assert x.status == Status.POSSIBLE and x.margin < 1


def test_pv03_cells_bigger_than_panel():
    x = pv03_cells(
        facts(cells=72, cell_length_mm=182, cell_width_mm=182, length_mm=1000, width_mm=500), BOUNDS
    )
    assert (x.status, x.reason) == (Status.INCONSISTENT, "cells-exceed-panel")


def test_pv03_needs_cell_size():
    assert pv03_cells(facts(cells=36, length_mm=1200, width_mm=540), BOUNDS) is None
    x = pv03_cells(facts(cells=36, cell_length_mm=125, cell_width_mm=125), BOUNDS)
    assert x.reason == "missing-input"


def test_pv04_without_a_sourced_range_is_unverifiable():
    x = pv04_mass(facts(mass_kg=12, length_mm=1491, width_mm=699), BOUNDS)
    assert (x.status, x.reason) == (Status.UNVERIFIABLE, "no-sourced-limit")
    assert "11.51 kg/m2" in x.substitution


@pytest.mark.parametrize(("kg", "reason"), [(2.0, "light-for-glass"), (12.0, None), (30.0, "heavy-for-size")])
def test_pv04_with_a_range_stays_soft(kg, reason):
    b = plus(panel_kg_per_m2_min=(8.0, "kg/m2", "typical"), panel_kg_per_m2_max=(16.0, "kg/m2", "typical"))
    x = pv04_mass(facts(mass_kg=kg, length_mm=1000, width_mm=1000), b)
    assert x.reason == reason
    assert x.status in {Status.POSSIBLE, Status.UNVERIFIABLE}


def test_check_panel_runs_only_rules_with_inputs():
    got = check_panel(square(200, 1000.0, vmp_v=18, imp_a=11.1), BOUNDS)
    assert [x.rule_id for x in got] == ["PV-01", "PV-02"]
