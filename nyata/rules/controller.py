"""Charge controller rules CC-01 and CC-02 (product plan section 5.3). Pure functions: facts + limits in,
Finding out. The panel array is the panel facts times the kit's panel count (one panel when not stated)
and series count (all in parallel when not stated, which is the lower voltage and so kinder to the seller).

A rule returns None when the listing does not state the number it checks (nothing to judge).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from nyata.rules.common import Facts, fmt, limit, ratio
from nyata.rules.findings import make, missing_input, no_sourced_limit
from nyata.schema import Finding, InputUsed, Status


@dataclass(frozen=True)
class Array:
    count: int
    series: int
    inputs: list[InputUsed]
    text: str

    @property
    def parallel(self) -> int:
        return max(1, self.count // self.series)


def array(kit: Facts) -> Array:
    count = int(kit.num("panel_count") or 1)
    series = int(kit.num("series_count") or 1)
    series = min(series, count)
    inputs = [kit.used(k) for k in ("panel_count", "series_count") if kit.num(k) is not None]
    text = f"{count} panel(s), {series} in series" + ("" if kit.num("series_count") else " (assumed)")
    return Array(count, series, inputs, text)


def controller_type(c: Facts) -> str | None:
    t = c.text("type")
    return t if t in {"pwm", "mppt"} else None


def battery_voltage(c: Facts, battery: Facts) -> tuple[float | None, list[InputUsed]]:
    if c.num("battery_v") is not None:
        return c.num("battery_v"), [c.used("battery_v")]
    if battery.num("nominal_v") is not None:
        return battery.num("nominal_v"), [battery.used("nominal_v")]
    return None, []


def mppt_cap_w(c: Facts, battery: Facts, bounds: Mapping[str, Any] | None = None) -> float | None:
    """Most an MPPT controller can push into the battery: rated A x battery V x charging factor."""
    v, _ = battery_voltage(c, battery)
    k = limit("mppt_charge_v_factor", bounds)
    if controller_type(c) != "mppt" or c.num("rated_current_a") is None or v is None or k is None:
        return None
    return c.num("rated_current_a") * v * k.value


def cc01_current(
    c: Facts, panel: Facts, kit: Facts, battery: Facts, bounds: Mapping[str, Any] | None = None
) -> Finding | None:
    """PWM: array Isc x 1.25 must fit the rating. MPPT: harvest is capped at rated A x battery V."""
    if c.num("rated_current_a") is None:
        return None
    if panel.num("pmax_w") is None and panel.num("isc_a") is None:
        return None
    rid, claim = "CC-01", "controller can take the panel current"
    kind = controller_type(c)
    arr = array(kit)
    inputs = [c.used("rated_current_a"), *arr.inputs]
    rated = c.num("rated_current_a")
    if kind is None:
        formula = "PWM: Isc x parallel x 1.25 <= rated A; MPPT: panel W <= rated A x battery V"
        return make(rid, Status.UNVERIFIABLE, claim, formula, arr.text, inputs=inputs, reason="unknown-type")
    if kind == "pwm":
        formula = "array Isc x safety factor <= controller rated A"
        if miss := panel.missing("isc_a"):
            return missing_input(rid, claim, formula, miss, inputs)
        safety = limit("pv_isc_safety_factor", bounds)
        inputs.append(panel.used("isc_a"))
        if safety is None:
            return no_sourced_limit(rid, claim, formula, arr.text, ["pv_isc_safety_factor"], inputs)
        need = panel.num("isc_a") * arr.parallel * safety.value
        sub = (
            f"{arr.text}: {fmt(panel.num('isc_a'))} A x {arr.parallel} x {fmt(safety.value)}"
            f" = {fmt(need, 1)} A"
        )
        if need > rated:
            return make(
                rid,
                Status.UNSUPPORTED,
                claim,
                formula,
                f"{sub} > {fmt(rated)} A",
                inputs=inputs,
                bound=safety.ref(),
                margin=ratio(need, rated),
                reason="pwm-undersized",
            )
        return make(
            rid,
            Status.POSSIBLE,
            claim,
            formula,
            f"{sub} <= {fmt(rated)} A",
            inputs=inputs,
            bound=safety.ref(),
            margin=ratio(need, rated),
        )
    formula = "harvest cap = rated A x battery V x charging factor; array W = panel W x count"
    v, v_inputs = battery_voltage(c, battery)
    if v is None or panel.num("pmax_w") is None:
        return missing_input(
            rid, claim, formula, (["battery_v"] if v is None else []) + panel.missing("pmax_w"), inputs
        )
    inputs += [*v_inputs, panel.used("pmax_w")]
    k = limit("mppt_charge_v_factor", bounds)
    if k is None:
        return no_sourced_limit(rid, claim, formula, arr.text, ["mppt_charge_v_factor"], inputs)
    cap = rated * v * k.value
    watts = panel.num("pmax_w") * arr.count
    sub = (
        f"cap = {fmt(rated)} A x {fmt(v)} V x {fmt(k.value)} = {fmt(cap, 1)} W; "
        f"array = {fmt(panel.num('pmax_w'))} W x {arr.count} = {fmt(watts)} W"
    )
    ref = k.ref(value=round(cap, 1), unit="W")
    if watts > cap:
        return make(
            rid,
            Status.UNSUPPORTED,
            claim,
            formula,
            f"{sub}; harvest capped at {fmt(cap, 0)} W",
            inputs=inputs,
            bound=ref,
            margin=ratio(watts, cap),
            reason="harvest-capped",
        )
    return make(rid, Status.POSSIBLE, claim, formula, sub, inputs=inputs, bound=ref, margin=ratio(watts, cap))


def cc02_voc(c: Facts, panel: Facts, kit: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Array open-circuit voltage on the coldest morning must stay under the controller's PV maximum."""
    vmax = c.num("max_pv_voc_v")
    if vmax is None or panel.num("voc_v") is None:
        return None
    rid, claim = "CC-02", "panel voltage stays under the controller maximum"
    formula = "Voc cold = Voc x series x (1 + coeff x (T_min - 25 C)) <= controller max PV V"
    arr = array(kit)
    inputs = [c.used("max_pv_voc_v"), panel.used("voc_v"), *arr.inputs]
    voc = panel.num("voc_v") * arr.series
    sub = f"{arr.text}: {fmt(panel.num('voc_v'))} V x {arr.series} = {fmt(voc, 1)} V at 25 C"
    if voc > vmax:
        return make(
            rid,
            Status.INCONSISTENT,
            claim,
            formula,
            f"{sub} > {fmt(vmax)} V",
            inputs=inputs,
            margin=ratio(voc, vmax),
            reason="voc-above-max",
        )
    t_min = kit.signed("min_ambient_c")
    if t_min is None:
        return missing_input(rid, claim, formula, ["min_ambient_c"], inputs)
    inputs.append(kit.used("min_ambient_c"))
    pct = panel.signed("temp_coeff_voc_pct_per_c")
    if pct is not None and pct < 0:
        coeff, inputs = pct / 100, [*inputs, panel.used("temp_coeff_voc_pct_per_c")]
    else:
        default = limit("voc_temp_coeff_default", bounds)
        if default is None:
            return no_sourced_limit(rid, claim, formula, sub, ["voc_temp_coeff_default"], inputs)
        coeff = default.value
    cold = voc * (1 + coeff * (t_min - 25))
    sub = f"{sub}; x (1 + {fmt(coeff, 5)} x ({fmt(t_min)} - 25)) = {fmt(cold, 1)} V"
    if cold > vmax:
        return make(
            rid,
            Status.INCONSISTENT,
            claim,
            formula,
            f"{sub} > {fmt(vmax)} V",
            inputs=inputs,
            margin=ratio(cold, vmax),
            reason="cold-voc-above-max",
        )
    return make(
        rid,
        Status.POSSIBLE,
        claim,
        formula,
        f"{sub} <= {fmt(vmax)} V",
        inputs=inputs,
        margin=ratio(cold, vmax),
    )


def check_controller(
    c: Facts, panel: Facts, kit: Facts, battery: Facts, bounds: Mapping[str, Any] | None = None
) -> list[Finding]:
    out = [cc01_current(c, panel, kit, battery, bounds), cc02_voc(c, panel, kit, bounds)]
    return [x for x in out if x is not None]
