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
