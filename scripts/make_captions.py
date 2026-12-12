"""Write the demo film's captions as WebVTT, next to the film: video/demo.vtt.

    uv run python scripts/make_captions.py

Each voice line in video/filem.json starts at its "mula" second; it lasts as long as the voice
recording says (the last character's end time in video/work/suara/<id>.json, kept on the build host).
The caption text is the line's "sari" in video/skrip.json, the words the film burns in (the end
card line too, which the film leaves uncaptioned).
A line is split at sentence ends and then into pieces of at most filem.json sari.maks_perkataan words;
each piece gets a share of the line's time in proportion to its length.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "video"


def _pieces(text: str, max_words: int) -> list[str]:
    out: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        words = sentence.split()
        n = max(1, -(-len(words) // max_words))  # fewest pieces, then even sizes
        size = -(-len(words) // n)
        out += [" ".join(words[i : i + size]) for i in range(0, len(words), size)]
    return [p for p in out if p]


def cues(lines: list[tuple[float, float, str]], max_words: int) -> list[tuple[float, float, str]]:
    """(start, length, text) per voice line -> (start, end, text) per caption, in film order."""
    out = []
    for start, length, text in sorted(lines):
        parts = _pieces(text, max_words)
        total = sum(len(p) for p in parts)
        t = start
        for p in parts:
            end = t + length * len(p) / total
            out.append((round(t, 3), round(end, 3), p))
            t = end
    return out


def _stamp(s: float) -> str:
    ms = round(s * 1000)
    return f"{ms // 3_600_000:02d}:{ms // 60_000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def vtt(items: list[tuple[float, float, str]]) -> str:
    body = "".join(f"\n{_stamp(a)} --> {_stamp(b)}\n{t}\n" for a, b, t in items)
    return "WEBVTT\n" + body


def main() -> None:
    film = json.loads((VIDEO / "filem.json").read_text())
    text = {b["id"]: b["sari"] for b in json.loads((VIDEO / "skrip.json").read_text())["baris"]}
    lines = []
    for v in film["suara"]:
        al = json.loads((VIDEO / "work" / "suara" / f"{v['id']}.json").read_text())["al"]
        lines.append((v["mula"], al["character_end_times_seconds"][-1], text[v["id"]]))
    out = VIDEO / "demo.vtt"
    out.write_text(vtt(cues(lines, film["sari"]["maks_perkataan"])))
    print(out.relative_to(ROOT))


if __name__ == "__main__":
    main()
