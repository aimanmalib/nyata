"""Make the deck images in deck/img/ from files already in the repo.

    uv run python scripts/deck_media.py [--out deck/img]

- architecture.png: how a listing becomes a verdict (drawn here in HTML with the product fonts and colours).
- verdict.png: the PV-01 card cut from the README desktop screenshot (docs/images, captured on the live site).
- devices.png: the README desktop (light) and iPhone 13 (dark) screenshots in a browser and a phone frame.
- listing.png: a recreated listing from the seeded set (bench/seeded/images), empty middle band cut out.

No network: every page is built from local files. Needs Playwright Chromium.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path

from playwright import sync_api

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "nyata" / "static" / "site.css"
FONTS = ROOT / "nyata" / "static" / "fonts"
LISTING = ROOT / "bench" / "seeded" / "images" / "seed-006.png"
# (source image, clip x, y, width, height) in source pixels
DESKTOP = ROOT / "docs" / "images" / "verdict-desktop-light.png"
PHONE = ROOT / "docs" / "images" / "verdict-iphone13-dark.png"
LISTING_KEEP = ((0, 215), (385, 765))  # source rows kept: brand + title, then the bullets and the label
CROPS = {"verdict.png": (DESKTOP, 756, 420, 580, 300)}
W, H = 1000, 760  # architecture image: fits the deck's figure column (about 46% of the slide)


def tokens() -> dict[str, str]:
    """Light-theme custom properties from the first :root block of the product CSS."""
    block = re.search(r":root\s*\{(.*?)\}", CSS.read_text(encoding="utf-8"), re.S).group(1)
    return dict(re.findall(r"--([\w-]+):\s*([^;]+);", block))


def font_face() -> str:
    out = []
    for fam, stem in (("Figtree", "figtree"), ("Geist Mono", "geist-mono")):
        data = base64.b64encode((FONTS / f"{stem}-latin.woff2").read_bytes()).decode()
        out.append(
            f'@font-face{{font-family:"{fam}";src:url(data:font/woff2;base64,{data}) format("woff2");'
            "font-weight:100 900}"
        )
    return "\n".join(out)


def _rules_count() -> int:
    ids = set()
    for p in (ROOT / "nyata" / "rules").glob("*.py"):
        ids.update(re.findall(r'"((?:PV|BT|IN|CC|KT)-\d\d)"', p.read_text(encoding="utf-8")))
    return len(ids)


def architecture_html() -> str:
    t = tokens()
    model = json.loads((ROOT / "config" / "llm.json").read_text(encoding="utf-8"))["model"]
    n = _rules_count()
    step = """<div class="box {cls}"><b>{head}</b><span>{body}</span></div>"""
    flow = "".join(
        step.format(cls=c, head=h, body=b)
        for c, h, b in (
            ("", "Listing", "pasted text or up to six screenshots"),
            ("model", "Model reads", f"<code>{model}</code> returns each value with its evidence"),
            ("", "Buyer confirms", "every value editable; nothing judged until pressed"),
            ("code", "Code decides", f"{n} physics rules, limits with sources, local sunlight"),
            ("", "Verdict card", "formula, numbers, limit and its source; slider"),
        )
    )
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
{font_face()}
*{{box-sizing:border-box}}
body{{margin:0;width:{W}px;height:{H}px;background:{t["paper"]};color:{t["ink"]};font-family:"Figtree",sans-serif;
  padding:8px 4px;display:flex;flex-direction:column;gap:30px}}
.box{{display:flex;align-items:center;gap:24px;border:3px solid {t["ink"]};border-radius:6px;
  padding:0 28px;flex:1;position:relative;background:{t["paper"]}}}
.box b{{flex:0 0 330px;font-size:44px;font-weight:700}}
.box span{{font-size:30px;line-height:1.3;color:{t["ink-soft"]}}}
.box code{{font-family:"Geist Mono",monospace;font-size:28px;color:{t["ink"]};display:block}}
.box.model{{border-style:dashed}}
.box.code{{background:{t["ink"]};color:{t["paper"]}}}
.box.code span{{color:{t["paper"]}}}
.box+.box::before{{content:"";position:absolute;left:60px;top:-30px;width:4px;height:22px;background:{t["accent"]}}}
.box+.box::after{{content:"";position:absolute;left:53px;top:-12px;border:9px solid transparent;
  border-top:10px solid {t["accent"]}}}
</style></head><body>{flow}</body></html>"""


def listing_html() -> str:
    """The recreated listing with its empty middle band cut out, so it fills a wide slide frame."""
    data = base64.b64encode(LISTING.read_bytes()).decode()
    img = (
        '<div style="height:{h}px;overflow:hidden">'
        f'<img src="data:image/png;base64,{data}" style="display:block;margin-top:-{{y}}px"></div>'
    )
    parts = "".join(img.format(h=y1 - y0, y=y0) for y0, y1 in LISTING_KEEP)
    return f'<!doctype html><html><body style="margin:0;width:800px">{parts}</body></html>'


def devices_html() -> str:
    """Desktop light in a browser frame, iPhone 13 dark in a phone frame; both from the live judge's path."""
    t = tokens()
    desk = base64.b64encode(DESKTOP.read_bytes()).decode()
    phone = base64.b64encode(PHONE.read_bytes()).decode()
    return f"""<!doctype html><html><head><style>
body{{margin:0;width:1500px;height:860px;background:{t["paper"]};position:relative;overflow:hidden}}
.win{{position:absolute;left:10px;top:40px;width:1180px;border:3px solid {t["ink"]};border-radius:14px;
  overflow:hidden;background:{t["paper"]}}}
.bar{{height:44px;border-bottom:3px solid {t["ink"]};display:flex;gap:10px;align-items:center;padding:0 18px}}
.bar i{{width:14px;height:14px;border-radius:50%;border:3px solid {t["ink"]}}}
.win img{{display:block;width:100%}}
.ph{{position:absolute;right:20px;top:110px;width:430px;height:712px;border:14px solid {t["ink"]};
  border-radius:64px;overflow:hidden;background:{t["ink"]}}}
.ph img{{display:block;width:100%}}
</style></head><body>
<div class="win"><div class="bar"><i></i><i></i><i></i></div><img src="data:image/png;base64,{desk}"></div>
<div class="ph"><img src="data:image/png;base64,{phone}"></div>
</body></html>"""


def crop_html(src: Path, x: int, y: int, w: int, h: int) -> str:
    data = base64.b64encode(src.read_bytes()).decode()
    return (
        f'<!doctype html><html><body style="margin:0;width:{w}px;height:{h}px;overflow:hidden">'
        f'<img src="data:image/png;base64,{data}"'
        f' style="display:block;margin:-{y}px 0 0 -{x}px"></body></html>'
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "deck" / "img"))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H})
        page.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())
        for name, html, size in (
            ("architecture.png", architecture_html(), (W, H)),
            ("listing.png", listing_html(), (800, sum(b - a for a, b in LISTING_KEEP))),
            ("devices.png", devices_html(), (1500, 860)),
        ):
            page.set_viewport_size({"width": size[0], "height": size[1]})
            page.set_content(html, wait_until="load")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(out / name))
        for name, (src, x, y, w, h) in CROPS.items():
            page.set_viewport_size({"width": w, "height": h})
            page.set_content(crop_html(src, x, y, w, h), wait_until="load")
            page.screenshot(path=str(out / name))
        browser.close()
    for f in sorted(out.iterdir()):
        print(f.relative_to(ROOT), f.stat().st_size)


if __name__ == "__main__":
    main()
