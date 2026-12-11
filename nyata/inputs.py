"""Structured listing values in from the API, share links and (later) MCP; claims out for the engine.

A request names values by component and field, as listed in config/fields.json. Values a user types carry
`user` provenance. Problems are returned as (error key, details) so the caller can word them per language.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from nyata import config
from nyata.schema import Claim, Provenance

Values = dict[str, dict[str, float | str]]


class InputError(ValueError):
    def __init__(self, key: str, **details: Any):
        super().__init__(key)
        self.key, self.details = key, details


def catalogue() -> dict[str, dict[str, dict[str, str]]]:
    return config.load("fields")["components"]


def _limits() -> dict[str, Any]:
    return config.load("api")["request"]


def _clean(component: str, field: str, raw: Any) -> float | str:
    spec = catalogue()[component].get(field)
    where = f"{component}.{field}"
    if spec is None:
        raise InputError("unknown_field", field=where)
    lim = _limits()
    if spec["kind"] == "text":
        if not isinstance(raw, str) or not raw.strip() or len(raw) > lim["max_text_chars"]:
            raise InputError("bad_text", field=where, max=lim["max_text_chars"])
        return raw.strip()
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        raise InputError("bad_number", field=where)
    value = float(raw)
    if not math.isfinite(value) or abs(value) > lim["max_abs_number"]:
        raise InputError("bad_number", field=where)
    if spec["kind"] == "number" and value <= 0:
        raise InputError("bad_number", field=where)
    return int(value) if value.is_integer() else value


def clean(component: str, field: str, raw: Any) -> float | str:
    """One value checked against config/fields.json and config/api.json limits (raises InputError)."""
    if component not in catalogue():
        raise InputError("unknown_component", component=component, allowed=", ".join(catalogue()))
    return _clean(component, field, raw)


def parse(body: Any, allowed: tuple[str, ...]) -> Values:
    """Validate a request body {component: {field: value}, claims?: [Claim]} into plain values.

    `claims` (from the listing reader) are folded in first; plain values typed by the user win.
    """
    if not isinstance(body, dict):
        raise InputError("bad_json")
    out: Values = {}
    for raw_claim in body.get("claims") or []:
        try:
            claim = Claim.model_validate(raw_claim)
        except ValidationError as exc:
            raise InputError("bad_claim") from exc
        if claim.component not in allowed:
            raise InputError("unknown_component", component=claim.component, allowed=", ".join(allowed))
        out.setdefault(claim.component, {})[claim.field] = _clean(claim.component, claim.field, claim.value)
    for component, fields in body.items():
        if component == "claims":
            continue
        if component not in allowed:
            raise InputError("unknown_component", component=component, allowed=", ".join(allowed))
        if not isinstance(fields, dict):
            raise InputError("bad_json")
        for field, raw in fields.items():
            if raw is None:
                continue
            out.setdefault(component, {})[field] = _clean(component, field, raw)
    count = sum(len(v) for v in out.values())
    if count > _limits()["max_values"]:
        raise InputError("too_many_values", max=_limits()["max_values"])
    return {c: dict(sorted(out[c].items())) for c in sorted(out) if out[c]}


def to_claims(values: Values, assumed: Mapping[str, str] | None = None) -> list[Claim]:
    """Plain values as claims the engine reads, each marked as typed by the user.

    `assumed` maps a claim id (e.g. 'kit.peak_sun_hours') to a note saying where Nyata
    filled it from; those claims are labelled assumptions, not the user's own words."""
    cat = catalogue()
    assumed = assumed or {}

    def prov(cid: str) -> Provenance:
        if cid in assumed:
            return Provenance(kind="assumption", note=assumed[cid])
        return Provenance(kind="user")

    return [
        Claim(
            id=f"{component}.{field}",
            component=component,
            field=field,
            value=value,
            unit=cat[component][field]["unit"],
            provenance=prov(f"{component}.{field}"),
            edited_by_user=f"{component}.{field}" not in assumed,
        )
        for component, fields in values.items()
        for field, value in fields.items()
    ]
