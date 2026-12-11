"""Browser checks on the rendered home page: styles applied, no sideways scroll.

Skipped when Playwright browsers are not installed (plain GitHub CI); the
Depot gate installs chromium + webkit and runs them.
"""

import socket
import threading
import time

import pytest
import uvicorn

from nyata.app import app

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def base_url():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


PROBE = """async () => {
  await document.fonts.ready;
  const el = document.documentElement;
  // Sample every animation across its timeline: entrance transforms must not
  // widen the page either, not only the resting state.
  let overflow = -Infinity;
  const anims = document.getAnimations();
  anims.forEach(a => a.pause());
  for (const f of [0, 0.25, 0.5, 0.75, 1]) {
    for (const a of anims) {
      const t = a.effect.getComputedTiming();
      a.currentTime = (t.delay || 0) + f * t.activeDuration;
    }
    overflow = Math.max(overflow, el.scrollWidth - el.clientWidth);
  }
  anims.forEach(a => a.finish());
  const sheet = [...document.styleSheets].find(s => s.href && s.href.includes('/static/site.css'));
  return {
    font: getComputedStyle(document.body).fontFamily,
    figtree: document.fonts.check('16px Figtree'),
    rules: sheet ? sheet.cssRules.length : 0,
    overflow: Math.max(overflow, el.scrollWidth - el.clientWidth),
    markWidth: document.querySelector('.mark').getBoundingClientRect().width,
  };
}"""


def _launch(p, engine):
    try:
        return getattr(p, engine).launch()
    except Exception as exc:  # browser binary missing on this runner
        pytest.skip(f"{engine} not installed: {exc}")


@pytest.mark.parametrize("engine,device", [("chromium", None), ("webkit", "iPhone 13")])
def test_home_styled_and_no_sideways_scroll(base_url, engine, device):
    with sync_api.sync_playwright() as p:
        browser = _launch(p, engine)
        ctx = (
            browser.new_context(**p.devices[device])
            if device
            else browser.new_context(viewport={"width": 320, "height": 700})
        )
        page = ctx.new_page()
        for lang in ("en", "ms"):
            page.goto(f"{base_url}/?lang={lang}", wait_until="networkidle")
            r = page.evaluate(PROBE)
            assert "Figtree" in r["font"] and r["figtree"], r
            assert r["rules"] > 0, r
            assert r["markWidth"] < 80, r
            assert r["overflow"] <= 0, r
        browser.close()


@pytest.mark.parametrize("engine,device", [("chromium", None), ("webkit", "iPhone 13")])
def test_judge_path_example_math_and_share(base_url, engine, device):
    """Press the first example, open the math, make a share link and open it: the same verdicts come back."""
    with sync_api.sync_playwright() as p:
        browser = _launch(p, engine)
        ctx = browser.new_context(**p.devices[device]) if device else browser.new_context()
        page = ctx.new_page()
        page.goto(f"{base_url}/?lang=en", wait_until="networkidle")
        page.click(".sheet:not([hidden]) .run-example")
        page.wait_for_selector(".finding")
        first = page.locator(".finding").first
        first.locator("summary").click()
        assert first.locator(".math dd").count() >= 2
        statuses = page.locator(".finding .stamp").all_inner_texts()
        assert len(statuses) == page.locator(".finding").count() > 0
        page.click("#share-make")
        page.wait_for_selector("#share-out:not([hidden])")
        url = page.input_value("#share-url")
        assert "/s/" in url
        path = url[url.index("/s/") :]
        page.goto(base_url + path, wait_until="networkidle")
        page.wait_for_selector(".finding")
        assert page.locator(".finding .stamp").all_inner_texts() == statuses
        assert page.locator("#share-notice").is_visible()
        assert (
            page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
        )
        browser.close()
