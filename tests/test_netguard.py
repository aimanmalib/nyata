"""Client address (PRD K14) and the 30-a-minute limit on API routes (PRD K13)."""

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from nyata import config
from nyata.app import app
from nyata.netguard import RateLimiter, client_ip

CF = config.load("api")["client_ip"]["cloudflare"]
CF_V4 = CF["ipv4"][0].split("/")[0]  # first address of a published Cloudflare range
CF_V6 = CF["ipv6"][0].split("/")[0] + "1"
PROXY = "172.18.0.5"  # a Traefik container on the private Docker network


def _req(peer, **headers):
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [(k.replace("_", "-").encode(), v.encode()) for k, v in headers.items()],
        "client": (peer, 1234),
    }
    return Request(scope)


@pytest.mark.parametrize(
    ("peer", "headers", "expected"),
    [
        # Cloudflare -> Traefik -> app: believe cf-connecting-ip.
        (PROXY, {"x_forwarded_for": CF_V4, "cf_connecting_ip": "203.0.113.7"}, "203.0.113.7"),
        (
            PROXY,
            {"x_forwarded_for": f"198.51.100.1, {CF_V6}", "cf_connecting_ip": "2001:db8::9"},
            "2001:db8::9",
        ),
        # Grey-cloud or direct hit on Traefik: the header is anyone's to write, so ignore it.
        (PROXY, {"x_forwarded_for": "198.51.100.1", "cf_connecting_ip": "203.0.113.7"}, "198.51.100.1"),
        # A spoofed Cloudflare address early in the chain does not count; only the last hop does.
        (
            PROXY,
            {"x_forwarded_for": f"{CF_V4}, 198.51.100.2", "cf_connecting_ip": "203.0.113.7"},
            "198.51.100.2",
        ),
        # Straight to the app from the internet: forwarded headers are not trusted at all.
        ("198.51.100.3", {"x_forwarded_for": CF_V4, "cf_connecting_ip": "203.0.113.7"}, "198.51.100.3"),
        # Cloudflare hop with a garbage header: fall back to the hop.
        (PROXY, {"x_forwarded_for": CF_V4, "cf_connecting_ip": "not-an-ip"}, CF_V4),
        # Proxy with no forwarded header: the proxy itself.
        (PROXY, {}, PROXY),
    ],
)
def test_client_ip(peer, headers, expected):
    assert client_ip(_req(peer, **headers)) == expected


def test_rate_limiter_window_slides():
    now = [0.0]
    rl = RateLimiter(requests=3, window_s=60, max_tracked=10, clock=lambda: now[0])
    assert [rl.hit("a") for _ in range(3)] == [0, 0, 0]
    assert rl.hit("a") == pytest.approx(60)
    assert rl.hit("b") == 0, "each address has its own window"
    now[0] = 59.5
    assert rl.hit("a") == pytest.approx(0.5)
    now[0] = 60.0
    assert rl.hit("a") == 0, "the oldest hit left the window"


def test_rate_limiter_forgets_the_oldest_address_when_full():
    rl = RateLimiter(requests=1, window_s=60, max_tracked=2, clock=lambda: 0.0)
    rl.hit("a"), rl.hit("b"), rl.hit("c")
    assert rl.hit("a") == 0, "a was dropped to keep memory bounded"
    assert rl.hit("c") > 0


def test_api_allows_the_configured_rate_then_answers_429_in_each_language():
    client = TestClient(app)
    allowed = config.load("api")["rate_limit"]["requests"]
    body = {"panel": {"pmax_w": 100}}
    for _ in range(allowed):
        assert client.post("/api/check/panel", json=body).status_code == 200
    for locale in config.site()["locales"]:
        r = client.post(
            f"/api/check/panel?lang={locale}", json=body, headers={"cf-connecting-ip": "203.0.113.9"}
        )
        assert r.status_code == 429, (
            "a forged cf-connecting-ip from a non-Cloudflare peer does not reset the limit"
        )
        assert int(r.headers["retry-after"]) >= 1
        assert r.json()["error"] == "rate_limited"
        assert r.json()["message"] == config.messages(locale)["api"]["errors"]["rate_limited"]
    assert client.get("/").status_code == 200, "pages are not rate limited"
    assert client.get("/healthz").status_code == 200
