"""Capture the real product states the demo video shows, from the public URL.

    uv run python scripts/video_shots.py <base-url> <out-dir>

Run through the browser queue (ujian-pelayar.sh). Chromium 1440 x 900 at device scale 2 for the browser
frame; WebKit iPhone 13 (light + dark) for the phone frame. Each step presses the real path: pick the
example listing, read it, confirm the values, check, open the math, drag the slider. Element captures
keep their full height so the film can pan down them. Writes shots.json (steps + the stamps seen);
exits 1 when a step fails. The PNGs are work files (video/work/ is not committed).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

# The film's three listings, in order of appearance (docs/decisions/0019-demo-video-script.md).
KIT, PANEL, INVERTER = "seed-005", "seed-001", "seed-003"
SLIDER_STEPS = 9  # frames of the slider sweep, evenly spaced from the listing's value to the top of the track

SET_RANGE = "(el, v) => { el.value = String(v); el.dispatchEvent(new Event('input', {bubbles: true})); }"


def read_example(page, base: str, seed: str) -> None:
    page.goto(base + "/?lang=en", wait_until="networkidle")
    page.click(f"#tab-{seed}")
    page.click(f"#sheet-{seed} .run-example")
    page.wait_for_selector("#confirm-run", timeout=60_000)


def check(page) -> None:
    page.click("#confirm-run")
    page.wait_for_selector(".finding", timeout=30_000)
    page.wait_for_load_state("networkidle")


def stamps(page) -> list[str]:
    return page.eval_on_selector_all(".finding .finding-head .stamp", "els => els.map(e => e.textContent)")


def desktop(browser, base: str, out: Path) -> dict:
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    page = ctx.new_page()
    rep: dict = {}
    page.goto(base + "/?lang=en", wait_until="networkidle")
    page.screenshot(path=str(out / "d-home.png"))
    page.click(f"#tab-{KIT}")
    page.locator(f"#sheet-{KIT}").screenshot(path=str(out / "d-sheet.png"))

    page.click(f"#sheet-{KIT} .run-example")
    page.wait_for_selector("#trace:not([hidden])", timeout=20_000)
    page.wait_for_timeout(400)
    page.locator("#trace").screenshot(path=str(out / "d-trace-run.png"))
    page.wait_for_selector("#confirm-run", timeout=60_000)
    page.locator("#trace").screenshot(path=str(out / "d-trace-done.png"))
    page.locator(".confirm").screenshot(path=str(out / "d-confirm.png"))
    rep["read"] = "ok"
    check(page)
    rep["kit_stamps"] = stamps(page)
    page.locator("#result").screenshot(path=str(out / "d-kit.png"))
    first = page.locator(".finding").first
    first.locator("summary").first.click()
    page.wait_for_timeout(300)
    first.screenshot(path=str(out / "d-kit-math.png"))
    if page.locator(".sun").count():
        page.locator(".sun").first.screenshot(path=str(out / "d-sun.png"))
        rep["sun"] = "ok"
    if page.locator(".ask").count():
        page.locator(".ask").first.screenshot(path=str(out / "d-ask.png"))
        rep["ask"] = "ok"
    page.locator(".readout").screenshot(path=str(out / "d-readout.png"))

    for name, seed in (("panel", PANEL), ("inverter", INVERTER)):
        read_example(page, base, seed)
        check(page)
        rep[f"{name}_stamps"] = stamps(page)
        card = page.locator(".finding").first
        card.screenshot(path=str(out / f"d-{name}.png"))
        card.locator("summary").first.click()
        page.wait_for_timeout(300)
        card.screenshot(path=str(out / f"d-{name}-math.png"))
        if name == "panel":
            rep["slider"] = sweep(page, out)
    ctx.close()
    return rep


def sweep(page, out: Path) -> list[str]:
    """Drag the first card's slider in even steps; capture the card at each step."""
    rng = page.locator(".finding .slide input[type=range]").first
    if not rng.count():
        return []
    rng.scroll_into_view_if_needed()
    page.wait_for_timeout(800)  # the sweep request fills the track
    card = page.locator(".finding").first
    lo = float(rng.get_attribute("value"))
    seen = []
    # downwards from the listing's value toward zero: the claimed watts become physically possible
    for i in range(SLIDER_STEPS):
        v = lo - (lo * 0.95) * i / (SLIDER_STEPS - 1)
        rng.evaluate(SET_RANGE, v)
        page.wait_for_timeout(150)
        card.screenshot(path=str(out / f"d-slide-{i}.png"))
        seen.append(card.locator(".finding-head .stamp").first.text_content() or "")
    return seen


def phone(p, base: str, out: Path) -> dict:
    rep = {}
    dev = p.devices["iPhone 13"]
    browser = p.webkit.launch()
    for scheme in ("light", "dark"):
        ctx = browser.new_context(**dev, color_scheme=scheme)
        page = ctx.new_page()
        page.goto(base + "/?lang=en", wait_until="networkidle")
        page.screenshot(path=str(out / f"p-{scheme}-home.png"))
        read_example(page, base, KIT)
        check(page)
        page.locator(".finding").first.scroll_into_view_if_needed()
        page.evaluate("() => window.scrollBy(0, -80)")
        page.wait_for_timeout(300)
        page.screenshot(path=str(out / f"p-{scheme}-kit.png"))
        rep[scheme] = stamps(page)
        ctx.close()
    browser.close()
    return rep


def main() -> int:
    base, out = sys.argv[1].rstrip("/"), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    rep: dict = {"base": base}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        rep["desktop"] = desktop(browser, base, out)
        browser.close()
        rep["phone"] = phone(p, base, out)
    (out / "shots.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(rep, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
