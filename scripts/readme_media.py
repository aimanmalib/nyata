"""Capture the README images from a running Nyata: a verdict screenshot (desktop light, iPhone 13 dark)
and a GIF of the limit slider flipping the PV-01 verdict.

    uv run python scripts/readme_media.py [--url https://nyata.sasateguh.com] [--out docs/images]

Needs Playwright browsers and ffmpeg. The flow is the judge's path:
first recreated listing -> confirm -> card.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from playwright import sync_api

SET = """([sel, v]) => {
  const i = document.querySelector(sel);
  i.value = String(v);
  i.dispatchEvent(new Event("input", { bubbles: true }));
}"""
SEL = '.slide input[data-rule="PV-01"]'


def _verdict(page, url: str) -> None:
    page.goto(f"{url}/?lang=en", wait_until="networkidle")
    page.click(".sheet:not([hidden]) .run-example")
    page.click("#confirm-run", timeout=60_000)
    page.wait_for_selector(SEL, timeout=30_000)
    page.wait_for_load_state("networkidle")  # the plain-words text arrives after the card and moves it
    page.wait_for_timeout(800)


def screenshots(p, url: str, out: Path) -> list[Path]:
    shots = []
    for name, engine, extra in (
        (
            "verdict-desktop-light.png",
            p.chromium,
            {"viewport": {"width": 1440, "height": 900}, "color_scheme": "light"},
        ),
        ("verdict-iphone13-dark.png", p.webkit, {**p.devices["iPhone 13"], "color_scheme": "dark"}),
    ):
        browser = engine.launch()
        page = browser.new_context(**extra).new_page()
        _verdict(page, url)
        page.locator(".finding", has=page.locator(SEL)).scroll_into_view_if_needed()
        page.evaluate("window.scrollBy(0, -120)")
        page.wait_for_timeout(600)
        page.screenshot(path=out / name)
        shots.append(out / name)
        browser.close()
    return shots


def slider_gif(p, url: str, out: Path) -> Path:
    browser = p.chromium.launch()
    page = browser.new_context(
        viewport={"width": 760, "height": 900}, color_scheme="light", device_scale_factor=1
    ).new_page()
    _verdict(page, url)
    card = page.locator(".finding", has=page.locator(SEL))
    card.scroll_into_view_if_needed()
    page.focus(SEL)
    page.wait_for_timeout(300)
    page.wait_for_selector('.slide[data-state="ready"]:has(input[data-rule="PV-01"])')
    lo, hi = float(page.get_attribute(SEL, "min")), float(page.get_attribute(SEL, "max"))
    start = float(page.input_value(SEL))
    end = max(lo, start * 0.35)  # below both change points of the first example
    steps = 36
    values = [start] * 6 + [start + (end - start) * i / steps for i in range(steps + 1)] + [end] * 10
    values += [end + (start - end) * i / steps for i in range(steps + 1)] + [start] * 6
    first = card.bounding_box()
    with tempfile.TemporaryDirectory() as tmp:
        for n, v in enumerate(values):
            page.evaluate(SET, [SEL, round(min(max(v, lo), hi))])
            card.scroll_into_view_if_needed()
            box = card.bounding_box()  # the text above the card can change height while sliding
            # One frame size for every step: the card grows when a longer message wraps.
            clip = {"x": box["x"], "y": box["y"], "width": first["width"], "height": first["height"] + 48}
            page.screenshot(path=f"{tmp}/f{n:03d}.png", clip=clip)
        gif = out / "slider.gif"
        palette = f"{tmp}/palette.png"
        ff = shutil.which("ffmpeg") or "ffmpeg"
        subprocess.run(
            [
                ff,
                "-v",
                "error",
                "-y",
                "-framerate",
                "12",
                "-i",
                f"{tmp}/f%03d.png",
                "-vf",
                "palettegen=max_colors=64",
                palette,
            ],
            check=True,
        )
        subprocess.run(
            [
                ff,
                "-v",
                "error",
                "-y",
                "-framerate",
                "12",
                "-i",
                f"{tmp}/f%03d.png",
                "-i",
                palette,
                "-lavfi",
                "paletteuse=dither=none",
                "-loop",
                "0",
                str(gif),
            ],
            check=True,
        )
    browser.close()
    return gif


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default="https://nyata.sasateguh.com")
    ap.add_argument("--out", type=Path, default=Path("docs/images"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    with sync_api.sync_playwright() as p:
        for f in [*screenshots(p, a.url, a.out), slider_gif(p, a.url, a.out)]:
            print(f, f.stat().st_size)


if __name__ == "__main__":
    main()
