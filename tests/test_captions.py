"""The film's WebVTT captions (scripts/make_captions.py) match the script and stay inside the film."""

from __future__ import annotations

import json
import re
from pathlib import Path

from scripts.make_captions import cues, vtt

ROOT = Path(__file__).resolve().parents[1]
STAMP = re.compile(r"^(\d\d):(\d\d):(\d\d)\.(\d{3}) --> (\d\d):(\d\d):(\d\d)\.(\d{3})$")


def _secs(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def _parse(text: str) -> list[tuple[float, float, str]]:
    assert text.startswith("WEBVTT\n")
    out = []
    for block in text.split("\n\n")[1:]:
        stamp, words = block.strip().split("\n", 1)
        g = STAMP.match(stamp).groups()
        out.append((_secs(*g[:4]), _secs(*g[4:]), words))
    return out


def test_cues_split_long_lines_and_share_the_time():
    items = cues([(10.0, 6.0, "One two three four five six seven eight nine. Ten."), (0.5, 2.0, "Hi.")], 4)
    assert [t for _, _, t in items] == ["Hi.", "One two three", "four five six", "seven eight nine.", "Ten."]
    assert items[0][:2] == (0.5, 2.5)
    assert items[1][0] == 10.0 and abs(items[-1][1] - 16.0) < 0.002
    assert all(
        a[1] == b[0] for a, b in zip(items[1:], items[2:], strict=False)
    )  # one line's pieces run back to back
    assert all(len(t.split()) <= 4 for _, _, t in items)


def test_vtt_round_trips():
    items = [(0.5, 1.25, "A."), (61.0, 3725.5, "B c.")]
    assert _parse(vtt(items)) == items


def test_film_captions_follow_the_script():
    film = json.loads((ROOT / "video" / "filem.json").read_text())
    lines = json.loads((ROOT / "video" / "skrip.json").read_text())["baris"]
    items = _parse((ROOT / "video" / "demo.vtt").read_text())
    assert " ".join(t for _, _, t in items).split() == " ".join(b["sari"] for b in lines).split()
    assert all(a < b for a, b, _ in items)
    assert all(x[1] <= y[0] for x, y in zip(items, items[1:], strict=False))  # no overlap
    assert items[-1][1] <= film["tempoh"]
    assert all(len(t.split()) <= film["sari"]["maks_perkataan"] for _, _, t in items)
    starts = {round(a, 3) for a, _, _ in items}
    assert {round(v["mula"], 3) for v in film["suara"]} <= starts
