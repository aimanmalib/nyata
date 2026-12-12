"""Render a product-card image for some seeded listings, from this repo's own HTML template, with Playwright.

These are the "screenshot" half of the bench: for listings in IMAGE_IDS the reader gets only the title as text
and must take the numbers from the picture. Run on the host: `uv run python bench/render_cards.py`.
Writes bench/seeded/images/<id>.png; commit them. No marketplace page or real brand is used.
`--examples` instead writes the cards for the home-page examples (config/site.json examples.ids) to
nyata/static/<examples.image_dir>/<id>.png, so the page shows each recreated listing as a buyer would see it.
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEEDED = HERE / "seeded"
OUT = SEEDED / "images"
ROOT = HERE.parent
STEP = 3  # every third seeded listing is read from its image

PALETTE = [("#0f3d3e", "#f2c14e"), ("#3d1f0f", "#7fd1b9"), ("#1d2b53", "#ff8c42"), ("#2e2e2e", "#a3e635")]

TEMPLATE = """<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:800px;height:800px;font-family:'DejaVu Sans',sans-serif;background:{bg};color:#fff;
display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;padding:48px}}
.brand{{font-size:30px;letter-spacing:.04em;color:{accent};font-weight:700}}
h1{{font-size:46px;line-height:1.1;margin:18px 0 0}}
ul{{list-style:none;padding:0;margin:0;font-size:27px;line-height:1.45}}
li::before{{content:'';display:inline-block;width:14px;height:14px;background:{accent};margin-right:14px;
border-radius:3px}}
.tag{{font-size:18px;opacity:.75}}
</style></head><body>
<div><div class="brand">{brand}</div><h1>{title}</h1></div>
<ul>{items}</ul>
<div class="tag">recreated listing &middot; not a real product</div>
</body></html>"""


def image_ids() -> list[str]:
    ids = sorted(p.stem for p in SEEDED.glob("seed-*.json"))
    return [i for i in ids if int(i.split("-")[1]) % STEP == 0]


def card_html(listing: dict, n: int) -> str:
    bg, accent = PALETTE[n % len(PALETTE)]
    body = listing["text"]
    rest = body[len(listing["title"]) :].lstrip(" .,:!") if body.startswith(listing["title"]) else body
    lines = [s.strip() for s in re.split(r"(?<=[.!])\s+|,\s+(?=[A-Z0-9])", rest) if s.strip()]
    items = "".join(f"<li>{html.escape(x)}</li>" for x in lines)
    return TEMPLATE.format(
        bg=bg,
        accent=accent,
        brand=html.escape(listing["brand"]),
        title=html.escape(listing["title"]),
        items=items,
    )


def main() -> int:
    from playwright.sync_api import sync_playwright

    out = OUT
    ids = image_ids()
    if "--examples" in sys.argv[1:]:
        spec = json.loads((ROOT / "config" / "site.json").read_text(encoding="utf-8"))["examples"]
        out = ROOT / "nyata" / "static" / spec["image_dir"]
        ids = spec["ids"]
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 800, "height": 800})
        for n, sid in enumerate(ids):
            listing = json.loads((SEEDED / f"{sid}.json").read_text(encoding="utf-8"))
            page.set_content(card_html(listing, n))
            page.screenshot(path=str(out / f"{sid}.png"))
        browser.close()
    print(f"rendered {len(ids)} cards")
    return 0


if __name__ == "__main__":
    sys.exit(main())
