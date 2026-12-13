"""Listing reader, usage parser and explainer, run against recorded model answers (no network)."""

import json
import struct

import anthropic
import httpx2
import pytest
from llm_fakes import ExplodingClient, FakeClient

from nyata import config, engine, images, llm, replay
from nyata import days as days_mod
from nyata.schema import Claim

SEED = config.ROOT / "bench" / "seeded"


def _seed(sid):
    return json.loads((SEED / f"{sid}.json").read_text(encoding="utf-8"))


def _recorded_raw(text):
    rec = replay.find(replay.key("read", text))
    assert rec is not None, "every home page example has a recorded reading"
    return rec["raw"]


def _png(w, h):
    return (
        b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x02\0\0\0"
    )


@pytest.fixture
def ledger(tmp_path):
    return llm.Ledger(tmp_path / "ledger.sqlite3")


def test_live_reading_turns_tool_input_into_claims_with_quotes(ledger):
    listing = _seed("seed-001")
    fake = FakeClient(_recorded_raw(listing["text"]))
    r = llm.read_listing(listing["text"], ledger=ledger, model_client=fake)
    assert r.mode == "live" and r.reason is None
    assert r.claims and all(isinstance(c, Claim) for c in r.claims)
    flat = " ".join(listing["text"].split()).casefold()
    for c in r.claims:
        assert c.provenance.kind == "quote"
        assert " ".join(c.provenance.quote.split()).casefold() in flat
        assert c.edited_by_user is False
    call = fake.calls[0]
    assert call["model"] == config.llm()["model"]
    assert call["tool_choice"] == {"type": "tool", "name": config.llm()["reader"]["tool_name"]}
    assert ledger.spent() > 0


def test_reading_feeds_the_rules_not_the_verdicts(ledger):
    listing = _seed("seed-003")
    r = llm.read_listing(
        listing["text"], ledger=ledger, model_client=FakeClient(_recorded_raw(listing["text"]))
    )
    findings = engine.check_claims(r.claims)
    assert findings, "claims read by the model go through the same rule engine"


def test_without_key_the_recorded_run_is_played_back(ledger):
    for sid in config.site()["examples"]["ids"]:
        r = llm.read_listing(_seed(sid)["text"], ledger=ledger, model_client=None)
        assert r.mode == "replay" and r.reason == "no_key" and r.claims


def test_without_key_or_recording_the_manual_form_is_the_way_in(ledger):
    r = llm.read_listing("A listing nobody recorded, 123W", ledger=ledger, model_client=None)
    assert (r.mode, r.reason, r.claims) == ("unavailable", "no_key", [])


def test_spend_cap_stops_the_call_before_it_is_made(ledger, monkeypatch):
    cfg = dict(config.llm())
    cfg["budget"] = {**cfg["budget"], "usd_total": 0.0}
    monkeypatch.setattr(config, "llm", lambda: cfg)
    r = llm.read_listing("100W panel", ledger=ledger, model_client=ExplodingClient())
    assert r.reason == "budget_total"


def test_reads_per_hour_per_address(ledger):
    limit = config.llm()["budget"]["reads_per_hour_per_ip"]
    fake = FakeClient({"claims": []})
    for _ in range(limit):
        assert (
            llm.read_listing(
                "100W panel", ledger=ledger, model_client=fake, ip="203.0.113.9", now=5000.0
            ).reason
            is None
        )
    blocked = llm.read_listing("100W panel", ledger=ledger, model_client=fake, ip="203.0.113.9", now=5001.0)
    assert blocked.reason == "rate_limited" and len(fake.calls) == limit
    other = llm.read_listing("100W panel", ledger=ledger, model_client=fake, ip="198.51.100.2", now=5001.0)
    assert other.reason is None
    later = llm.read_listing(
        "100W panel", ledger=ledger, model_client=fake, ip="203.0.113.9", now=5000.0 + 3601
    )
    assert later.reason is None


def test_addresses_are_stored_as_keyed_hashes(ledger):
    ledger.record_read("203.0.113.9", ts=1.0)
    assert b"203.0.113.9" not in ledger.path.read_bytes()


@pytest.mark.parametrize(
    "error, reason",
    [
        (anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x")), "provider_unreachable"),
        (
            anthropic.AuthenticationError(
                "bad key",
                response=httpx2.Response(401, request=httpx2.Request("POST", "https://x")),
                body=None,
            ),
            "key_rejected",
        ),
        (
            anthropic.RateLimitError(
                "busy", response=httpx2.Response(429, request=httpx2.Request("POST", "https://x")), body=None
            ),
            "provider_busy",
        ),
    ],
)
def test_provider_failures_fall_back_to_playback(ledger, error, reason):
    listing = _seed("seed-001")
    r = llm.read_listing(listing["text"], ledger=ledger, model_client=FakeClient(error=error))
    assert (r.mode, r.reason) == ("replay", reason) and r.claims


def test_refusal_and_missing_tool_call_are_not_readings(ledger):
    assert llm.read_listing("9W", ledger=ledger, model_client=FakeClient(None)).reason == "no_tool_call"
    refused = FakeClient({"claims": []}, stop_reason="refusal")
    assert llm.read_listing("9W", ledger=ledger, model_client=refused).reason == "refused"


def test_values_without_evidence_or_outside_the_field_list_are_dropped(ledger):
    text = "Panel 300W, size 1000 x 500 mm."
    raw = {
        "claims": [
            {
                "field": "panel.pmax_w",
                "value_number": 300,
                "value_text": None,
                "quote": "300W",
                "image_index": None,
                "box_px": None,
            },
            {
                "field": "panel.voc_v",
                "value_number": 21.6,
                "value_text": None,
                "quote": "Voc 21.6V",
                "image_index": None,
                "box_px": None,
            },
            {
                "field": "panel.colour",
                "value_number": 1,
                "value_text": None,
                "quote": "300W",
                "image_index": None,
                "box_px": None,
            },
            {
                "field": "controller.type",
                "value_number": None,
                "value_text": None,
                "quote": "Panel",
                "image_index": None,
                "box_px": None,
            },
            {
                "field": "panel.pmax_w",
                "value_number": 999,
                "value_text": None,
                "quote": "300W",
                "image_index": None,
                "box_px": None,
            },
            {
                "field": "panel.length_mm",
                "value_number": -5,
                "value_text": None,
                "quote": "1000",
                "image_index": None,
                "box_px": None,
            },
        ]
    }
    r = llm.read_listing(text, ledger=ledger, model_client=FakeClient(raw))
    assert [(c.field, c.value) for c in r.claims] == [("pmax_w", 300)]
    assert r.dropped == [
        "panel.voc_v:no_evidence",
        "panel.colour:unknown_field",
        "controller.type:bad_option",
        "panel.pmax_w:duplicate",
        "panel.length_mm:bad_number",
    ]


def test_image_values_carry_their_region(ledger):
    raw = {
        "claims": [
            {
                "field": "battery.capacity_ah",
                "value_number": 100,
                "value_text": None,
                "quote": "100Ah",
                "image_index": 0,
                "box_px": [100, 50, 300, 150],
            }
        ]
    }
    r = llm.read_listing("", [_png(1000, 500)], ledger=ledger, model_client=FakeClient(raw))
    (c,) = r.claims
    assert c.provenance.kind == "image_region" and c.provenance.image_index == 0
    assert c.provenance.bbox == (0.1, 0.1, 0.3, 0.3)
    sent = FakeClient(raw)
    llm.read_listing("", [_png(1000, 500)], ledger=ledger, model_client=sent)
    blocks = sent.calls[0]["messages"][0]["content"]
    assert blocks[1]["type"] == "image" and blocks[1]["source"]["media_type"] == "image/png"


def test_recording_keeps_hashes_never_images(ledger, tmp_path, monkeypatch):
    monkeypatch.setattr(replay, "directory", lambda: tmp_path / "rec")
    png = _png(40, 20)
    llm.read_listing("", [png], ledger=ledger, model_client=FakeClient({"claims": []}), record=True)
    (path,) = (tmp_path / "rec").glob("*.json")
    body = json.loads(path.read_text())
    assert body["request"]["image_sha256"] == [images.load(png).sha256]
    assert png not in path.read_bytes() and "data" not in json.dumps(body["request"])


def test_input_limits():
    cfg = config.llm()
    with pytest.raises(llm.ReadError, match="empty_listing"):
        llm.read_listing("   ", model_client=ExplodingClient())
    with pytest.raises(llm.ReadError, match="listing_too_long"):
        llm.read_listing("x" * (cfg["reader"]["max_listing_chars"] + 1), model_client=ExplodingClient())
    with pytest.raises(images.ImageError, match="too_many_images"):
        llm.read_listing("x", [_png(4, 4)] * (cfg["images"]["max_count"] + 1), model_client=ExplodingClient())


def test_usage_sentence_by_word_lists_needs_no_model(ledger):
    u = llm.parse_usage(
        "Boleh jalan aircond 1HP 8 jam setiap malam", ledger=ledger, model_client=ExplodingClient()
    )
    got = {c.field: c.value for c in u.claims}
    assert u.source == "rules" and got == {"load": "aircond_1hp", "hours": 8, "period": "night"}


def test_usage_sentence_falls_back_to_the_model(ledger):
    raw = {"load": "aircond_1hp", "load_w": None, "hours": 6, "period": "night"}
    u = llm.parse_usage("keeps the bedroom cool all evening", ledger=ledger, model_client=FakeClient(raw))
    assert u.source == "live" and {c.field: c.value for c in u.claims} == {
        "load": "aircond_1hp",
        "hours": 6,
        "period": "night",
    }


def test_recordings_are_well_formed():
    recs = replay.all_recordings()
    assert {r["kind"] for r in recs} >= {"read", "explain"}
    for rec in recs:
        assert rec["id"] and rec["model"] and set(rec["usage"]) == {"input_tokens", "output_tokens"}
        assert "data" not in json.dumps(rec["request"])
        if rec["kind"] == "read":
            claims, _ = llm.claims_from_raw(rec["raw"], rec["request"]["text"], [])
            assert claims


def test_reading_notes_reach_the_model_and_name_only_real_fields_and_options(ledger):
    """ADR 0016: notes live in config, go out with every read, and name only fields the rules have."""
    notes = config.llm()["reader"]["reading_notes"]
    listing = _seed("seed-001")
    fake = FakeClient(_recorded_raw(listing["text"]))
    llm.read_listing(listing["text"], ledger=ledger, model_client=fake)
    system = fake.calls[0]["system"]
    assert system.startswith(config.llm()["reader"]["system"])
    assert all(n in system for n in notes)
    cat = json.loads((config.ROOT / "config" / "fields.json").read_text(encoding="utf-8"))["components"]
    for note in notes:
        component, _, rest = note.partition(".")
        field = rest.split(":", 1)[0].split(" ", 1)[0]
        assert field in cat[component], note
        for word in cat[component][field].get("options", []):
            assert word in note, (note, word)


def test_grid_layout_note_lets_the_cell_count_keep_its_layout_quote(ledger):
    """A '4 x 9' grid read as 36 cells keeps the layout as evidence: the quote check is on text only."""
    text = "Panel 150Wp. Konfigurasi sel 4 x 9, mono grade A."
    raw = {
        "claims": [
            {
                "field": "panel.cells",
                "value_number": 36,
                "value_text": None,
                "quote": "Konfigurasi sel 4 x 9",
                "image_index": None,
                "box_px": None,
            },
        ]
    }
    claims, dropped = llm.claims_from_raw(raw, text, [])
    assert dropped == [] and claims[0].value == 36
    assert claims[0].provenance.quote == "Konfigurasi sel 4 x 9"


def _usage_values(text, ledger):
    u = llm.parse_usage(text, ledger=ledger, model_client=ExplodingClient())
    return u.source, {c.field: c.value for c in u.claims}


@pytest.mark.parametrize("text", ["boleh jalan peti sejuk 2 hari tanpa matahari", "runs a fridge for 2 days"])
def test_usage_in_days_is_a_count_not_a_period(ledger, text):
    """'peti sejuk 2 hari' used to give no hours, so KT-03 never ran. Days stay days; code converts."""
    source, got = _usage_values(text, ledger)
    assert source == "rules" and got == {"load": "fridge_2door", "days": 2}
    claims = llm.parse_usage(text, ledger=ledger, model_client=ExplodingClient()).claims
    hpd = config.llm()["usage_parser"]["hours_per_day"]
    p = engine.parts(claims)
    assert p.usage.num("hours") == 2 * hpd and p.usage.used("hours").claim_id == "usage.days"
    assert {f.rule_id for f in engine.check_parts(p)} >= {"KT-03"}


@pytest.mark.parametrize(
    ("text", "hours"), [("runs a fridge for 24 hours", 24), ("peti sejuk selama 30 jam", 30)]
)
def test_usage_in_hours_is_unchanged(ledger, text, hours):
    _, got = _usage_values(text, ledger)
    assert got.get("hours") == hours and "days" not in got


def test_bare_day_stays_a_period(ledger):
    _, got = _usage_values("runs a fridge 8 hours during the day", ledger)
    assert got == {"load": "fridge_2door", "hours": 8, "period": "day"}


def test_stated_hours_win_over_days():
    days = Claim(
        id="usage.days", component="usage", field="days", value=3, unit="day", provenance={"kind": "user"}
    )
    hours = days.model_copy(update={"id": "usage.hours", "field": "hours", "value": 5, "unit": "h"})
    assert days_mod.hours_from_days([days, hours]) is None
    assert engine.parts([days, hours]).usage.num("hours") == 5


def test_reader_may_record_days_from_the_listing():
    text = "Set solar 600W. Boleh jalan peti sejuk 2 hari tanpa matahari."
    raw = {
        "claims": [
            {
                "field": "usage.days",
                "value_number": 2,
                "value_text": None,
                "quote": "2 hari",
                "image_index": None,
                "box_px": None,
            }
        ]
    }
    claims, dropped = llm.claims_from_raw(raw, text, [])
    assert not dropped and [(c.id, c.value) for c in claims] == [("usage.days", 2)]
    assert (
        "usage.days"
        in llm.reader_tool()["input_schema"]["properties"]["claims"]["items"]["properties"]["field"]["enum"]
    )
