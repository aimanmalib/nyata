"""Builders for the findings every rule can fall back to (missing input, missing limit)."""

from __future__ import annotations

from nyata.schema import Finding, InputUsed, Status

MISSING_INPUT = "missing-input"
NO_SOURCED_LIMIT = "no-sourced-limit"


def message_key(rule_id: str, status: Status, reason: str | None) -> str:
    """i18n key for the one-line message on a card: finding.<rule>.<reason or status>."""
    rule = rule_id.lower().replace("-", "")
    tail = (reason or status.value).replace("-", "_")
    if reason in {MISSING_INPUT, NO_SOURCED_LIMIT}:
        return f"finding.common.{tail}"
    return f"finding.{rule}.{tail}"


def make(
    rule_id: str,
    status: Status,
    claim: str,
    formula: str,
    substitution: str,
    *,
    inputs: list[InputUsed] | None = None,
    bound=None,
    margin: float | None = None,
    reason: str | None = None,
) -> Finding:
    return Finding(
        rule_id=rule_id,
        status=status,
        claim=claim,
        inputs_used=inputs or [],
        formula=formula,
        substitution=substitution,
        bound=bound,
        margin=margin,
        message_key=message_key(rule_id, status, reason),
        reason=reason,
    )


def missing_input(rule_id: str, claim: str, formula: str, fields: list[str], inputs=None) -> Finding:
    return make(
        rule_id,
        Status.UNVERIFIABLE,
        claim,
        formula,
        "needs " + ", ".join(fields),
        inputs=inputs,
        reason=MISSING_INPUT,
    )


def no_sourced_limit(
    rule_id: str, claim: str, formula: str, substitution: str, names: list[str], inputs=None
) -> Finding:
    return make(
        rule_id,
        Status.UNVERIFIABLE,
        claim,
        formula,
        f"{substitution}; no sourced limit yet: {', '.join(names)}",
        inputs=inputs,
        reason=NO_SOURCED_LIMIT,
    )
