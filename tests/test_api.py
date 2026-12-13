"""HTTP API: check routes, errors in both languages, share links round trip."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from nyata import config, engine
from nyata.app import app
from nyata.inputs import parse, to_claims
from nyata.schema import Claim, Status

ROOT = Path(__file__).resolve().parent.parent
SEEDS = sorted((ROOT / "bench" / "seeded").glob("seed-*.json"))
STATUSES = {s.value for s in Status}
_orig = config.load


@pytest.fixture
def client():
    return TestClient(app)


def _seed(path):
    return json.loads(path.read_text())


def test_panel_route_returns_findings_with_text_in_each_language(client):
    body = {"panel": {"pmax_w": 300, "length_mm": 1000, "width_mm": 500}}
    for locale in config.site()["locales"]:
        r = client.post(f"/api/check/panel?lang={locale}", json=body)
        assert r.status_code == 200
        out = r.json()
        assert out["locale"] == locale and out["check"] == "panel"
        assert out["input"] == {"panel": {"length_mm": 1000, "pmax_w": 300, "width_mm": 500}}
        assert out["findings"], "a panel with power and size gets at least one finding"
        for f in out["findings"]:
            assert f["rule_id"].startswith("PV-")
            assert f["status"] in STATUSES
            assert f["status_label"] == config.messages(locale)["status"][f["status"]]
            assert f["message"] and not f["message"].startswith("finding.")
        assert sum(out["summary"].values()) == len(out["findings"])


def test_panel_route_matches_the_engine(client):
    """The route is a thin wrapper: same verdicts as calling the rules directly."""
    body = {"panel": {"pmax_w": 300, "length_mm": 1000, "width_mm": 500}}
    direct = [
        f for f in engine.check_claims(to_claims(parse(body, ("panel",)))) if f.rule_id.startswith("PV")
    ]
    got = client.post("/api/check/panel", json=body).json()["findings"]
    assert [(f["rule_id"], f["status"]) for f in got] == [(f.rule_id, f.status.value) for f in direct]


def test_battery_route_reads_the_inverter_too(client):
    body = {
        "battery": {
            "chemistry": "lifepo4",
            "nominal_v": 12.8,
            "capacity_ah": 100,
            "max_continuous_discharge_a": 100,
        },
        "inverter": {"continuous_w": 3000},
    }
    out = client.post("/api/check/battery", json=body).json()
    assert all(f["rule_id"].startswith("BT-") for f in out["findings"])
    assert "BT-04" in {f["rule_id"] for f in out["findings"]}


@pytest.mark.parametrize("path", SEEDS, ids=lambda p: p.stem)
def test_kit_route_with_reader_claims_matches_answer_key(client, path):
    seed = _seed(path)
    out = client.post("/api/check/kit", json={"claims": seed["claims"]}).json()
    got = {(f["rule_id"], f["status"]) for f in out["findings"]}
    for exp in seed["expected"]:
        assert (exp["rule_id"], exp["status"]) in got


def test_user_values_override_reader_claims(client):
    claim = {
        "id": "p",
        "component": "panel",
        "field": "pmax_w",
        "value": 900,
        "unit": "W",
        "provenance": {"kind": "quote", "quote": "900W"},
    }
    out = client.post("/api/check/kit", json={"claims": [claim], "panel": {"pmax_w": 100}}).json()
    assert out["input"]["panel"]["pmax_w"] == 100


@pytest.mark.parametrize(
    ("route", "body", "key", "status"),
    [
        ("panel", {"battery": {"nominal_v": 12}}, "unknown_component", 422),
        ("panel", {"panel": {"wattage": 100}}, "unknown_field", 422),
        ("panel", {"panel": {"pmax_w": -5}}, "bad_number", 422),
        ("panel", {"panel": {"pmax_w": True}}, "bad_number", 422),
        ("panel", {"panel": {"pmax_w": "300W"}}, "bad_number", 422),
        ("kit", {"kit": {"min_ambient_c": 1e12}}, "bad_number", 422),
        ("battery", {"battery": {"chemistry": "x" * 500}}, "bad_text", 422),
        ("kit", [1, 2], "bad_json", 422),
        ("kit", {"claims": [{"id": "x"}]}, "bad_claim", 422),
    ],
)
def test_bad_input_is_explained_in_each_language(client, route, body, key, status):
    for locale in config.site()["locales"]:
        r = client.post(f"/api/check/{route}?lang={locale}", json=body)
        assert r.status_code == status
        out = r.json()
        assert out["error"] == key
        assert out["message"] and "{" not in out["message"] and not out["message"].startswith("api.")


def test_signed_fields_accept_zero_and_below(client):
    out = client.post(
        "/api/check/kit", json={"kit": {"min_ambient_c": -5}, "panel": {"temp_coeff_voc_pct_per_c": -0.3}}
    )
    assert out.status_code == 200


def test_repeated_claims_oversized_and_broken_bodies(client):
    limits = config.load("api")["request"]
    many = {
        "claims": [
            {
                "id": f"c{i}",
                "component": "panel",
                "field": "pmax_w",
                "value": 100,
                "unit": "W",
                "provenance": {"kind": "user"},
            }
            for i in range(3)
        ]
    }
    assert client.post("/api/check/kit", json=many).status_code == 200
    big = b'{"panel": {"pmax_w": 1}, "pad": "' + b"x" * limits["max_body_bytes"] + b'"}'
    r = client.post("/api/check/kit", content=big, headers={"content-type": "application/json"})
    assert r.status_code == 413 and r.json()["error"] == "too_large"
    r = client.post("/api/check/kit", content=b"{not json", headers={"content-type": "application/json"})
    assert r.status_code == 422 and r.json()["error"] == "bad_json"


def test_value_count_limit(client, monkeypatch):
    real = config.load("api")
    patched = {**real, "request": {**real["request"], "max_values": 2}}
    monkeypatch.setattr(config, "load", lambda name: patched if name == "api" else _orig(name))
    r = client.post("/api/check/panel", json={"panel": {"pmax_w": 1, "voc_v": 2, "isc_a": 3}})
    assert r.status_code == 422 and r.json()["error"] == "too_many_values"


def test_share_round_trip_keeps_values_only(client):
    seed = _seed(SEEDS[0])
    made = client.post("/api/share", json={"claims": seed["claims"]})
    assert made.status_code == 201
    link = made.json()
    assert link["path"] == config.load("api")["share"]["path"] + link["id"]
    assert link["url"] == config.site()["public_url"] + link["path"]
    again = client.post("/api/share", json={"claims": list(reversed(seed["claims"]))}).json()
    assert again["id"] == link["id"], "the same values give the same link"

    for locale in config.site()["locales"]:
        back = client.get(f"/api/share/{link['id']}?lang={locale}")
        assert back.status_code == 200
        out = back.json()
        assert out["share_id"] == link["id"] and out["locale"] == locale
        direct = client.post("/api/check/kit", json={"claims": seed["claims"]}).json()
        assert out["input"] == direct["input"]
        assert [(f["rule_id"], f["status"]) for f in out["findings"]] == [
            (f["rule_id"], f["status"]) for f in direct["findings"]
        ]

    stored = (config.state_dir() / config.load("api")["share"]["db_file"]).read_bytes()
    for c in seed["claims"]:
        quote = (c.get("provenance") or {}).get("quote")
        if quote and not quote.replace(".", "").isdigit():
            assert quote.encode() not in stored, "listing text must not be stored"


def test_share_errors(client):
    assert client.post("/api/share", json={}).json()["error"] == "empty"
    for sid in ("aaaaaaaaaaaa", "bad-id!!", "A" * 12):
        r = client.get(f"/api/share/{sid}")
        assert r.status_code == 404 and r.json()["error"] == "share_not_found"


def test_every_seeded_claim_is_a_known_field():
    cat = config.load("fields")["components"]
    for path in SEEDS:
        for raw in _seed(path)["claims"]:
            c = Claim.model_validate(raw)
            assert c.field in cat[c.component], f"{path.name}: {c.component}.{c.field}"
            assert cat[c.component][c.field]["unit"] == c.unit, f"{path.name}: {c.component}.{c.field}"


def test_a_use_stated_in_days_is_cited_in_days_in_the_card_language():
    """KT-03 runs on hours derived from days (ADR 0024); the card cites the stated days, localised."""
    c = TestClient(app)
    body = {"usage": {"load": "fridge_2door", "days": 2}, "battery": {"energy_wh": 1280}}
    for lang, word in (("en", "days"), ("ms", "hari")):
        kt = next(
            f
            for f in c.post(f"/api/check/kit?lang={lang}", json=body).json()["findings"]
            if f["rule_id"] == "KT-03"
        )
        used = {i["claim_id"]: (i["value"], i["unit"]) for i in kt["inputs_used"]}
        assert used["usage.days"] == (2, word)
        assert " h " in kt["substitution"]
        sw = c.post(
            f"/api/sweep?lang={lang}", json={**body, "sweep": {"rule_id": "KT-03", "input": "usage.days"}}
        )
        assert sw.status_code == 200 and sw.json()["unit"] == word
