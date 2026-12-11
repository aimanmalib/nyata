"""Sun hours by location (PRD K11, K12): PVGIS first, NASA cross-check, cache, Unverifiable when both fail."""

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from nyata import config, sunlight
from nyata.app import app
from nyata.inputs import to_claims

FIX = Path(__file__).resolve().parent / "fixtures" / "sun"
RECORDED = {p.stem: json.loads(p.read_text()) for p in sorted(FIX.glob("*.json"))}
SEA = {"MY", "SG", "BN", "ID", "TH", "PH", "VN", "KH", "MM", "LA", "TL"}

# A recreated set: 2 x 200 W panels, MPPT 30 A, 12.8 V 100 Ah LiFePO4; promises a 1 HP aircond 8 h at night.
SET = {
    "panel": {"pmax_w": 200},
    "kit": {"panel_count": 2},
    "controller": {"type": "mppt", "rated_current_a": 30, "battery_v": 12},
    "battery": {"chemistry": "lifepo4", "nominal_v": 12.8, "capacity_ah": 100},
    "usage": {"load": "aircond_1hp", "hours": 8, "period": "night"},
}


def recorded(name, pvgis=True, nasa=True):
    rec = RECORDED[name]

    def fetch(url, params):
        if url == sunlight.settings()["pvgis"]["url"] and pvgis:
            return rec["pvgis"]
        if url == sunlight.settings()["nasa"]["url"] and nasa:
            return rec["nasa"]
        raise httpx.ConnectError("down")

    return fetch


def place_near(rec):
    return min(sunlight.places(), key=lambda p: abs(p["lat"] - rec["lat"]) + abs(p["lon"] - rec["lon"]))


def test_three_recorded_locations_exist():
    assert len(RECORDED) >= 3


@pytest.mark.parametrize("name", sorted(RECORDED))
def test_lookup_reads_both_sources(name):
    rec = RECORDED[name]
    sun = sunlight.lookup(rec["lat"], rec["lon"], recorded(name))
    monthly = sunlight._pvgis(rec["pvgis"])["monthly"]
    assert sun["plane"] == "optimal_tilt" and sun["source"]["name"] == sunlight.settings()["pvgis"]["name"]
    assert sun["peak_sun_hours"] == round(sunlight._avg(monthly), 2)
    assert min(monthly) <= sun["peak_sun_hours"] <= max(monthly)
    assert sun["worst_month"]["peak_sun_hours"] == round(min(monthly), 2)
    assert sun["min_ambient_c"] == min(
        rec["nasa"]["properties"]["parameter"]["T2M_MIN"][m] for m in sunlight.MONTHS
    )
    cc = sun["cross_check"]
    assert cc["difference_pct"] == pytest.approx(
        (cc["nasa_horizontal"] - cc["pvgis_horizontal"]) / cc["pvgis_horizontal"] * 100, abs=0.2
    )


# Read by hand from the recorded PVGIS answers (optimal tilt, mean of the 12 months).
# Pinned so that reading the wrong PVGIS column (e.g. the horizontal plane) turns this red.
READ_TILTED = {"bangkok": (5.26, 7, 4.35), "kota_kinabalu": (5.05, 1, 4.50), "kuala_lumpur": (5.05, 12, 4.39)}


@pytest.mark.parametrize("name", sorted(READ_TILTED))
def test_lookup_reads_the_tilted_plane(name):
    rec = RECORDED[name]
    sun = sunlight.lookup(rec["lat"], rec["lon"], recorded(name))
    avg, month, worst = READ_TILTED[name]
    assert sun["peak_sun_hours"] == pytest.approx(avg, abs=0.005)
    assert sun["worst_month"] == {"month": month, "peak_sun_hours": pytest.approx(worst, abs=0.005)}
    assert sun["peak_sun_hours"] > sun["cross_check"]["pvgis_horizontal"]


def test_answers_are_cached_by_grid_cell():
    rec = RECORDED["kuala_lumpur"]
    first = sunlight.lookup(rec["lat"], rec["lon"], recorded("kuala_lumpur"))
    again = sunlight.lookup(
        rec["lat"] + 0.01, rec["lon"] - 0.01, recorded("kuala_lumpur", pvgis=False, nasa=False)
    )
    assert again == first


def test_stale_cache_beats_no_answer(monkeypatch):
    rec = RECORDED["bangkok"]
    first = sunlight.lookup(rec["lat"], rec["lon"], recorded("bangkok"))
    real = sunlight.settings()
    monkeypatch.setattr(sunlight, "settings", lambda: {**real, "cache_days": 0})
    assert sunlight.lookup(rec["lat"], rec["lon"], recorded("bangkok", pvgis=False, nasa=False)) == first


def test_pvgis_down_uses_nasa_horizontal():
    rec = RECORDED["kota_kinabalu"]
    sun = sunlight.lookup(rec["lat"], rec["lon"], recorded("kota_kinabalu", pvgis=False))
    nasa = rec["nasa"]["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    assert sun["plane"] == "horizontal" and sun["cross_check"] is None
    assert sun["peak_sun_hours"] == pytest.approx(nasa["ANN"], abs=0.05)


def test_both_down_leaves_sun_hours_unknown():
    rec = RECORDED["kota_kinabalu"]
    sun = sunlight.lookup(rec["lat"], rec["lon"], recorded("kota_kinabalu", pvgis=False, nasa=False))
    assert sun["peak_sun_hours"] is None and sun["min_ambient_c"] is None and sun["source"] is None


def test_unreadable_answer_counts_as_down():
    rec = RECORDED["bangkok"]
    sun = sunlight.lookup(rec["lat"], rec["lon"], lambda url, params: {"outputs": {}})
    assert sun["peak_sun_hours"] is None


def test_places_are_southeast_asian_and_credited():
    doc = config.load("places")
    ids = [p["id"] for p in doc["places"]]
    assert 55 <= len(ids) <= 70 and len(set(ids)) == len(ids)
    assert {p["country"] for p in doc["places"]} <= SEA
    assert doc["attribution"]["license"] == "CC BY 4.0" and doc["attribution"]["url"].startswith("https://")
    for p in doc["places"]:
        assert -12 <= p["lat"] <= 29 and 92 <= p["lon"] <= 142, p
    assert doc["default_place"] in ids


# ---- through the API -------------------------------------------------------------------------------


@pytest.fixture
def client():
    return TestClient(app)


@pytest.mark.parametrize("name", sorted(RECORDED))
def test_usage_promise_is_judged_at_three_locations(name, client, monkeypatch):
    monkeypatch.setattr(sunlight, "fetch_json", recorded(name))
    place = place_near(RECORDED[name])
    r = client.post("/api/check/kit", json={**SET, "site": {"place": place["id"]}})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["sun"]["place"]["id"] == place["id"]
    assert out["input"]["kit"]["peak_sun_hours"] == out["sun"]["peak_sun_hours"]
    assert out["input"]["kit"]["min_ambient_c"] == out["sun"]["min_ambient_c"]
    kt = {f["rule_id"]: f for f in out["findings"]}
    assert kt["KT-03"]["status"] in {"possible", "unsupported"}
    assert f"x {out['sun']['peak_sun_hours']} h" in kt["KT-03"]["substitution"]


def test_lat_lon_site_works(client, monkeypatch):
    monkeypatch.setattr(sunlight, "fetch_json", recorded("bangkok"))
    rec = RECORDED["bangkok"]
    out = client.post("/api/check/kit", json={**SET, "site": {"lat": rec["lat"], "lon": rec["lon"]}}).json()
    assert out["sun"]["place"] is None and out["sun"]["filled"] == ["kit.peak_sun_hours", "kit.min_ambient_c"]


def test_typed_sun_hours_win(client, monkeypatch):
    monkeypatch.setattr(sunlight, "fetch_json", recorded("bangkok"))
    body = {
        **SET,
        "kit": {"panel_count": 2, "peak_sun_hours": 3},
        "site": {"place": config.load("places")["default_place"]},
    }
    out = client.post("/api/check/kit", json=body).json()
    assert out["input"]["kit"]["peak_sun_hours"] == 3 and "kit.peak_sun_hours" not in out["sun"]["filled"]


def test_both_sources_down_makes_yield_unverifiable(client):
    body = {**SET, "site": {"place": config.load("places")["default_place"]}}
    out = client.post("/api/check/kit", json=body).json()
    assert out["sun"]["peak_sun_hours"] is None and "peak_sun_hours" not in out["input"]["kit"]
    kt01 = [f for f in out["findings"] if f["rule_id"] == "KT-01"]
    assert all(f["status"] == "unverifiable" for f in kt01)


@pytest.mark.parametrize(
    "site", [{"place": -1}, {"lat": 91, "lon": 0}, {"lat": "3", "lon": 101}, "kl", {"lat": True, "lon": 1}]
)
def test_bad_site_is_refused_in_both_languages(client, site):
    for locale in config.site()["locales"]:
        r = client.post(f"/api/check/kit?lang={locale}", json={**SET, "site": site})
        assert r.status_code == 422 and r.json()["error"] == "bad_site" and r.json()["message"]


def test_numbers_stay_on_the_line_with_their_units():
    for locale in config.site()["locales"]:
        for key, text in config.messages(locale)["site"].items():
            for unit in ("°C", "h", "j", "%"):
                assert f"}} {unit}" not in text, (locale, key, unit)


def test_filled_values_reach_the_engine_as_assumptions():
    rec = RECORDED["kuala_lumpur"]
    values = {"kit": {"min_ambient_c": 20}, "panel": {"pmax_w": 200}}
    sun = sunlight.apply({"lat": rec["lat"], "lon": rec["lon"]}, values, recorded("kuala_lumpur"))
    claims = {c.id: c for c in to_claims(values, sunlight.assumptions(sun))}
    filled = claims["kit.peak_sun_hours"]
    assert filled.provenance.kind == "assumption" and not filled.edited_by_user
    assert sunlight.settings()["pvgis"]["name"] in filled.provenance.note
    assert claims["kit.min_ambient_c"].provenance.kind == "user"
    assert claims["panel.pmax_w"].provenance.kind == "user"
