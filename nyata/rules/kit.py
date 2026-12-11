"""Kit rules KT-01..KT-05 (product plan section 5.3): what a whole set can deliver against what it promises.

Sunlight (peak sun hours) and the coldest morning are inputs here; the location lookup that fills them
arrives later and passes them in as labelled assumption claims. Every reading is the one kindest to the
seller (ADR 0005), so a shortfall the card shows is a floor, not a guess.

KT-01 (daily yield) and KT-02 (load energy) are estimates that KT-03 builds on. They give a finding of
their own only when the listing states a number they can test, or when the input is unknown.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from nyata import config
from nyata.rules.battery import chemistry
from nyata.rules.common import Facts, fmt, limit, ratio
from nyata.rules.controller import array, controller_type, mppt_cap_w
from nyata.rules.findings import make, missing_input, no_sourced_limit
from nyata.schema import Finding, InputUsed, Status


@dataclass(frozen=True)
class Estimate:
    wh: float
    text: str
    inputs: list[InputUsed] = field(default_factory=list)


@dataclass(frozen=True)
class Parts:
    """One listing's facts, by component."""

    panel: Facts
    battery: Facts
    inverter: Facts
    controller: Facts
    kit: Facts
    usage: Facts


def _record_panel_w(p: Parts, bounds) -> float | None:
    """Most a panel of the stated size could give: certified record efficiency x area x STC sun."""
    if not p.panel.has("length_mm", "width_mm"):
        return None
    area = p.panel.num("length_mm") / 1000 * p.panel.num("width_mm") / 1000
    g, big = limit("stc_irradiance", bounds), limit("eta_large_module_min_area", bounds)
    rec = limit("eta_certified_max_large" if big and area >= big.value else "eta_certified_max", bounds)
    return None if g is None or rec is None else rec.value * area * g.value


def kt01_daily_yield(p: Parts, bounds: Mapping[str, Any] | None = None) -> Estimate | Finding | None:
    """Daily yield = valid array W x peak sun hours x performance ratio.

    Valid array W = min(stated, the PV-01 record for the panel size, the CC-01 MPPT harvest cap)."""
    if p.panel.num("pmax_w") is None:
        return None
    rid, claim = "KT-01", "daily energy from the panels"
    formula = "Wh/day = min(array W, PV-01 cap, CC-01 cap) x peak sun hours x performance ratio"
    arr = array(p.kit)
    inputs = [p.panel.used("pmax_w"), *arr.inputs]
    if miss := p.kit.missing("peak_sun_hours"):
        return missing_input(rid, claim, formula, miss, inputs)
    inputs.append(p.kit.used("peak_sun_hours"))
    pr_name = f"performance_ratio_{controller_type(p.controller) or 'unknown'}"
    pr = limit(pr_name, bounds)
    if pr is None:
        return no_sourced_limit(rid, claim, formula, arr.text, [pr_name], inputs)
    watts = p.panel.num("pmax_w") * arr.count
    caps = [(watts, f"{fmt(p.panel.num('pmax_w'))} W x {arr.count}")]
    if (rec := _record_panel_w(p, bounds)) is not None:
        caps.append((rec * arr.count, "PV-01 record cap"))
    if (cap := mppt_cap_w(p.controller, p.battery, bounds)) is not None:
        caps.append((cap, "CC-01 harvest cap"))
    valid, why = min(caps, key=lambda c: c[0])
    psh = p.kit.num("peak_sun_hours")
    wh = valid * psh * pr.value
    text = f"{fmt(valid, 1)} W ({why}) x {fmt(psh)} h x {fmt(pr.value)} ({pr_name}) = {fmt(wh, 1)} Wh/day"
    return Estimate(wh, text, inputs)


def kt01_stated_yield(p: Parts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """A stated daily output is tested against the yield estimate."""
    if p.kit.num("daily_yield_wh") is None:
        return None
    est = kt01_daily_yield(p, bounds)
    rid, claim = "KT-01", "stated daily energy"
    formula = "stated Wh/day <= min(array W, caps) x peak sun hours x performance ratio"
    if est is None:
        return missing_input(rid, claim, formula, ["pmax_w"], [p.kit.used("daily_yield_wh")])
    if isinstance(est, Finding):
        return est
    stated = p.kit.num("daily_yield_wh")
    inputs = [p.kit.used("daily_yield_wh"), *est.inputs]
    sub = f"{est.text}; stated {fmt(stated)} Wh/day"
    status, reason = (
        (Status.UNSUPPORTED, "yield-above-estimate") if stated > est.wh else (Status.POSSIBLE, None)
    )
    return make(rid, status, claim, formula, sub, inputs=inputs, margin=ratio(stated, est.wh), reason=reason)


def load_entry(u: Facts) -> tuple[str, Mapping[str, Any]] | None:
    loads = config.load("loads")
    key = loads.get("aliases", {}).get(u.text("load") or "")
    entry = loads["loads"].get(key) if key else None
    if not isinstance(entry, Mapping) or not str(entry.get("source_url", "")).startswith("https://"):
        return None
    return key, entry


def kt02_load_energy(p: Parts, bounds: Mapping[str, Any] | None = None) -> Estimate | Finding | None:
    """Energy the promised use needs: load W x duty cycle x hours (config/loads.json)."""
    u = p.usage
    if u.num("hours") is None or (u.text("load") is None and u.num("load_w") is None):
        return None
    rid, claim = "KT-02", "energy the promised use needs"
    formula = "Wh = load W x duty cycle x hours"
    hours = u.num("hours")
    if u.num("load_w") is not None:
        w = u.num("load_w")
        return Estimate(
            w * hours,
            f"{fmt(w)} W x {fmt(hours)} h = {fmt(w * hours, 1)} Wh",
            [u.used("load_w"), u.used("hours")],
        )
    found = load_entry(u)
    if found is None:
        return make(
            rid,
            Status.UNVERIFIABLE,
            claim,
            formula,
            f"load '{u.text('load')}'",
            inputs=[u.used("hours")],
            reason="unknown-load",
        )
    key, e = found
    w, duty = float(e["watts"]), float(e["duty_cycle"])
    wh = w * duty * hours
    text = f"{key}: {fmt(w)} W x {fmt(duty)} x {fmt(hours)} h = {fmt(wh, 1)} Wh"
    return Estimate(wh, text, [u.used("hours")])


def _usable_battery(p: Parts, bounds) -> Estimate | None:
    b = p.battery
    if b.num("energy_wh") is not None:
        wh, wh_text, inputs = b.num("energy_wh"), f"{fmt(b.num('energy_wh'))} Wh", [b.used("energy_wh")]
    elif b.has("nominal_v", "capacity_ah"):
        wh = b.num("nominal_v") * b.num("capacity_ah")
        wh_text = f"{fmt(b.num('nominal_v'))} V x {fmt(b.num('capacity_ah'))} Ah"
        inputs = [b.used("nominal_v"), b.used("capacity_ah")]
    else:
        return None
    chem = chemistry(b)
    names = (
        [f"{chem}_usable_dod"]
        if chem
        else [f"{c}_usable_dod" for c in set(config.load("chemistry")["aliases"].values())]
    )
    dods = [d for d in (limit(n, bounds) for n in names) if d is not None]
    if not dods:
        return None
    dod = max(dods, key=lambda d: d.value)
    usable = wh * dod.value
    return Estimate(usable, f"{wh_text} x {fmt(dod.value)} ({dod.name}) = {fmt(usable, 1)} Wh", inputs)


def kt03_usage(p: Parts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """Can the set run the promised load for the promised hours? Need against what it can supply."""
    need = kt02_load_energy(p, bounds)
    if need is None:
        return None
    if isinstance(need, Finding):
        return need
    rid, claim = "KT-03", "the set runs the promised load for the promised hours"
    formula = (
        "need Wh <= supply Wh (night: min(yield, usable battery); day: yield; unstated: yield + battery)"
    )
    y = kt01_daily_yield(p, bounds)
    y = y if isinstance(y, Estimate) else None
    bat = _usable_battery(p, bounds)
    if y is None and bat is None:
        return missing_input(rid, claim, formula, ["panel and sun hours, or battery"], need.inputs)
    period = p.usage.text("period")
    inputs = list(need.inputs) + (y.inputs if y else []) + (bat.inputs if bat else [])
    parts = (
        [f"need {need.text}"] + ([f"yield {y.text}"] if y else []) + ([f"battery {bat.text}"] if bat else [])
    )
    if period == "night" and bat is not None:
        supply = min(bat.wh, y.wh) if y else bat.wh
        how = "night: min(yield, battery)" if y else "night: battery"
    elif period == "day" and y is not None:
        supply, how = y.wh, "day: yield"
    else:
        supply, how = (y.wh if y else 0) + (bat.wh if bat else 0), "yield + battery"
    sub = "; ".join(parts) + f"; supply ({how}) = {fmt(supply, 1)} Wh"
    if supply <= 0 or need.wh > supply:
        short = need.wh / supply if supply > 0 else None
        tail = f"; short x{fmt(short, 1)}" if short else ""
        return make(
            rid,
            Status.UNSUPPORTED,
            claim,
            formula,
            sub + tail,
            inputs=inputs,
            margin=round(short, 4) if short else None,
            reason="shortfall",
        )
    return make(rid, Status.POSSIBLE, claim, formula, sub, inputs=inputs, margin=ratio(need.wh, supply))


def kt04_surge(p: Parts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """A motor load's start-up power must fit the inverter's peak rating."""
    found = load_entry(p.usage)
    if found is None or (p.inverter.num("peak_w") is None and p.inverter.num("continuous_w") is None):
        return None
    key, e = found
    rid, claim = "KT-04", "inverter can start the promised load"
    formula = "load W x surge factor <= inverter peak W"
    if miss := p.inverter.missing("peak_w"):
        return missing_input(rid, claim, formula, miss, [p.inverter.used("continuous_w")])
    inputs = [p.inverter.used("peak_w")]
    if not isinstance(e.get("surge_factor"), (int, float)) or isinstance(e.get("surge_factor"), bool):
        return no_sourced_limit(
            rid, claim, formula, f"{key}: {fmt(float(e['watts']))} W", [f"loads.{key}.surge_factor"], inputs
        )
    surge = float(e["watts"]) * float(e["surge_factor"])
    peak = p.inverter.num("peak_w")
    w, k = float(e["watts"]), float(e["surge_factor"])
    sub = f"{key}: {fmt(w)} W x {fmt(k)} = {fmt(surge, 1)} W; peak {fmt(peak)} W"
    if surge > peak:
        return make(
            rid,
            Status.UNSUPPORTED,
            claim,
            formula,
            sub,
            inputs=inputs,
            margin=ratio(surge, peak),
            reason="surge-above-peak",
        )
    return make(rid, Status.POSSIBLE, claim, formula, sub, inputs=inputs, margin=ratio(surge, peak))


def kt05_headline(p: Parts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """'Solar Kit N W': N should be the panel watts. When N is really another part's number, say so,
    with the most generous reading spelled out."""
    head = p.kit.num("headline_w")
    if head is None or p.panel.num("pmax_w") is None:
        return None
    rid, claim = "KT-05", "headline watts are the panel watts"
    formula = "headline W ~ panel W x count"
    arr = array(p.kit)
    panels = p.panel.num("pmax_w") * arr.count
    inputs = [p.kit.used("headline_w"), p.panel.used("pmax_w"), *arr.inputs]
    share, one = fmt(panels / head * 100, 1), fmt(p.panel.num("pmax_w"))
    sub = f"headline {fmt(head)} W; panels {one} W x {arr.count} = {fmt(panels)} W ({share}%)"
    tol = limit("pv_power_tolerance", bounds)
    if tol is None:
        return no_sourced_limit(rid, claim, formula, sub, ["pv_power_tolerance"], inputs)
    if head <= panels * (1 + tol.value):
        return make(
            rid,
            Status.POSSIBLE,
            claim,
            formula,
            sub,
            inputs=inputs,
            bound=tol.ref(),
            margin=ratio(head, panels),
        )
    others = [
        (p.inverter, "continuous_w", "inverter continuous"),
        (p.inverter, "peak_w", "inverter peak"),
        (p.battery, "energy_wh", "battery Wh"),
    ]
    for facts, name, label in others:
        v = facts.num(name)
        if v is not None and abs(head - v) <= v * tol.value:
            inputs.append(facts.used(name))
            return make(
                rid,
                Status.INCONSISTENT,
                claim,
                formula,
                f"{sub}; most generous reading: {fmt(head)} W is the {label} ({fmt(v)})",
                inputs=inputs,
                bound=tol.ref(),
                margin=ratio(head, panels),
                reason="headline-ambiguity",
            )
    return make(
        rid,
        Status.UNVERIFIABLE,
        claim,
        formula,
        sub,
        inputs=inputs,
        bound=tol.ref(),
        margin=ratio(head, panels),
        reason="headline-unexplained",
    )


def check_kit(p: Parts, bounds: Mapping[str, Any] | None = None) -> list[Finding]:
    out = [
        kt01_stated_yield(p, bounds),
        kt03_usage(p, bounds),
        kt04_surge(p, bounds),
        kt05_headline(p, bounds),
    ]
    y = kt01_daily_yield(p, bounds)
    if isinstance(y, Finding) and out[0] is None and isinstance(kt02_load_energy(p, bounds), Estimate):
        out.insert(0, y)  # the yield cannot be worked out: say which input is missing
    return [x for x in out if x is not None]
