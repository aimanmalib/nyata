"""The demo video script stays tied to the product (ADR 0019).

Every caption number comes from docs/TEST-RESULTS.md, the README (event name) or the engine's own output on
the demo's example listings; the voice timeline matches the script and stays inside the length the PRD sets.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from nyata import bench, config, engine

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "video"
LENGTH_S = (185, 205)  # PRD 9.1 target length
NUM = re.compile(r"\d+(?:\.\d+)?")


def _numbers(text: str) -> set[float]:
    return {float(n) for n in NUM.findall(text.replace(",", ""))}


def _sources() -> set[float]:
    found = _numbers((ROOT / "docs" / "TEST-RESULTS.md").read_text(encoding="utf-8"))
    found |= _numbers((ROOT / "README.md").read_text(encoding="utf-8"))
    ids = set(config.site()["examples"]["ids"])
    for s in bench.seeded():
        if s.id not in ids:
            continue
        found |= {float(c.value) for c in s.claims if isinstance(c.value, int | float)}
        for f in engine.check_claims(s.claims):
            found |= _numbers(f.substitution or "")
    return found


def _known(n: float, src: set[float]) -> bool:
    return any(abs(n - v) < 0.5 if n >= 10 else abs(n - v) < 1e-9 for v in src) or any(
        abs(n - 100 * v) < 0.05 for v in src if v < 1
    )


def _load(name: str) -> dict:
    return json.loads((VIDEO / name).read_text(encoding="utf-8"))


def test_every_caption_number_has_a_source():
    src = _sources()
    missing = [
        (b["id"], n)
        for b in _load("skrip.json")["baris"]
        for n in sorted(_numbers(b["sari"]))
        if not _known(n, src)
    ]
    assert missing == []


def test_timeline_matches_script_and_length():
    lines = [b["id"] for b in _load("skrip.json")["baris"]]
    film = _load("filem.json")
    starts = [v["mula"] for v in film["suara"]]
    assert [v["id"] for v in film["suara"]] == lines
    assert starts == sorted(starts) and len(set(starts)) == len(starts)
    assert LENGTH_S[0] <= film["tempoh"] <= LENGTH_S[1]
    assert film["suara"][1]["mula"] < 15  # product on screen before 0:15
