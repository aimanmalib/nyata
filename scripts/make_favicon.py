"""Build nyata/static/favicon.ico from the brand mark (nyata/static/mark.svg).

The mark is drawn by a headless browser at each size and the PNGs are packed into one ICO file
(PNG-in-ICO, read by every current browser). Run again after the mark changes:

    uv run python scripts/make_favicon.py
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
MARK = ROOT / "nyata" / "static" / "mark.svg"
OUT = ROOT / "nyata" / "static" / "favicon.ico"
SIZES = (16, 32, 48)


def pack_ico(images: list[tuple[int, bytes]]) -> bytes:
    """ICONDIR + one ICONDIRENTRY per image + the PNG bytes, in that order."""
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = len(header) + 16 * len(images)
    entries, blobs = b"", b""
    for size, png in images:
        side = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(png), offset)
        blobs += png
        offset += len(png)
    return header + entries + blobs


def render(sizes: tuple[int, ...] = SIZES) -> list[tuple[int, bytes]]:
    svg = MARK.read_text(encoding="utf-8")
    out = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size in sizes:
            page = browser.new_page(viewport={"width": size, "height": size})
            html = (
                "<style>html,body{margin:0;background:transparent}svg{display:block;"
                f"width:{size}px;height:{size}px}}</style>{svg}"
            )
            page.set_content(html)
            out.append((size, page.screenshot(omit_background=True)))
            page.close()
        browser.close()
    return out


def main() -> int:
    OUT.write_bytes(pack_ico(render()))
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size} bytes, sizes {SIZES})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
