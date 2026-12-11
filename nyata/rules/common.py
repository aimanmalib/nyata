"""Shared pieces for the rule functions: reading claims as facts, reading limits, formatting numbers.

Rules are pure functions. They read numbers from claims and limits from config/bounds.json, and return
`Finding`s. No limit value lives in code.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from nyata import config
from nyata.schema import BoundRef, Claim, InputUsed


@dataclass(frozen=True)
class Fact:
    value: float | str
    unit: str
    claim_id: str | None = None


class Facts:
    """The claims of one component, keyed by field name."""

    def __init__(self, facts: Mapping[str, Fact] | None = None):
        self._f: dict[str, Fact] = dict(facts or {})

    @classmethod
    def from_claims(cls, claims: Iterable[Claim], component: str) -> Facts:
        out: dict[str, Fact] = {}
        for c in claims:
            if c.component == component:
                out[c.field] = Fact(c.value, c.unit, c.id)
        return cls(out)

    @classmethod
    def from_values(cls, values: Mapping[str, Any], units: Mapping[str, str] | None = None) -> Facts:
        """Plain values (control products, API form fields). The unit is read from the field suffix."""
        units = units or {}
        return cls({k: Fact(v, units.get(k, unit_of(k))) for k, v in values.items() if v is not None})

    def has(self, *fields: str) -> bool:
        return all(self.num(f) is not None for f in fields)

    def missing(self, *fields: str) -> list[str]:
        return [f for f in fields if self.num(f) is None]

    def num(self, field: str) -> float | None:
        f = self._f.get(field)
        if f is None or isinstance(f.value, bool):
            return None
        try:
            v = float(f.value)
        except (TypeError, ValueError):
            return None
        return v if v > 0 else None

    def signed(self, field: str) -> float | None:
        """A number that may be zero or negative (temperatures, temperature coefficients)."""
        f = self._f.get(field)
        if f is None or isinstance(f.value, bool):
            return None
        try:
            v = float(f.value)
        except (TypeError, ValueError):
            return None
        return v if v == v and abs(v) != float("inf") else None

    def text(self, field: str) -> str | None:
        f = self._f.get(field)
        return None if f is None else str(f.value).strip().lower()

    def used(self, field: str, name: str | None = None) -> InputUsed:
        f = self._f[field]
        return InputUsed(name=name or field, value=float(f.value), unit=f.unit, claim_id=f.claim_id)


_SUFFIX_UNITS = {"_w": "W", "_wh": "Wh", "_v": "V", "_a": "A", "_ah": "Ah", "_mm": "mm", "_kg": "kg"}


def unit_of(field: str) -> str:
    for suffix, unit in _SUFFIX_UNITS.items():
        if field.endswith(suffix):
            return unit
    return ""


@dataclass(frozen=True)
class Limit:
    """One entry of config/bounds.json, or None-like when the entry is missing (rule says Unverifiable)."""

    name: str
    value: float
    unit: str
    kind: str
    source_url: str

    def ref(self, value: float | None = None, unit: str | None = None) -> BoundRef:
        return BoundRef(
            name=self.name,
            value=self.value if value is None else value,
            unit=self.unit if unit is None else unit,
            source_url=self.source_url,
        )


def limit(name: str, bounds: Mapping[str, Any] | None = None) -> Limit | None:
    """The sourced limit `name`, or None when it is missing or not sourced.

    An entry only counts when it has a numeric value, a unit, a kind and an https:// source_url. Anything
    less is treated as absent, so the rule answers Unverifiable (no-sourced-limit) instead of using it.
    """
    b = (bounds if bounds is not None else config.bounds()).get(name)
    if not isinstance(b, Mapping):
        return None
    src, unit, kind, raw = b.get("source_url"), b.get("unit"), b.get("kind"), b.get("value")
    if not (
        isinstance(src, str) and src.strip().startswith("https://") and len(src.strip()) > len("https://")
    ):
        return None
    if not (isinstance(unit, str) and unit.strip()) or not (isinstance(kind, str) and kind.strip()):
        return None
    if isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if value != value or value in (float("inf"), float("-inf")):
        return None
    return Limit(name, value, unit, kind, src.strip())


def fmt(x: float, digits: int = 3) -> str:
    """Short, stable number text for formulas: up to `digits` significant decimals, no trailing zeros."""
    if x == int(x) and abs(x) < 1e12:
        return str(int(x))
    s = f"{x:.{digits}f}".rstrip("0").rstrip(".")
    return s if s not in {"", "-0"} else "0"


def ratio(value: float, bound: float) -> float:
    """Margin as shown on the card: claimed value / limit (above 1 means the limit is crossed)."""
    return round(value / bound, 4)
