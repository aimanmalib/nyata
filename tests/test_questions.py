"""Draft questions to the seller (PRD scope item 8): only for values a check stopped for."""

from fastapi.testclient import TestClient

from nyata import config, questions
from nyata.app import app
from nyata.rules.findings import MISSING_INPUT, NO_SOURCED_LIMIT, make, missing_input, no_sourced_limit
from nyata.schema import Status


def test_missing_values_become_questions_in_three_languages():
    fs = [
        missing_input("BT-01", "c", "f", ["nominal_v", "capacity_ah"]),
        missing_input("PV-01", "c", "f", ["length_mm", "width_mm"]),
        missing_input("BT-03", "c", "f", ["energy_wh or nominal_v and capacity_ah"]),
    ]
    out = questions.draft(fs)
    assert out["asks"] == ["battery_voltage", "battery_capacity", "panel_size"]
    cfg = config.load("seller_questions")
    assert set(out["text"]) == set(cfg["languages"]) == {"en", "ms", "id"}
    for lang, text in out["text"].items():
        lines = text.splitlines()
        assert lines[0] == cfg["text"][lang]["intro"] and lines[-1] == cfg["text"][lang]["outro"]
        assert lines[1] == "1. " + cfg["text"][lang]["battery_voltage"]
        assert len(lines) == 5


def test_location_values_and_our_own_gaps_ask_nothing():
    fs = [
        missing_input("KT-01", "c", "f", ["peak_sun_hours"]),
        missing_input("CC-02", "c", "f", ["min_ambient_c"]),
        no_sourced_limit("KT-04", "c", "f", "s", ["surge_factor"]),
        make("PV-01", Status.POSSIBLE, "c", "f", "needs nothing"),
    ]
    assert questions.draft(fs) is None


def test_only_missing_input_findings_ask_the_seller():
    # Same 'needs <field with a question>' text, but the rule stopped for a missing
    # sourced limit: the seller cannot supply that, so nothing is drafted.
    stopped = make("IN-02", Status.UNVERIFIABLE, "c", "f", "needs peak_w", reason=NO_SOURCED_LIMIT)
    assert questions.missing_fields(stopped) == []
    assert questions.draft([stopped]) is None
    asked = make("IN-02", Status.UNVERIFIABLE, "c", "f", "needs peak_w", reason=MISSING_INPUT)
    assert questions.draft([asked])["asks"] == ["inverter_peak"]


def test_every_question_has_text_in_every_language():
    cfg = config.load("seller_questions")
    ids = set(cfg["fields"].values()) | {"intro", "outro"}
    for lang in cfg["languages"]:
        assert set(cfg["text"][lang]) == ids
    for field in cfg["fields"]:
        assert any(field in spec for spec in config.load("fields")["components"].values()), field


def test_kit_route_returns_drafts():
    out = (
        TestClient(app)
        .post("/api/check/kit", json={"battery": {"mass_kg": 10}, "inverter": {"continuous_w": 1000}})
        .json()
    )
    assert out["questions"] and "battery_capacity" in out["questions"]["asks"]
