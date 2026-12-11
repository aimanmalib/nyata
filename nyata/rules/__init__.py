"""Deterministic physics rules. The language model never calls or overrides these (ADR 0003)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from nyata.schema import Claim, Finding


def check_claims(claims: Iterable[Claim], bounds: Mapping[str, Any] | None = None) -> list[Finding]:
    """Every finding for one listing's claims (see nyata.engine)."""
    from nyata.engine import check_claims as run

    return run(claims, bounds)
