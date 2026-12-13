from fastapi.testclient import TestClient

from nyata.app import app


def test_healthz_ok():
    r = TestClient(app).get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["name"]


def test_home_renders_each_locale_from_config():
    from nyata import config

    client = TestClient(app)
    for code in config.site()["locales"]:
        r = client.get(f"/?lang={code}")
        assert r.status_code == 200
        assert f'<html lang="{code}">' in r.text
        assert config.messages(code)["app"]["tagline"] in r.text
        for label in config.messages(code)["status"].values():
            assert label in r.text


def test_home_follows_accept_language_and_falls_back():
    client = TestClient(app)
    assert '<html lang="ms">' in client.get("/", headers={"accept-language": "ms-MY,ms;q=0.9"}).text
    assert '<html lang="en">' in client.get("/?lang=xx", headers={"accept-language": "fr"}).text


def test_home_headers_noindex_and_no_transform(monkeypatch):
    from nyata import config

    r = TestClient(app).get("/")
    assert "no-transform" in r.headers["cache-control"]
    if config.site().get("noindex"):
        assert r.headers["x-robots-tag"] == "noindex"
        assert 'name="robots" content="noindex"' in r.text


def test_static_assets_served():
    client = TestClient(app)
    for path in ("/static/site.css", "/static/mark.svg", "/static/fonts/figtree-latin.woff2"):
        assert client.get(path).status_code == 200


def test_asset_links_are_root_relative_behind_https_proxy():
    """Behind traefik/Cloudflare the app sees plain http; absolute http:// asset
    links would be blocked as mixed content on the https page."""
    import re

    client = TestClient(app, base_url="http://nyata.example")
    html = client.get("/", headers={"x-forwarded-proto": "https"}).text
    assert 'href="http://' not in html and 'src="http://' not in html
    refs = re.findall(r'(?:href|src)="(/static/[^"]+)"', html)
    assert any(r.startswith("/static/site.css") for r in refs)
    for ref in refs:
        assert client.get(ref.split("?")[0]).status_code == 200


def test_deck_pdf_is_the_repo_file():
    import hashlib

    from nyata import config

    deck = config.site()["deck"]
    r = TestClient(app).get(deck["route"])
    path = config.ROOT / deck["file"]
    assert path.is_file(), "docs/deck.pdf is committed (python3 -P -E ~/hackathon/pakej dek .)"
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:5] == b"%PDF-"
    assert hashlib.sha256(r.content).hexdigest() == hashlib.sha256(path.read_bytes()).hexdigest()


def test_deck_pdf_is_not_held_by_edge_caches():
    """An edge-cached old deck outlived a re-render by hours (1.2.4); the route sends a revalidate header."""
    from nyata import config

    deck = config.site()["deck"]
    r = TestClient(app).get(deck["route"])
    assert r.headers["cache-control"] == deck["cache_control"]
    assert "no-cache" in deck["cache_control"] or "no-store" in deck["cache_control"]


def test_deck_record_matches_pdf():
    """deck/JANA.json is written with the PDF by the deck engine; a hand-edited PDF breaks the pair."""
    import hashlib
    import json

    from nyata import config

    record = json.loads((config.ROOT / "deck" / "JANA.json").read_text(encoding="utf-8"))
    pdf = config.ROOT / record["pdf"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == record["sha256_pdf"]
    assert record["slaid"] <= 12


def test_head_answers_on_pages_and_health():
    """Uptime checkers and link-preview bots send HEAD first; a 405 there reads as a dead site."""
    client = TestClient(app)
    for path in ("/", "/healthz", "/robots.txt", "/favicon.ico"):
        r = client.head(path)
        assert r.status_code == 200, path
        assert r.content == b""


def test_robots_lets_preview_bots_read_pages():
    from nyata import config

    r = TestClient(app).get("/robots.txt")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    lines = r.text.splitlines()
    assert lines == config.site()["robots"]["lines"]
    assert "Disallow: /" not in lines
    assert "Allow: /" in lines


def test_favicon_is_an_ico_with_the_small_sizes():
    import struct

    r = TestClient(app).get("/favicon.ico")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/x-icon"
    reserved, kind, count = struct.unpack("<HHH", r.content[:6])
    assert (reserved, kind) == (0, 1)
    sizes = {r.content[6 + 16 * i] for i in range(count)}
    assert {16, 32} <= sizes


def test_pack_ico_offsets_point_at_each_png():
    import struct

    from scripts.make_favicon import pack_ico

    blobs = [(16, b"\x89PNG-a"), (32, b"\x89PNG-bb")]
    ico = pack_ico(blobs)
    for i, (_size, png) in enumerate(blobs):
        length, offset = struct.unpack("<II", ico[6 + 16 * i + 8 : 6 + 16 * i + 16])
        assert ico[offset : offset + length] == png


def test_public_site_is_indexable():
    """The site went public at P10: no noindex header or tag on the home page."""
    from nyata import config

    assert config.site()["noindex"] is False
    r = TestClient(app).get("/")
    assert "x-robots-tag" not in r.headers
    assert 'content="noindex"' not in r.text
