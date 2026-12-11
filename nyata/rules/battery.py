"""Battery rules BT-01..BT-04 (product plan section 5.2). Pure functions: facts + limits in, Finding out.

A rule returns None when the listing does not state the number it checks (nothing to judge).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from nyata import config
from nyata.rules.common import Facts, fmt, limit, ratio
from nyata.rules.findings import make, missing_input, no_sourced_limit
from nyata.schema import Finding, Status


def chemistry(f: Facts) -> str | None:
    """Canonical chemistry key (config/chemistry.json), or None when not stated or not known."""
    word = f.text("chemistry")
    return None if word is None else config.load("chemistry")["aliases"].get(word)


def pack_voltages(f: Facts, bounds: Mapping[str, Any] | None = None) -> list[float]:
    """Voltages a pack labelled V may really have. Lithium packs are a whole number of cells, so a
    '12 V' LFP pack is 4 x 3.2 = 12.8 V. We take the smallest cell count that reaches the label, and one
    more when a whole-volt label is already a whole number of cells (48 V LFP is sold as 15 or 16 cells)."""
    v = f.num("nominal_v")
    out = [v]
    chem = chemistry(f)
    cell = limit(f"{chem}_nominal_cell_v", bounds) if chem else None
    if cell is not None:
        n = v / cell.value
        counts = {math.ceil(n - 1e-9)}
        if abs(n - round(n)) < 1e-9 and v == int(v):
            counts.add(round(n) + 1)
        out += sorted(c * cell.value for c in counts if c * cell.value != v)
    return out


def bt01_energy(f: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Stated Wh against nominal V x Ah."""
    if f.num("energy_wh") is None:
        return None
    rid, claim = "BT-01", "stated energy matches voltage x capacity"
    formula = "Wh = nominal V x Ah"
    if miss := f.missing("nominal_v", "capacity_ah"):
        return missing_input(rid, claim, formula, miss, [f.used("energy_wh")])
    inputs = [f.used("energy_wh"), f.used("nominal_v"), f.used("capacity_ah")]
    wh, ah = f.num("energy_wh"), f.num("capacity_ah")
    best_v = min(pack_voltages(f, bounds), key=lambda v: abs(wh - v * ah))
    gap = abs(wh - best_v * ah) / (best_v * ah)
    sub = (
        f"{fmt(best_v)} V x {fmt(ah)} Ah = {fmt(best_v * ah, 1)} Wh; "
        f"stated {fmt(wh)} Wh ({fmt(gap * 100, 1)}% gap)"
    )
    tol = limit("battery_capacity_tolerance", bounds)
    if tol is None:
        return no_sourced_limit(rid, claim, formula, sub, ["battery_capacity_tolerance"], inputs)
    if gap > tol.value:
        return make(
            rid,
            Status.INCONSISTENT,
            claim,
            formula,
            sub,
            inputs=inputs,
            bound=tol.ref(),
            margin=ratio(gap, tol.value),
            reason="wh-not-v-times-ah",
        )
    return make(
        rid,
        Status.POSSIBLE,
        claim,
        formula,
        sub,
        inputs=inputs,
        bound=tol.ref(),
        margin=ratio(gap, tol.value),
    )


def _energy(f: Facts) -> tuple[float, str, list]:
    if f.num("energy_wh") is not None:
        return f.num("energy_wh"), f"{fmt(f.num('energy_wh'))} Wh", [f.used("energy_wh")]
    wh = f.num("nominal_v") * f.num("capacity_ah")
    return (
        wh,
        f"{fmt(f.num('nominal_v'))} V x {fmt(f.num('capacity_ah'))} Ah = {fmt(wh, 1)} Wh",
        [f.used("nominal_v"), f.used("capacity_ah")],
    )


def _density(
    rid: str,
    claim: str,
    formula: str,
    value: float,
    unit: str,
    sub: str,
    inputs: list,
    chem: str | None,
    suffix: str,
    bounds,
) -> Finding:
    """Shared band check for BT-02 (Wh/kg) and BT-03 (Wh/L): typical -> Unverifiable, hard -> Impossible."""
    if chem is None:
        hards = [
            limit(f"{c}_{suffix}_hard", bounds) for c in set(config.load("chemistry")["aliases"].values())
        ]
        hards = [h for h in hards if h is not None]
        top = max(hards, key=lambda h: h.value, default=None)
        if top is not None and value > top.value:
            return make(
                rid,
                Status.IMPOSSIBLE,
                claim,
                formula,
                f"{sub} > {fmt(top.value)} {unit}",
                inputs=inputs,
                bound=top.ref(),
                margin=ratio(value, top.value),
                reason="above-every-chemistry",
            )
        return make(rid, Status.UNVERIFIABLE, claim, formula, sub, inputs=inputs, reason="unknown-chemistry")
    typ, hard = limit(f"{chem}_{suffix}_typical", bounds), limit(f"{chem}_{suffix}_hard", bounds)
    if typ is None or hard is None:
        gone = [
            n for n, v in ((f"{chem}_{suffix}_typical", typ), (f"{chem}_{suffix}_hard", hard)) if v is None
        ]
        return no_sourced_limit(rid, claim, formula, sub, gone, inputs)
    if value > hard.value:
        return make(
            rid,
            Status.IMPOSSIBLE,
            claim,
            formula,
            f"{sub} > {fmt(hard.value)} {unit}",
            inputs=inputs,
            bound=hard.ref(),
            margin=ratio(value, hard.value),
            reason="above-hard",
        )
    if value > typ.value:
        return make(
            rid,
            Status.UNVERIFIABLE,
            claim,
            formula,
            f"{sub} > {fmt(typ.value)} {unit}",
            inputs=inputs,
            bound=typ.ref(),
            margin=ratio(value, typ.value),
            reason="above-typical",
        )
    return make(
        rid,
        Status.POSSIBLE,
        claim,
        formula,
        f"{sub} <= {fmt(typ.value)} {unit}",
        inputs=inputs,
        bound=typ.ref(),
        margin=ratio(value, typ.value),
    )


def bt02_gravimetric(f: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Energy per kilogram against the chemistry's typical and hard ceilings."""
    if f.num("mass_kg") is None:
        return None
    rid, claim = "BT-02", "energy for this weight"
    formula = "Wh/kg = energy / mass"
    if f.num("energy_wh") is None and (miss := f.missing("nominal_v", "capacity_ah")):
        return missing_input(rid, claim, formula, ["energy_wh or " + " and ".join(miss)], [f.used("mass_kg")])
    wh, wh_text, inputs = _energy(f)
    inputs.append(f.used("mass_kg"))
    kg = f.num("mass_kg")
    sub = f"{wh_text} / {fmt(kg)} kg = {fmt(wh / kg, 1)} Wh/kg"
    return _density(rid, claim, formula, wh / kg, "Wh/kg", sub, inputs, chemistry(f), "wh_per_kg", bounds)


def bt03_volumetric(f: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Energy per litre of the case. No limit has a strong source yet (ADR 0002): Unverifiable."""
    if not f.has("length_mm", "width_mm", "height_mm"):
        return None
    if f.num("energy_wh") is None and not f.has("nominal_v", "capacity_ah"):
        return None
    rid, claim = "BT-03", "energy for this case size"
    formula = "Wh/L = energy / (length x width x height)"
    wh, wh_text, inputs = _energy(f)
    inputs += [f.used("length_mm"), f.used("width_mm"), f.used("height_mm")]
    litres = f.num("length_mm") * f.num("width_mm") * f.num("height_mm") / 1e6
    sub = f"{wh_text} / {fmt(litres, 2)} L = {fmt(wh / litres, 1)} Wh/L"
    return _density(
        rid, claim, formula, wh / litres, "Wh/L", sub, inputs, chemistry(f), "wh_per_litre", bounds
    )


def bt04_discharge(f: Facts, inverter: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Can the battery feed the inverter at its continuous rating? I = P / (V x efficiency)."""
    p = inverter.num("continuous_w")
    if p is None or not any(f.num(k) for k in ("nominal_v", "capacity_ah", "max_continuous_discharge_a")):
        return None
    rid, claim = "BT-04", "battery can feed the inverter"
    formula = "I = inverter continuous W / (battery V x inverter efficiency)"
    if miss := f.missing("nominal_v"):
        return missing_input(rid, claim, formula, miss, [inverter.used("continuous_w")])
    inputs = [inverter.used("continuous_w"), f.used("nominal_v")]
    eff = limit("inverter_efficiency_dc", bounds)
    if eff is None:
        return no_sourced_limit(rid, claim, formula, "", ["inverter_efficiency_dc"], inputs)
    v = f.num("nominal_v")
    amps = p / (v * eff.value)
    sub = f"{fmt(p)} W / ({fmt(v)} V x {fmt(eff.value)}) = {fmt(amps, 1)} A"
    bms = f.num("max_continuous_discharge_a")
    if bms is not None:
        inputs.append(f.used("max_continuous_discharge_a"))
        if amps > bms:
            return make(
                rid,
                Status.UNSUPPORTED,
                claim,
                formula,
                f"{sub} > BMS {fmt(bms)} A",
                inputs=inputs,
                margin=ratio(amps, bms),
                reason="above-bms",
            )
        return make(
            rid,
            Status.POSSIBLE,
            claim,
            formula,
            f"{sub} <= BMS {fmt(bms)} A",
            inputs=inputs,
            margin=ratio(amps, bms),
        )
    chem = chemistry(f)
    if chem is None:
        return make(rid, Status.UNVERIFIABLE, claim, formula, sub, inputs=inputs, reason="unknown-chemistry")
    c_name = f"{chem}_continuous_c_rate"
    c_rate = limit(c_name, bounds)
    if c_rate is None:
        return no_sourced_limit(rid, claim, formula, f"{sub}; no BMS current stated", [c_name], inputs)
    if miss := f.missing("capacity_ah"):
        return missing_input(rid, claim, formula, miss, inputs)
    inputs.append(f.used("capacity_ah"))
    cap = c_rate.value * f.num("capacity_ah")
    sub = f"{sub}; {fmt(c_rate.value)} C x {fmt(f.num('capacity_ah'))} Ah = {fmt(cap, 1)} A"
    ref = c_rate.ref(value=cap, unit="A")
    if amps > cap:
        # The C-rate is a typical value, not a hard limit: ask for the BMS current instead of accusing.
        return make(
            rid,
            Status.UNVERIFIABLE,
            claim,
            formula,
            sub,
            inputs=inputs,
            bound=ref,
            margin=ratio(amps, cap),
            reason="above-typical-c-rate",
        )
    return make(rid, Status.POSSIBLE, claim, formula, sub, inputs=inputs, bound=ref, margin=ratio(amps, cap))


def check_battery(
    f: Facts, inverter: Facts | None = None, bounds: Mapping[str, Any] | None = None
) -> list[Finding]:
    out = [bt01_energy(f, bounds), bt02_gravimetric(f, bounds), bt03_volumetric(f, bounds)]
    if inverter is not None:
        out.append(bt04_discharge(f, inverter, bounds))
    return [x for x in out if x is not None]
