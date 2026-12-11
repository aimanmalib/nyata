"""Data shapes shared by the reader, the rule engine, the API and the bench sets.

The model only ever produces `Claim`s. Rules turn claims into `Finding`s. Statuses are decided by code.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Status(StrEnum):
    """The five verdicts (ADR 0003). Words, not shouting: no all-caps labels anywhere."""

    POSSIBLE = "possible"
    IMPOSSIBLE = "impossible"
    INCONSISTENT = "inconsistent"
    UNSUPPORTED = "unsupported"
    UNVERIFIABLE = "unverifiable"


Component = Literal["panel", "battery", "inverter", "controller", "kit", "usage"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Provenance(_Strict):
    """Where a value came from: listing text, an image region, the user, or a labelled assumption."""

    kind: Literal["quote", "image_region", "user", "assumption"]
    quote: str | None = None
    image_index: int | None = Field(default=None, ge=0)
    bbox: tuple[float, float, float, float] | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _evidence_present(self) -> Provenance:
        if self.kind == "quote" and not self.quote:
            raise ValueError("a quote provenance needs the quoted text")
        if self.kind == "image_region":
            if self.bbox is None or self.image_index is None:
                raise ValueError("an image region needs image_index and bbox")
            x0, y0, x1, y1 = self.bbox
            if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
                raise ValueError("bbox is (x0, y0, x1, y1) as fractions of the image, x0 < x1, y0 < y1")
        if self.kind == "assumption" and not self.note:
            raise ValueError("an assumption must say what was assumed")
        return self


class Claim(_Strict):
    """One number the listing states (or the user supplies), with its evidence."""

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_.-]*$")
    component: Component
    field: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    value: float | str
    unit: str
    provenance: Provenance
    edited_by_user: bool = False


class BoundRef(_Strict):
    """The limit a finding was compared against, as shown on the verdict card."""

    name: str
    value: float
    unit: str
    source_url: str


class InputUsed(_Strict):
    name: str
    value: float
    unit: str
    claim_id: str | None = None


class Finding(_Strict):
    """Output of one rule. Every number on the card comes from here, never from the model."""

    rule_id: str = Field(pattern=r"^[A-Z]{2}-\d{2}$")
    status: Status
    claim: str
    inputs_used: list[InputUsed] = Field(default_factory=list)
    formula: str
    substitution: str
    bound: BoundRef | None = None
    margin: float | None = None
    message_key: str
    reason: str | None = None

    @model_validator(mode="after")
    def _hard_verdicts_cite_a_limit(self) -> Finding:
        if self.status == Status.IMPOSSIBLE and self.bound is None:
            raise ValueError("impossible is only allowed against a sourced hard limit")
        return self


class ControlSource(_Strict):
    url: str = Field(pattern=r"^https://")
    accessed: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    page_hint: str | None = None


class ControlProduct(_Strict):
    """A real product from its maker's datasheet. Real products must never be called impossible."""

    id: str = Field(pattern=r"^(panel|battery|inverter|controller)-[a-z0-9-]+$")
    kind: Literal["panel", "battery", "inverter", "controller"]
    manufacturer: str
    model: str
    source: ControlSource
    values: dict[str, float | int | str | list[float] | dict[str, float]]
    notes: str | None = None

    @model_validator(mode="after")
    def _id_matches_kind(self) -> ControlProduct:
        if not self.id.startswith(self.kind + "-"):
            raise ValueError("id must start with its kind")
        return self


class ExpectedFinding(_Strict):
    rule_id: str = Field(pattern=r"^[A-Z]{2}-\d{2}$")
    status: Status
    reason: str | None = None
    working: str


class SeededListing(_Strict):
    """A recreated listing with planted claims and a hand-worked answer key."""

    id: str = Field(pattern=r"^seed-\d{3}$")
    language: Literal["en", "ms", "id"]
    label: Literal["recreated listing"]
    brand: str
    title: str
    text: str
    claims: list[Claim]
    expected: list[ExpectedFinding]

    @model_validator(mode="after")
    def _claims_unique(self) -> SeededListing:
        ids = [c.id for c in self.claims]
        if len(ids) != len(set(ids)):
            raise ValueError("claim ids must be unique within a listing")
        return self
