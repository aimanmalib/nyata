"""Deterministic physics rules. The language model never calls or overrides these (ADR 0003)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from nyata.rules.battery import check_battery
from nyata.rules.common import Facts
from nyata.rules.panel import check_panel
from nyata.schema import Claim, Finding


def check_claims(claims: Iterable[Claim], bounds: Mapping[str, Any] | None = None) -> list[Finding]:
    """Panel and battery findings for one listing's claims."""
    claims = list(claims)
    panel = Facts.from_claims(claims, "panel")
    battery = Facts.from_claims(claims, "battery")
    inverter = Facts.from_claims(claims, "inverter")
    return check_panel(panel, bounds) + check_battery(battery, inverter, bounds)
