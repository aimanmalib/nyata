"""Make the submission cover image, assets/cover.jpg (1920 x 1080, JPEG, under 2 MB).

    uv run python scripts/make_cover.py [--out assets/cover.jpg]

The cover is the brand mark, the product name and line, and the real product: deck/img/devices.png,
which scripts/deck_media.py builds from the live-site screenshots (desktop light, iPhone 13 dark).
Fonts and colours are the product's own (nyata/static). No network. Needs Playwright Chromium.
"""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

from deck_media import ROOT, font_face, tokens
from playwright import sync_api

DEVICES = ROOT / "deck" / "img" / "devices.png"
MARK = ROOT / "nyata" / "static" / "mark.svg"
SITE = ROOT / "config" / "site.json"
W, H = 1920, 1080
MAX_BYTES = 2_000_000  # lablab cover image guidance: under 2 MB (PRD §10.2)


def cover_html() -> str:
    t = tokens()
    site = json.loads(SITE.read_text(encoding="utf-8"))
    host = site["public_url"].split("//", 1)[1]
    devices = base64.b64encode(DEVICES.read_bytes()).decode()
    mark = base64.b64encode(MARK.read_bytes()).decode()
    return f"""<!doctype html><html><head><style>
{font_face()}
body{{margin:0;width:{W}px;height:{H}px;background:{t["paper"]};color:{t["ink"]};position:relative;overflow:hidden;
  font-family:Figtree,system-ui,sans-serif}}
.left{{position:absolute;left:112px;top:0;bottom:0;width:640px;display:flex;flex-direction:column;justify-content:center}}
.brand{{display:flex;align-items:center;gap:28px}}
.brand img{{width:132px;height:132px}}
h1{{margin:0;font-size:168px;line-height:.9;font-weight:800;letter-spacing:-.04em}}
.line{{margin:56px 0 0;font-size:56px;line-height:1.08;font-weight:700;letter-spacing:-.02em}}
.sub{{margin:28px 0 0;font-size:30px;line-height:1.3;color:{t["ink-soft"]}}}
.url{{margin:48px 0 0;font:500 30px "Geist Mono",ui-monospace,monospace;
  display:flex;align-items:center;gap:16px}}
.url i{{width:18px;height:18px;background:{t["accent"]}}}
.dev{{position:absolute;right:64px;top:50%;width:1060px;transform:translateY(-50%)}}
.dev img{{display:block;width:100%}}
</style></head><body>
<div class="left">
  <div class="brand"><img src="data:image/svg+xml;base64,{mark}" alt=""><h1>Nyata</h1></div>
  <p class="line">{site["cover"]["line"]}</p>
  <p class="sub">{site["cover"]["sub"]}</p>
  <p class="url"><i></i>{host}</p>
</div>
<div class="dev"><img src="data:image/png;base64,{devices}" alt=""></div>
</body></html>"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "assets" / "cover.jpg"))
    out = Path(ap.parse_args().out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H})
        page.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())
        page.set_content(cover_html(), wait_until="load")
        page.evaluate("document.fonts.ready")
        page.screenshot(path=str(out), type="jpeg", quality=90)
        browser.close()
    size = out.stat().st_size
    if size >= MAX_BYTES:
        raise SystemExit(f"{out} is {size} bytes, limit {MAX_BYTES}")
    print(out, size)


if __name__ == "__main__":
    main()
