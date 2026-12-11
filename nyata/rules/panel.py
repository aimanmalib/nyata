"""Panel rules PV-01..PV-04 (product plan section 5.1). Pure functions: facts + limits in, Finding out.

A rule returns None when the listing does not state the number it checks (nothing to judge).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from nyata.rules.common import Facts, fmt, limit, ratio
from nyata.rules.findings import make, missing_input, no_sourced_limit
from nyata.schema import Finding, Status


def _area_m2(f: Facts) -> float:
    return (f.num("length_mm") / 1000) * (f.num("width_mm") / 1000)


def pv01_efficiency(f: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Implied efficiency eta = Pmax / (area x STC irradiance) against the module records."""
    if f.num("pmax_w") is None:
        return None
    rid, claim = "PV-01", "rated power for this panel size"
    formula = "eta = Pmax / (length x width x G_stc)"
    if miss := f.missing("length_mm", "width_mm"):
        return missing_input(rid, claim, formula, miss, [f.used("pmax_w")])
    inputs = [f.used("pmax_w"), f.used("length_mm"), f.used("width_mm")]
    names = [
        "stc_irradiance",
        "eta_commercial_max",
        "eta_certified_max",
        "eta_certified_max_large",
        "eta_large_module_min_area",
        "eta_single_junction_limit",
    ]
    lim = {n: limit(n, bounds) for n in names}
    area = _area_m2(f)
    if lim["stc_irradiance"] is None:
        return no_sourced_limit(rid, claim, formula, f"area = {fmt(area, 4)} m2", ["stc_irradiance"], inputs)
    g = lim["stc_irradiance"].value
    p = f.num("pmax_w")
    eta = p / (area * g)
    sub = (
        f"{fmt(p)} / ({fmt(f.num('length_mm') / 1000)} x {fmt(f.num('width_mm') / 1000)} x {fmt(g)})"
        f" = {fmt(eta, 4)}"
    )
    if gone := [n for n, v in lim.items() if v is None]:
        return no_sourced_limit(rid, claim, formula, sub, gone, inputs)
    large = area >= lim["eta_large_module_min_area"].value
    record = lim["eta_certified_max_large" if large else "eta_certified_max"]
    common = lim["eta_commercial_max"]
    if eta > record.value:
        reason = "above-single-junction" if eta > lim["eta_single_junction_limit"].value else "above-record"
        return make(
            rid,
            Status.IMPOSSIBLE,
            claim,
            formula,
            f"{sub} > {fmt(record.value)}",
            inputs=inputs,
            bound=record.ref(),
            margin=ratio(eta, record.value),
            reason=reason,
        )
    if eta > common.value:
        return make(
            rid,
            Status.UNVERIFIABLE,
            claim,
            formula,
            f"{sub} > {fmt(common.value)}",
            inputs=inputs,
            bound=common.ref(),
            margin=ratio(eta, common.value),
            reason="record-class",
        )
    return make(
        rid,
        Status.POSSIBLE,
        claim,
        formula,
        f"{sub} <= {fmt(common.value)}",
        inputs=inputs,
        bound=common.ref(),
        margin=ratio(eta, common.value),
    )


def pv02_electrical(f: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Label consistency: Vmp x Imp close to Pmax, fill factor Pmax / (Voc x Isc) below the record."""
    p = f.num("pmax_w")
    mpp, oc = f.has("vmp_v", "imp_a"), f.has("voc_v", "isc_a")
    if p is None or not (mpp or oc):
        return None
    rid, claim = "PV-02", "electrical label values agree"
    formula = "FF = Pmax / (Voc x Isc); Vmp x Imp = Pmax within tolerance"
    inputs = [f.used("pmax_w")]
    parts: list[str] = []
    ff = None
    if oc:
        voc, isc = f.num("voc_v"), f.num("isc_a")
        inputs += [f.used("voc_v"), f.used("isc_a")]
        ff = p / (voc * isc)
        parts.append(f"FF = {fmt(p)} / ({fmt(voc)} x {fmt(isc)} = {fmt(voc * isc, 2)}) = {fmt(ff, 4)}")
    if mpp:
        vmp, imp = f.num("vmp_v"), f.num("imp_a")
        inputs += [f.used("vmp_v"), f.used("imp_a")]
        parts.append(f"Vmp x Imp = {fmt(vmp)} x {fmt(imp)} = {fmt(vmp * imp, 2)} W")
    sub = "; ".join(parts)

    def bad(reason: str, lim=None, margin=None) -> Finding:
        return make(
            rid,
            Status.INCONSISTENT,
            claim,
            formula,
            sub,
            inputs=inputs,
            bound=lim.ref() if lim else None,
            margin=margin,
            reason=reason,
        )

    needed = ["ff_label_is_voc_isc", "ff_max_silicon_module"] if oc else []
    needed += ["pv_power_tolerance"] if mpp else []
    lim = {n: limit(n, bounds) for n in needed + ["ff_typical_min"]}
    if gone := [n for n in needed if lim[n] is None]:
        return no_sourced_limit(rid, claim, formula, sub, gone, inputs)
    if ff is not None:
        if ff >= lim["ff_label_is_voc_isc"].value:
            return bad(
                "voc-isc-label", lim["ff_label_is_voc_isc"], ratio(ff, lim["ff_label_is_voc_isc"].value)
            )
        if ff > lim["ff_max_silicon_module"].value:
            return bad(
                "ff-above-record", lim["ff_max_silicon_module"], ratio(ff, lim["ff_max_silicon_module"].value)
            )
    if mpp and oc and (f.num("vmp_v") >= f.num("voc_v") or f.num("imp_a") >= f.num("isc_a")):
        return bad("mpp-outside-iv")
    if mpp:
        gap = abs(f.num("vmp_v") * f.num("imp_a") - p) / p
        tol = lim["pv_power_tolerance"]
        if gap > tol.value:
            return bad("vmp-imp-mismatch", tol, ratio(gap, tol.value))
    low = ff is not None and lim["ff_typical_min"] is not None and ff < lim["ff_typical_min"].value
    ref = lim["ff_max_silicon_module"] if oc else lim["pv_power_tolerance"]
    return make(
        rid,
        Status.POSSIBLE,
        claim,
        formula,
        sub,
        inputs=inputs,
        bound=ref.ref(),
        margin=ratio(ff, ref.value) if ff is not None else None,
        reason="ff-below-typical" if low else None,
    )


def pv03_cells(f: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Cell arithmetic: cell count x cell area cannot exceed the panel area."""
    if not f.has("cells", "cell_length_mm", "cell_width_mm"):
        return None
    rid, claim = "PV-03", "cells fit in the panel"
    formula = "cells x cell length x cell width <= panel length x panel width"
    if miss := f.missing("length_mm", "width_mm"):
        return missing_input(rid, claim, formula, miss, [f.used("cells")])
    n, cl, cw = f.num("cells"), f.num("cell_length_mm"), f.num("cell_width_mm")
    cells_m2 = n * cl * cw / 1e6
    panel_m2 = _area_m2(f)
    inputs = [f.used(k) for k in ("cells", "cell_length_mm", "cell_width_mm", "length_mm", "width_mm")]
    sub = f"{fmt(n)} x {fmt(cl)} mm x {fmt(cw)} mm = {fmt(cells_m2, 4)} m2; panel {fmt(panel_m2, 4)} m2"
    status = Status.INCONSISTENT if cells_m2 > panel_m2 else Status.POSSIBLE
    return make(
        rid,
        status,
        claim,
        formula,
        sub,
        inputs=inputs,
        margin=ratio(cells_m2, panel_m2),
        reason="cells-exceed-panel" if status == Status.INCONSISTENT else None,
    )


def pv04_mass(f: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Mass per area of a rigid glass module. Soft: never stronger than Unverifiable."""
    if f.num("mass_kg") is None:
        return None
    rid, claim = "PV-04", "panel weight for its size"
    formula = "kg/m2 = mass / (length x width)"
    if miss := f.missing("length_mm", "width_mm"):
        return missing_input(rid, claim, formula, miss, [f.used("mass_kg")])
    inputs = [f.used("mass_kg"), f.used("length_mm"), f.used("width_mm")]
    kgm2 = f.num("mass_kg") / _area_m2(f)
    sub = f"{fmt(f.num('mass_kg'))} / {fmt(_area_m2(f), 4)} = {fmt(kgm2, 2)} kg/m2"
    lo, hi = limit("panel_kg_per_m2_min", bounds), limit("panel_kg_per_m2_max", bounds)
    if lo is None or hi is None:
        gone = [n for n, v in (("panel_kg_per_m2_min", lo), ("panel_kg_per_m2_max", hi)) if v is None]
        return no_sourced_limit(rid, claim, formula, sub, gone, inputs)
    if kgm2 < lo.value:
        return make(
            rid,
            Status.UNVERIFIABLE,
            claim,
            formula,
            f"{sub} < {fmt(lo.value)}",
            inputs=inputs,
            bound=lo.ref(),
            margin=ratio(kgm2, lo.value),
            reason="light-for-glass",
        )
    if kgm2 > hi.value:
        return make(
            rid,
            Status.UNVERIFIABLE,
            claim,
            formula,
            f"{sub} > {fmt(hi.value)}",
            inputs=inputs,
            bound=hi.ref(),
            margin=ratio(kgm2, hi.value),
            reason="heavy-for-size",
        )
    return make(
        rid, Status.POSSIBLE, claim, formula, sub, inputs=inputs, bound=hi.ref(), margin=ratio(kgm2, hi.value)
    )


RULES = (pv01_efficiency, pv02_electrical, pv03_cells, pv04_mass)


def check_panel(f: Facts, bounds: Mapping[str, Any] | None = None) -> list[Finding]:
    return [x for rule in RULES if (x := rule(f, bounds)) is not None]
