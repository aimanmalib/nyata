"""Inverter rules IN-01 and IN-02 (product plan section 5.3). Pure functions: facts + limits in, Finding out.

A rule returns None when the listing does not state the number it checks (nothing to judge).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from nyata import config
from nyata.rules.common import Facts, fmt, limit, ratio
from nyata.rules.findings import make, missing_input, no_sourced_limit
from nyata.schema import Finding, Status


def connection(f: Facts) -> str | None:
    """Canonical connection key (config/connections.json), or None when not stated or not known."""
    word = f.text("connection")
    return None if word is None else config.load("connections")["aliases"].get(word)


def in01_peak_as_rated(f: Facts, bounds: Mapping[str, Any] | None = None) -> Finding | None:
    """The headline watts should be the continuous rating, not the short surge (peak) figure."""
    head, cont = f.num("headline_w"), f.num("continuous_w")
    if head is None or cont is None:
        return None
    rid, claim = "IN-01", "headline watts are the continuous rating"
    formula = "headline W = continuous W"
    inputs = [f.used("headline_w"), f.used("continuous_w")]
    peak = f.num("peak_w")
    if peak is not None:
        inputs.append(f.used("peak_w"))
    sub = f"headline {fmt(head)} W; continuous {fmt(cont)} W"
    if head <= cont:
        return make(rid, Status.POSSIBLE, claim, formula, f"{sub}; headline <= continuous", inputs=inputs)
    if peak is not None and head == peak:
        return make(
            rid,
            Status.INCONSISTENT,
            claim,
            formula,
            f"{sub}; headline = peak {fmt(peak)} W",
            inputs=inputs,
            margin=ratio(head, cont),
            reason="peak-as-rated",
        )
    return make(
        rid,
        Status.INCONSISTENT,
        claim,
        formula,
        f"{sub}; headline > continuous",
        inputs=inputs,
        margin=ratio(head, cont),
        reason="headline-above-continuous",
    )


def in02_dc_current(
    f: Facts, bounds: Mapping[str, Any] | None = None, battery: Facts | None = None
) -> Finding | None:
    """Battery-side current at the continuous rating: I = P / (V x efficiency). A car accessory socket
    cannot carry it when it is above the socket's rating."""
    p = f.num("continuous_w")
    if p is None:
        return None
    rid, claim = "IN-02", "battery current at full continuous load"
    formula = "I = continuous W / (battery V x inverter efficiency)"
    if f.num("battery_v") is not None:
        v, v_used = f.num("battery_v"), f.used("battery_v")
    elif battery is not None and battery.num("nominal_v") is not None:
        v, v_used = battery.num("nominal_v"), battery.used("nominal_v")
    else:
        return missing_input(rid, claim, formula, ["battery_v"], [f.used("continuous_w")])
    inputs = [f.used("continuous_w"), v_used]
    eff = limit("inverter_efficiency_dc", bounds)
    if eff is None:
        return no_sourced_limit(rid, claim, formula, "", ["inverter_efficiency_dc"], inputs)
    amps = p / (v * eff.value)
    sub = f"{fmt(p)} W / ({fmt(v)} V x {fmt(eff.value)}) = {fmt(amps, 1)} A"
    if connection(f) != "accessory_socket":
        return make(rid, Status.POSSIBLE, claim, formula, sub, inputs=inputs, reason="cable-and-fuse")
    socket = limit("accessory_socket_max_a", bounds)
    if socket is None:
        return no_sourced_limit(rid, claim, formula, sub, ["accessory_socket_max_a"], inputs)
    if amps > socket.value:
        return make(
            rid,
            Status.IMPOSSIBLE,
            claim,
            formula,
            f"{sub} > socket {fmt(socket.value)} A",
            inputs=inputs,
            bound=socket.ref(),
            margin=ratio(amps, socket.value),
            reason="above-socket",
        )
    return make(
        rid,
        Status.POSSIBLE,
        claim,
        formula,
        f"{sub} <= socket {fmt(socket.value)} A",
        inputs=inputs,
        bound=socket.ref(),
        margin=ratio(amps, socket.value),
    )


def check_inverter(
    f: Facts, bounds: Mapping[str, Any] | None = None, battery: Facts | None = None
) -> list[Finding]:
    """Inverter findings. The battery's nominal voltage stands in when the inverter's is not stated."""
    out = [in01_peak_as_rated(f, bounds), in02_dc_current(f, bounds, battery)]
    return [x for x in out if x is not None]
