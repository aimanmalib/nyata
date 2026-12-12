"""The card slider: every step is a real engine run and each flip sits exactly on the rule's limit."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

from nyata import api, config, sweep
from nyata.app import app
from nyata.engine import COMPONENTS
from nyata.inputs import parse

ROOT = Path(__file__).resolve().parent.parent
SEEDS = sorted((ROOT / "bench" / "seeded").glob("seed-*.json"))
PANEL = {"panel": {"pmax_w": 300, "length_mm": 1000, "width_mm": 500}}


def _render(findings):
    return api.render(findings, "en")


def _status(values, rule_id, comp, field, x):
    v = {c: dict(f) for c, f in values.items()}
    v[comp][field] = x
    f = next((f for f in api._kit(v) if f.rule_id == rule_id), None)
    return f.status.value if f else None


def _cases():
    """(seed, rule, input) for every finding in the seeded listings that used a positive number."""
    out = []
    for path in SEEDS[:8]:
        values = parse({"claims": json.loads(path.read_text())["claims"]}, COMPONENTS)
        for f in api._kit(values):
            for u in f.inputs_used:
                comp, _, field = (u.claim_id or "").partition(".")
                if isinstance(values.get(comp, {}).get(field), int | float) and values[comp][field] > 0:
                    if config.load("fields")["components"][comp][field]["kind"] == "number":
                        out.append((path.stem, values, f.rule_id, f"{comp}.{field}"))
                        break
    return out


CASES = _cases()


def test_seeded_listings_give_slider_cases():
    assert len(CASES) >= 5


@pytest.mark.parametrize("seed,values,rule_id,target", CASES, ids=[f"{c[0]}-{c[2]}" for c in CASES])
def test_every_step_is_the_engine_and_flips_sit_between_the_two_verdicts(seed, values, rule_id, target):
    comp, _, field = target.partition(".")
    out = sweep.run(values, api._kit, rule_id, target, _render)
    assert out["min"] > 0 and out["min"] <= out["value"] <= out["max"]
    for seg in out["segments"]:
        for x in {seg["from"], seg["to"]}:
            assert _status(values, rule_id, comp, field, x) == seg["status"], (x, seg)
    for flip in out["flips"]:
        at = flip["at"]
        assert out["min"] <= at <= out["max"]
        before = _status(values, rule_id, comp, field, at * (1 - 1e-5))
        after = _status(values, rule_id, comp, field, at * (1 + 1e-5))
        assert (before, after) == (flip["from"], flip["to"]), flip


@pytest.mark.parametrize("seed,values,rule_id,target", CASES[:4])
def test_every_step_carries_the_engine_math_for_the_card(seed, values, rule_id, target):
    """The card's "Show the math" panel follows the slider: each grid step has the engine's own
    substitution and ratio at that value (JR1: the panel stayed on the listing's 300 W)."""
    comp, _, field = target.partition(".")
    out = sweep.run(values, api._kit, rule_id, target, _render)
    assert len(out["points"]) == round((out["max"] - out["min"]) / out["step"]) + 1
    for p in out["points"][:: max(1, len(out["points"]) // 7)]:
        f = next(f for f in api._kit(sweep._with(values, comp, field, p["x"])) if f.rule_id == rule_id)
        assert (p["substitution"], p["margin"]) == (f.substitution, f.margin), p


def test_panel_efficiency_flip_sits_on_the_sourced_record():
    out = sweep.run(PANEL, api._kit, "PV-01", "panel.pmax_w", _render)
    b = config.bounds()
    record = b["eta_certified_max"]["value"] * b["stc_irradiance"]["value"] * 1.0 * 0.5
    to_impossible = [f for f in out["flips"] if f["to"] == "impossible"]
    assert len(to_impossible) == 1
    assert to_impossible[0]["at"] == pytest.approx(record, rel=1e-4)
    assert out["ms"] < 1000


@given(
    base=st.floats(min_value=0.05, max_value=1e5, allow_nan=False),
    margin=st.one_of(st.none(), st.floats(min_value=0.01, max_value=100)),
)
def test_grid_sits_on_the_listing_number_and_stays_positive(base, margin):
    lo, hi, step = sweep.grid(base, margin, 1e7)
    assert 0 < lo <= base < hi
    assert abs((base - lo) / step - round((base - lo) / step)) < 1e-6
    assert (hi - lo) / step <= config.load("api")["sweep"]["steps"] * 3


@pytest.fixture
def client():
    return TestClient(app)


def test_sweep_route_answers_in_each_language(client):
    for locale in config.site()["locales"]:
        body = {**PANEL, "sweep": {"rule_id": "PV-01", "input": "panel.pmax_w"}}
        r = client.post(f"/api/sweep?lang={locale}", json=body)
        assert r.status_code == 200
        out = r.json()
        assert out["unit"] == "W" and out["segments"] and out["flips"]
        assert all(s["message"] for s in out["segments"] if s["status"])


@pytest.mark.parametrize(
    "ask",
    [
        None,
        {"rule_id": "PV-01"},
        {"rule_id": "PV-01", "input": "panel.nope"},
        {"rule_id": "ZZ-99", "input": "panel.pmax_w"},
        {"rule_id": "PV-01", "input": "battery.capacity_ah"},
    ],
)
def test_sweep_route_refuses_what_it_cannot_slide(client, ask):
    for locale in config.site()["locales"]:
        body = {**PANEL, **({"sweep": ask} if ask is not None else {})}
        r = client.post(f"/api/sweep?lang={locale}", json=body)
        assert r.status_code == 422
        assert r.json()["error"] == "bad_sweep" and r.json()["message"]
