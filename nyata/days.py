"""A use stated in days ('2 hari', '2 days') turned into hours by code, never by the reader (ADR 0024)."""

from __future__ import annotations

from nyata import config
from nyata.rules.common import Fact
from nyata.schema import Claim, Finding


def hours_from_days(claims: list[Claim]) -> Fact | None:
    """A use stated in days ('2 hari') with no hours: hours = days x hours_per_day (config/llm.json).

    Code does the conversion, not the reader (ADR 0024). The fact cites the days claim as its input."""
    usage = {c.field: c for c in claims if c.component == "usage"}
    days = usage.get("days")
    if days is None or "hours" in usage or isinstance(days.value, str) or days.value <= 0:
        return None
    hpd = float(config.llm()["usage_parser"]["hours_per_day"])
    return Fact(days.value * hpd, "h", days.id)


def as_stated(findings: list[Finding], claims: list[Claim]) -> list[Finding]:
    """Cards cite a use stated in days as days ('2 day'), not as the hours code derived from it.

    The rules see hours (48 h); the card's 'Values used' row and its slider move the number the
    listing gave (2 day), and the substitution line still shows the hours. One unit per cell."""
    days = next((c for c in claims if c.component == "usage" and c.field == "days"), None)
    if days is None or hours_from_days(claims) is None:
        return findings
    stated = {"value": float(days.value), "unit": days.unit, "name": days.field}
    out = []
    for f in findings:
        used = [
            i.model_copy(update=stated) if i.claim_id == days.id and i.unit != days.unit else i
            for i in f.inputs_used
        ]
        out.append(f.model_copy(update={"inputs_used": used}))
    return out
