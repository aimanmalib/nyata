"""Shape checks for the bench sets. Values themselves are fixtures frozen in bench/, not owner data."""

import json
from pathlib import Path

import pytest

from nyata import config
from nyata.schema import ControlProduct, SeededListing

BENCH = Path(__file__).resolve().parent.parent / "bench"
SEEDED = sorted((BENCH / "seeded").glob("*.json"))
CONTROLS = sorted((BENCH / "controls").glob("*.json"))


def _load(p):
    return json.loads(p.read_text(encoding="utf-8"))


# PRD §5.4 minimums for the bench sets.
SEEDED_MIN, KIND_MIN = 36, {"panel": 15, "battery": 8, "inverter": 4, "controller": 3}


def test_sets_meet_the_prd_minimums():
    assert len(SEEDED) >= SEEDED_MIN
    kinds = [ControlProduct(**_load(p)).kind for p in CONTROLS]
    assert len(kinds) >= sum(KIND_MIN.values())
    for kind, n in KIND_MIN.items():
        assert kinds.count(kind) >= n, kind


@pytest.mark.parametrize("path", SEEDED, ids=lambda p: p.stem)
def test_seeded_listing_shape(path):
    s = SeededListing(**_load(path))
    assert s.id == path.stem
    assert s.expected, "every seeded listing plants at least one finding"


@pytest.mark.parametrize("path", SEEDED, ids=lambda p: p.stem)
def test_every_quote_is_in_the_listing_text(path):
    s = SeededListing(**_load(path))
    for c in s.claims:
        if c.provenance.kind == "quote":
            assert c.provenance.quote in s.text, f"{c.id}: {c.provenance.quote!r} not in listing"


def test_seeded_set_covers_three_languages_and_all_five_statuses():
    sets = [SeededListing(**_load(p)) for p in SEEDED]
    assert {s.language for s in sets} == {"en", "ms", "id"}
    statuses = {e.status.value for s in sets for e in s.expected}
    assert {"possible", "impossible", "inconsistent", "unsupported", "unverifiable"} <= statuses


@pytest.mark.parametrize("path", CONTROLS, ids=lambda p: p.stem)
def test_control_product_shape(path):
    c = ControlProduct(**_load(path))
    assert c.id == path.stem


def test_controls_cover_each_kind():
    kinds = {ControlProduct(**_load(p)).kind for p in CONTROLS}
    assert kinds == {"panel", "battery", "inverter", "controller"}


def test_bounds_are_sourced_or_explicitly_missing():
    for name, b in config.bounds().items():
        assert b["kind"] in {"limit", "typical", "tolerance", "assumption"}, name
        assert isinstance(b["value"], int | float), name
        assert b["source_url"].startswith("https://"), name
        assert len(b["note"]) > 20, name
        assert len(b["accessed"]) == 10, name


def test_hard_limits_sit_above_typical_values():
    b = config.bounds()
    for chem in ("lead_acid", "lifepo4", "nmc"):
        assert b[f"{chem}_wh_per_kg_typical"]["value"] < b[f"{chem}_wh_per_kg_hard"]["value"], chem
    eta = [b[k]["value"] for k in ("eta_commercial_max", "eta_certified_max_large", "eta_certified_max")]
    assert eta == sorted(eta) and len(set(eta)) == 3
