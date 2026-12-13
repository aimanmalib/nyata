"""A use stated in days ('2 hari', '2 days') turned into hours by code, never by the reader (ADR 0024)."""

from __future__ import annotations

from nyata import config
from nyata.rules.common import Fact
from nyata.schema import Claim


def hours_from_days(claims: list[Claim]) -> Fact | None:
    """A use stated in days ('2 hari') with no hours: hours = days x hours_per_day (config/llm.json).

    Code does the conversion, not the reader (ADR 0024). The fact cites the days claim as its input."""
    usage = {c.field: c for c in claims if c.component == "usage"}
    days = usage.get("days")
    if days is None or "hours" in usage or isinstance(days.value, str) or days.value <= 0:
        return None
    hpd = float(config.llm()["usage_parser"]["hours_per_day"])
    return Fact(days.value * hpd, "h", days.id)
