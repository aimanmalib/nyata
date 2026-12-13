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
    """Read the first example, confirm its values, open the math, make a share link and open it: the same
    verdicts come back. Without a model key the reading is the recorded one, under an honest banner."""
    with sync_api.sync_playwright() as p:
        browser = _launch(p, engine)
        ctx = browser.new_context(**p.devices[device]) if device else browser.new_context()
        page = ctx.new_page()
        page.goto(f"{base_url}/?lang=en", wait_until="networkidle")
        page.click(".sheet:not([hidden]) .run-example")
        page.wait_for_selector("#confirm-run")
        assert page.locator(".claim .evidence q").count() == page.locator(".claim").count() > 0
        assert page.locator('#read-banner[data-kind="replay"]').is_visible()
        page.click("#confirm-run")
        page.wait_for_selector('.step[data-stage="prove"][data-state="done"]')
        assert page.locator('.step[data-state="done"]').count() == 4
        assert page.locator(".plain p").count() >= 2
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


@pytest.mark.parametrize("engine,device", [("chromium", None), ("webkit", "iPhone 13")])
def test_pasted_listing_with_a_picture_falls_back_to_the_form(base_url, engine, device, tmp_path):
    """A listing nobody recorded, with no model key: the trace says nothing was read and the form opens."""
    picture = tmp_path / "listing.png"
    picture.write_bytes(
        bytes.fromhex(
            "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
            "1f15c4890000000d49444154789c6360f8ffff3f0005fe02fea7d6a4a20000000049454e44ae426082"
        )
    )
    with sync_api.sync_playwright() as p:
        browser = _launch(p, engine)
        ctx = (
            browser.new_context(**p.devices[device])
            if device
            else browser.new_context(viewport={"width": 320, "height": 700})
        )
        page = ctx.new_page()
        page.goto(f"{base_url}/?lang=ms", wait_until="networkidle")
        page.fill("#listing-text", "Panel 999W mono baru, murah")
        page.set_input_files("#listing-images", str(picture))
        assert page.locator("#thumbs li").count() == 1
        page.click("#reader button[type=submit]")
        page.wait_for_selector('.step[data-stage="reason"][data-state="empty"]')
        assert page.locator('#read-banner[data-kind="unavailable"]').is_visible()
        assert page.locator("#manual").get_attribute("open") is not None
        overflow = page.evaluate(
            "document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0
        browser.close()


@pytest.mark.parametrize("engine,device", [("chromium", None), ("webkit", "iPhone 13")])
def test_location_sun_chart_and_seller_questions(base_url, engine, device, monkeypatch):
    """Manual values + a picked town: the sun panel shows 12 months and its sources, the usage promise is
    judged, and the missing battery voltage becomes a question the person can switch to Indonesian."""
    import json
    from pathlib import Path

    from nyata import sunlight

    rec = {
        p.stem: json.loads(p.read_text())
        for p in (Path(__file__).resolve().parent / "fixtures" / "sun").glob("*.json")
    }

    def fetch(url, params):
        lat = params.get("lat", params.get("latitude"))
        name = "bangkok" if lat > 10 else "kuala_lumpur"
        return rec[name]["pvgis" if "jrc" in url else "nasa"]

    monkeypatch.setattr(sunlight, "fetch_json", fetch)
    with sync_api.sync_playwright() as p:
        browser = _launch(p, engine)
        ctx = (
            browser.new_context(**p.devices[device])
            if device
            else browser.new_context(viewport={"width": 320, "height": 700})
        )
        page = ctx.new_page()
        page.goto(f"{base_url}/?lang=en", wait_until="networkidle")
        page.click("#manual summary")
        for name, value in {
            "panel.pmax_w": "200",
            "kit.panel_count": "2",
            "battery.capacity_ah": "100",
            "usage.load_w": "320",
            "usage.hours": "8",
        }.items():
            page.fill(f'[name="{name}"]', value)
        page.click("#manual-form button[type=submit]")
        page.wait_for_selector(".sun .sun-chart")
        assert page.locator(".sun-chart .bar").count() == 12
        assert page.locator(".sun-chart .bar.worst").count() == 1
        assert "Kuala Lumpur" in page.inner_text(".sun h3")
        assert page.input_value('[name="kit.peak_sun_hours"]')
        assert page.locator(".finding").filter(has_text="KT-03").count() == 1
        assert page.locator(".ask textarea").input_value().splitlines()[1].startswith("1. ")
        page.click('label[for="ask-id"]')
        assert page.locator(".ask textarea").input_value().startswith("Halo")
        hidden = page.evaluate(
            "(t => t.scrollHeight - t.clientHeight)(document.querySelector('.ask textarea'))"
        )
        assert hidden <= 2, "the whole draft shows without scrolling inside the box"
        page.select_option("#site-place", label="Bangkok")
        page.wait_for_function("document.querySelector('.sun h3')?.textContent.includes('Bangkok')")
        overflow = page.evaluate(
            "document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0
        browser.close()


SET = """([sel, v]) => {
  const i = document.querySelector(sel);
  i.value = String(v);
  i.dispatchEvent(new Event("input", { bubbles: true }));
  return i.closest(".finding").className;
}"""


@pytest.mark.parametrize("engine,device", [("chromium", None), ("webkit", "iPhone 13")])
def test_card_slider_flips_the_verdict_at_the_sourced_limit(base_url, engine, device):
    """Seeded listing 1 claims 300 W from a 1000 x 500 mm panel. Sliding its power across the
    certified-efficiency record turns the card from Impossible to not Impossible one step either side,
    with no new check request; Home on the keyboard goes to the bottom of the range."""
    from nyata import config

    b = config.bounds()
    record = b["eta_certified_max"]["value"] * b["stc_irradiance"]["value"] * 0.5
    with sync_api.sync_playwright() as p:
        browser = _launch(p, engine)
        ctx = browser.new_context(**p.devices[device]) if device else browser.new_context()
        page = ctx.new_page()
        page.goto(f"{base_url}/?lang=en", wait_until="networkidle")
        page.click(".sheet:not([hidden]) .run-example")
        page.click("#confirm-run")
        sel = '.slide input[data-rule="PV-01"]'
        page.wait_for_selector(sel)
        card = page.locator(".finding", has=page.locator(sel))
        assert "is-impossible" in card.get_attribute("class")
        listed_sub = card.locator(".math-sub").text_content()
        page.focus(sel)
        page.wait_for_selector('.slide[data-state="ready"]:has(input[data-rule="PV-01"])')
        step = float(page.get_attribute(sel, "step"))
        lo = float(page.get_attribute(sel, "min"))
        below = lo + step * ((record - lo) // step)
        if below >= record:
            below -= step
        checks = []
        page.on("request", lambda r: checks.append(r.url) if "/api/check" in r.url else None)
        assert "is-impossible" not in page.evaluate(SET, [sel, below])
        assert "is-impossible" in page.evaluate(SET, [sel, below + step])
        assert card.locator(".finding-msg").inner_text()
        page.evaluate(SET, [sel, below])
        assert (
            card.locator('.math [data-input="panel.pmax_w"]').text_content()
            == card.locator(".slide-val").inner_text()
        )
        assert card.locator(".math-sub").text_content() != listed_sub
        page.keyboard.press("Home")
        assert "is-impossible" not in card.get_attribute("class")
        assert card.locator(".slide-flip").count() >= 1
        card.locator(".slide-reset").click()
        assert "is-impossible" in card.get_attribute("class")
        assert card.locator(".math-sub").text_content() == listed_sub
        assert checks == []
        assert (
            page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0
        )
        browser.close()


@pytest.mark.parametrize(
    "engine,device,lang,word",
    [("chromium", None, "en", "days"), ("webkit", "iPhone 13", "ms", "hari")],
)
def test_slider_on_a_use_stated_in_days_speaks_days(base_url, engine, device, lang, word):
    """'Runs a fridge 2 days' (ADR 0024): the rules see 48 h, but the card's slider and its
    'Values used' cell move the number the listing gave, in days, and the substitution shows hours.
    Regression: the slider read the value from days and the unit from the derived hours ('2 h')."""
    from nyata import config

    hpd = float(config.llm()["usage_parser"]["hours_per_day"])
    body = {"usage": {"load": "fridge_2door", "days": 2}, "battery": {"energy_wh": 1280}}
    with sync_api.sync_playwright() as p:
        browser = _launch(p, engine)
        ctx = browser.new_context(**p.devices[device]) if device else browser.new_context()
        page = ctx.new_page()
        made = page.request.post(f"{base_url}/api/share?lang={lang}", data=body).json()
        page.goto(f"{base_url}{made['path']}?lang={lang}", wait_until="networkidle")
        sel = '.slide input[data-rule="KT-03"]'
        page.wait_for_selector(sel)
        card = page.locator(".finding", has=page.locator(sel))
        cell = card.locator('.math [data-input="usage.days"]')
        assert card.locator(".slide-val").inner_text() == f"2 {word}"
        assert cell.text_content() == f"2 {word}"
        assert f"{2 * hpd:g} h" in card.locator(".math-sub").text_content()
        page.focus(sel)
        page.wait_for_selector('.slide[data-state="ready"]:has(input[data-rule="KT-03"])')
        assert word in card.locator(".slide-flips").inner_text()
        page.evaluate(SET, [sel, 1])
        assert card.locator(".slide-val").inner_text() == f"1 {word}"
        assert cell.text_content() == f"1 {word}"
        assert f"{hpd:g} h" in card.locator(".math-sub").text_content()
        browser.close()
