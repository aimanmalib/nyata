"""The rule engine: one listing's claims in, every applicable finding out, in a fixed order.

Panel, battery, inverter, controller, then kit rules. Pure and deterministic; the language model never
calls or overrides it (ADR 0003).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from nyata import config
from nyata.rules.battery import check_battery
from nyata.rules.common import Fact, Facts
from nyata.rules.controller import check_controller
from nyata.rules.inverter import check_inverter
from nyata.rules.kit import Parts, check_kit
from nyata.rules.panel import check_panel
from nyata.schema import Claim, Finding

COMPONENTS = ("panel", "battery", "inverter", "controller", "kit", "usage")


def hours_from_days(claims: list[Claim]) -> Fact | None:
    """A use stated in days ('2 hari') with no hours: hours = days x hours_per_day (config/llm.json).

    Code does the conversion, not the reader (ADR 0024). The fact cites the days claim as its input."""
    usage = {c.field: c for c in claims if c.component == "usage"}
    days = usage.get("days")
    if days is None or "hours" in usage or isinstance(days.value, str) or days.value <= 0:
        return None
    hpd = float(config.llm()["usage_parser"]["hours_per_day"])
    return Fact(days.value * hpd, "h", days.id)


def parts(claims: Iterable[Claim]) -> Parts:
    claims = list(claims)
    out = {c: Facts.from_claims(claims, c) for c in COMPONENTS}
    if hours := hours_from_days(claims):
        usage = {c.field: Fact(c.value, c.unit, c.id) for c in claims if c.component == "usage"}
        out["usage"] = Facts({**usage, "hours": hours})
    return Parts(**out)


def check_parts(p: Parts, bounds: Mapping[str, Any] | None = None) -> list[Finding]:
    return (
        check_panel(p.panel, bounds)
        + check_battery(p.battery, p.inverter, bounds)
        + check_inverter(p.inverter, bounds, p.battery)
        + check_controller(p.controller, p.panel, p.kit, p.battery, bounds)
        + check_kit(p, bounds)
    )


def check_claims(claims: Iterable[Claim], bounds: Mapping[str, Any] | None = None) -> list[Finding]:
    """Every finding for one listing's claims."""
    return check_parts(parts(claims), bounds)
