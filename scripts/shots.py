"""Press the judge's path in real browsers and save screenshots + measurements.

    uv run python scripts/shots.py <base-url> <out-dir>

WebKit iPhone 13 (light + dark), Chromium 1440 desktop (light + dark), Chromium 320 px.
For each: open the page, press the first example, wait for the verdict, open the math,
check nothing scrolls sideways, then time the manual form from press to verdict.
Writes report.json next to the PNGs; exits 1 when a step fails.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OVERFLOW = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
FORM = {"panel.pmax_w": "300", "panel.length_mm": "1000", "panel.width_mm": "500"}


def run_face(browser, base: str, out: Path, name: str, scheme: str, **ctx) -> dict:
    page = browser.new_context(color_scheme=scheme, **ctx).new_page()
    steps: dict = {"face": name}
    page.goto(base + "/?lang=en", wait_until="networkidle")
    page.click(".sheet:not([hidden]) .run-example")
    # Since the reader landed (P4b) an example is read first, then the buyer confirms the values.
    page.wait_for_selector("#confirm-run", timeout=60_000)
    steps["click-example"] = "ok"
    page.click("#confirm-run")
    page.wait_for_selector(".finding", timeout=30_000)
    steps["click-confirm"] = "ok"
    steps["first_status"] = page.inner_text(".finding .stamp")
    page.click(".finding summary")
    steps["math-open"] = "ok" if page.is_visible(".finding .math") else "fail"
    steps["overflow_px"] = page.evaluate(OVERFLOW)
    page.evaluate("window.scrollBy(0, 2000)")
    page.wait_for_timeout(300)
    steps["overflow_scrolled_px"] = page.evaluate(OVERFLOW)
    steps["favicon"] = page.request.get(base + "/favicon.ico").status
    page.locator("#check").screenshot(path=str(out / f"{name}-verdict.png"))
    page.screenshot(path=str(out / f"{name}-top.png"))
    # manual form, timed from press to verdict
    page.goto(base + "/?lang=en", wait_until="networkidle")
    page.click("#manual > summary")
    for field, value in FORM.items():
        page.fill(f'[name="{field}"]', value)
    t0 = time.perf_counter()
    # The phone layout keeps the submit button off-screen; submit the form itself, as the button would.
    page.eval_on_selector("#manual-form", "f => f.requestSubmit()")
    page.wait_for_selector(".finding", timeout=10_000)
    steps["manual_form_s"] = round(time.perf_counter() - t0, 3)
    steps["overflow_form_px"] = page.evaluate(OVERFLOW)
    page.context.close()
    return steps


def main() -> int:
    base, out = sys.argv[1].rstrip("/"), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    report = []
    with sync_playwright() as p:
        webkit = p.webkit.launch()
        chromium = p.chromium.launch()
        iphone = p.devices["iPhone 13"]
        faces = [
            (webkit, "iphone13-light", "light", iphone),
            (webkit, "iphone13-dark", "dark", iphone),
            (chromium, "desktop-light", "light", {"viewport": {"width": 1440, "height": 1000}}),
            (chromium, "desktop-dark", "dark", {"viewport": {"width": 1440, "height": 1000}}),
            (chromium, "w320-light", "light", {"viewport": {"width": 320, "height": 800}}),
        ]
        # Every face comes from one IP, and the site limits each IP per window (config/api.json); one face
        # already uses a good share of it, so wait out the window between faces instead of reading a 429.
        gap_s = json.loads((ROOT / "config" / "api.json").read_text())["rate_limit"]["window_s"]
        for i, (browser, name, scheme, ctx) in enumerate(faces):
            if i:
                time.sleep(gap_s)
            try:
                report.append(run_face(browser, base, out, name, scheme, **ctx))
            except Exception as exc:  # report every face, then fail
                report.append({"face": name, "error": str(exc)[:300]})
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=1))
    bad = [
        r
        for r in report
        if "error" in r
        or r.get("overflow_px", 1) > 0
        or r.get("overflow_scrolled_px", 1) > 0
        or r.get("overflow_form_px", 1) > 0
        or r.get("favicon") != 200
        or r.get("manual_form_s", 9) > 3
    ]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
