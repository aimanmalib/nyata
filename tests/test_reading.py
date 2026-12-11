"""POST /api/read (server-sent events) and POST /api/explain, against recorded model answers (no network)."""

import json
import re
import struct

import pytest
from fastapi.testclient import TestClient
from llm_fakes import FakeClient

from nyata import config, llm, replay
from nyata.app import app

client = TestClient(app)
SEED = config.ROOT / "bench" / "seeded"


def _seed(sid):
    return json.loads((SEED / f"{sid}.json").read_text(encoding="utf-8"))


def _png(w=8, h=8):
    return (
        b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x02\0\0\0"
    )


def _events(body: str):
    out = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.split("\n"))
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def _read(text="", files=(), lang="en"):
    data = {"text": text}
    upload = [("images", (f"p{i}.png", blob, "image/png")) for i, blob in enumerate(files)]
    return client.post(f"/api/read?lang={lang}", data=data, files=upload or None)


def test_example_listing_streams_a_recorded_reading_with_an_honest_banner():
    r = _read(_seed("seed-001")["text"])
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert "no-store" in r.headers["cache-control"]
    events = _events(r.text)
    assert [name for name, _ in events] == ["stage", "reading", "stage", "done"]
    assert events[0][1] == {"stage": "reason", "state": "running"}
    reading = events[1][1]
    assert reading["mode"] == "replay" and reading["reason"] == "no_key"
    assert reading["banner"]["kind"] == "replay"
    assert "no model key" in reading["banner"]["message"]
    assert reading["claims"], "the recording holds claims"
    for c in reading["claims"]:
        assert c["provenance"]["kind"] == "quote" and c["provenance"]["quote"]
        assert c["label"] and c["component_label"] and c["kind"] in {"number", "integer", "text"}
    assert events[2][1] == {"stage": "reason", "state": "done"}


def test_unknown_listing_without_key_points_to_the_form():
    events = _events(_read("Panel 999W mono, brand new, cheap").text)
    reading = events[1][1]
    assert reading["mode"] == "unavailable" and reading["claims"] == []
    assert reading["banner"]["kind"] == "unavailable"
    assert events[2][1]["state"] == "empty"


def test_banner_follows_the_language():
    reading = _events(_read(_seed("seed-001")["text"], lang="ms").text)[1][1]
    assert reading["banner"]["message"] == config.messages("ms")["read"]["banner"]["replay"].format(
        why=config.messages("ms")["read"]["reasons"]["no_key"]
    )


def test_live_reading_has_no_banner_and_counts_against_the_address(monkeypatch):
    text = _seed("seed-001")["text"]
    raw = replay.find(replay.key("read", text))["raw"]
    monkeypatch.setattr("nyata.llm.client", lambda: FakeClient(raw))
    reading = _events(_read(text).text)[1][1]
    assert reading["mode"] == "live" and reading["banner"] is None and reading["claims"]
    assert llm.Ledger().reads_last_hour("testclient") == 1


@pytest.mark.parametrize(
    ("kwargs", "status", "error"),
    [
        ({"text": "   "}, 422, "empty_listing"),
        ({"text": "x" * 8001}, 422, "listing_too_long"),
        ({"text": "panel", "files": [_png()] * 7}, 422, "too_many_images"),
        ({"text": "panel", "files": [b"not an image at all"]}, 422, "image_type"),
    ],
)
def test_bad_uploads_answer_before_the_stream(kwargs, status, error):
    r = _read(**kwargs)
    assert r.status_code == status
    assert r.json()["error"] == error and r.json()["message"]


def test_oversized_body_is_refused_from_its_declared_length(monkeypatch):
    limits = config.load("api")["read"]
    monkeypatch.setitem(limits, "max_body_bytes", 100)
    r = _read("panel " * 40)
    assert r.status_code == 413 and r.json()["error"] == "too_large"


def test_every_reason_the_reader_can_give_has_words_in_both_languages():
    source = (config.ROOT / "nyata" / "llm.py").read_text(encoding="utf-8")
    reasons = set(re.findall(r'CallResult\(None, "(\w+)"', source))
    reasons |= {"budget_daily", "budget_total"}
    assert {"no_key", "rate_limited", "key_rejected", "refused"} <= reasons
    for loc in config.site()["locales"]:
        t = config.messages(loc)["read"]
        assert reasons <= set(t["reasons"]), loc
        assert set(t["stage"]) == {"reason", "connect", "act", "prove"}


def test_explain_words_the_confirmed_values_and_never_decides():
    claims = {"claims": _seed("seed-001")["claims"]}
    values = client.post("/api/check/kit", json=claims).json()
    r = client.post("/api/explain?lang=en", json=values["input"])
    assert r.status_code == 200
    body = r.json()
    assert body["source"] in {"model", "template"}
    assert body["sentences"]
    rule_ids = {f["rule_id"] for f in values["findings"]}
    assert {s["rule_id"] for s in body["sentences"]} <= rule_ids
    assert "status" not in body and "findings" not in body


def test_explain_rejects_bad_values():
    r = client.post("/api/explain", json={"panel": {"no_such_field": 1}})
    assert r.status_code == 422 and r.json()["error"] == "unknown_field"
