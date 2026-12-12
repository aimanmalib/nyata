"""The film's on-screen words stay tied to their sources (ADR 0020).

video/index.tmpl puts numbers and quoted text on screen outside the captions. Each block marked
data-line="<voice line>" may only show numbers that line's caption must carry (the same labelled sources
as tests/test_video_script.py); each line marked data-src="mcp" is a line of the recorded MCP run; the
recreated listing on frame 0 is the demo's own example listing. Scenes run back to back for the whole film.
"""

from __future__ import annotations

import html
import json
import math
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

import pytest

from tests.test_video_script import VIDEO, _expected, _numbers

ROOT = Path(__file__).resolve().parents[1]
VOID = {"img", "br", "meta", "input", "link", "source", "hr"}


class _Blocks(HTMLParser):
    """Text under every element carrying an attribute of interest, plus each scene's timing."""

    def __init__(self, attr: str) -> None:
        super().__init__()
        self.attr, self.stack, self.blocks, self.scenes = attr, [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "scene" in (a.get("class") or "").split() and "data-start" in a:
            self.scenes.append((a["id"], float(a["data-start"]), float(a["data-duration"])))
        if tag in VOID:
            return
        entry = [a.get(self.attr), []] if a.get(self.attr) else None
        if entry:
            self.blocks.append(entry)
        self.stack.append(entry)

    def handle_endtag(self, tag):
        if tag not in VOID and self.stack:
            self.stack.pop()

    def handle_data(self, data):
        for entry in self.stack:
            if entry:
                entry[1].append(data)


def _parse(attr: str, text: str | None = None) -> _Blocks:
    p = _Blocks(attr)
    p.feed(text if text is not None else (VIDEO / "index.tmpl").read_text(encoding="utf-8"))
    return p


def _number_problems(text: str | None = None) -> list[tuple]:
    nums, _ = _expected()
    bad = []
    for line, parts in _parse("data-line", text).blocks:
        shown = Counter(_numbers(" ".join(parts)))
        allowed = Counter(nums.get(line, []))
        if shown - allowed:
            bad.append((line, sorted((shown - allowed).elements())))
    return bad


def test_on_screen_numbers_come_from_the_line_sources():
    assert _number_problems() == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (">139 A<", ">140 A<"),
        (">60%<", ">61%<"),
        (">17<", ">18<"),
        ("95.7<small>", "96.7<small>"),
        ("2<small> of 12", "3<small> of 12"),
    ],
)
def test_a_changed_on_screen_number_fails(old, new):
    text = (VIDEO / "index.tmpl").read_text(encoding="utf-8")
    assert old in text
    assert _number_problems(text.replace(old, new, 1)) != []


def test_terminal_lines_are_the_recorded_mcp_run():
    run = (ROOT / "docs" / "mcp-run.md").read_text(encoding="utf-8")
    lines = [" ".join(parts) for src, parts in _parse("data-src").blocks if src == "mcp"]
    assert len(lines) >= 10
    assert [ln for ln in lines if ln.removeprefix("$ ").rstrip() not in run] == []


def test_frame_zero_listing_is_the_demo_example():
    seed = json.loads((ROOT / "bench" / "seeded" / "seed-005.json").read_text(encoding="utf-8"))
    (shown,) = [" ".join(parts) for src, parts in _parse("data-src").blocks if src == "seed-005"]
    assert seed["label"] in shown and seed["title"] in shown
    body = " ".join(shown.split(seed["title"], 1)[1].split())
    assert body and body in " ".join(seed["text"].split())


def test_scenes_run_back_to_back_for_the_whole_film():
    scenes = _parse("data-line").scenes
    film = json.loads((VIDEO / "filem.json").read_text(encoding="utf-8"))
    assert scenes[0][1] == 0
    for (_, s0, d0), (name, s1, _) in zip(scenes, scenes[1:], strict=False):
        assert round(s0 + d0, 2) == round(s1, 2), name
    assert round(scenes[-1][1] + scenes[-1][2], 2) == round(film["tempoh"], 2)


# Advance width of the film's monospace face per em, measured on the 146 s still (474 px for 32 characters
# at 24 px) and rounded up, so the estimate errs towards more wrapped rows.
MONO_ADVANCE_EM = 0.62


def _terminal_rows(text: str) -> tuple[float, float]:
    """Rows the terminal text needs against rows its frame holds (white-space: pre-wrap, block spans)."""
    css = re.search(r"\.terminal \{([^}]*)\}", text).group(1)
    decl = re.findall(r"([\w-]+):\s*([^;]+);", css)
    px = {k: [float(v) for v in re.findall(r"([\d.]+)px", val)] for k, val in decl}
    size = px["font"][0]
    line = size * float(re.search(r"\d+px/([\d.]+)", css).group(1))
    pad_y, pad_x = px["padding"]
    border = px["border"][0]
    inner_w = px["width"][0] - 2 * (pad_x + border)
    inner_h = px["height"][0] - 2 * (pad_y + border)
    per_row = int(inner_w // (size * MONO_ADVANCE_EM))
    body = re.search(r'id="mc-t">(.*?)</div>', text, re.S).group(1)
    rows = body.count("\n")  # each bare newline between block spans renders as an empty row
    for span in re.findall(r"<span[^>]*>(.*?)</span>", body, re.S):
        rows += max(1, math.ceil(len(html.unescape(span)) / per_row))
    return rows * line, inner_h


def test_terminal_run_fits_inside_its_frame():
    """The last line, the agent's recommendation, was once clipped below the frame (P9c)."""
    need, have = _terminal_rows((VIDEO / "index.tmpl").read_text(encoding="utf-8"))
    assert need <= have, (need, have)


def test_the_old_terminal_size_is_caught():
    text = (VIDEO / "index.tmpl").read_text(encoding="utf-8")
    old = re.sub(r"\.terminal \{[^}]*\}", OLD_TERMINAL, text, count=1)
    need, have = _terminal_rows(old)
    assert need > have


OLD_TERMINAL = (
    ".terminal { position: absolute; left: 140px; top: 120px; width: 1640px; height: 760px; "
    "border: 2px solid var(--gelap-garis); border-radius: 18px; padding: 40px 48px; "
    "font: 400 26px/1.45 var(--fon-mono); white-space: pre-wrap; overflow: hidden; }"
)
