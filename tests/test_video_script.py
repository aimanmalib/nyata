"""The demo video script stays tied to the product (ADR 0019).

Each caption's numbers, digits and number words alike, must equal the numbers its own labelled source gives:
a bold value on a named line of docs/TEST-RESULTS.md, a value or formula output from the engine on the demo's
example listings, the recorded MCP run, or the README (event name). A number that merely appears somewhere
else in those files does not count. The voice timeline matches the script and stays inside the PRD length.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from nyata import bench, config, engine

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "video"
LENGTH_S = (185, 205)  # PRD 9.1 target length
NUM = re.compile(r"\d+(?:\.\d+)?")
# Count words the captions may use. "one" is left out: the script uses it as a pronoun ("keeps the one").
WORDS = {
    w: i
    for i, w in enumerate(
        "zero _ two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen"
        " seventeen eighteen nineteen twenty".split()
    )
    if w != "_"
}
WORD = re.compile(r"\b(" + "|".join(WORDS) + r")\b", re.IGNORECASE)


def _numbers(text: str) -> list[float]:
    """Digits and count words in reading order, rounded to one decimal."""
    text = text.replace(",", "")
    found = [(m.start(), float(m.group())) for m in NUM.finditer(text)]
    found += [(m.start(), float(WORDS[m.group().lower()])) for m in WORD.finditer(text)]
    return sorted(round(n, 1) for _, n in found)


def _sections() -> dict[str, str]:
    """TEST-RESULTS split at every ## or ### heading, keyed by heading text (H10 blind ≠ H10 after fixes)."""
    text = (ROOT / "docs" / "TEST-RESULTS.md").read_text(encoding="utf-8")
    parts = re.split(r"^#{2,3} (.+)$", text, flags=re.MULTILINE)
    return {parts[i].strip(): parts[i + 1] for i in range(1, len(parts), 2)}


def _line(section: str, label: str) -> str:
    """The one line of a section that starts with label."""
    body = next(v for k, v in _sections().items() if k.startswith(section))
    lines = [ln for ln in body.splitlines() if ln.lstrip("-| ").startswith(label)]
    assert len(lines) == 1, (section, label, lines)
    return lines[0]


def _bold(section: str, label: str) -> list[str]:
    """Bold values on the one line of a section that starts with label."""
    return re.findall(r"\*\*([^*]+)\*\*", _line(section, label))


def _num(s: str) -> float:
    return float(NUM.search(s.replace(",", "")).group())


def _pair(section: str, label: str) -> tuple[float, float]:
    n, m = (float(x) for x in re.match(r"\s*(\d+) / (\d+)", _bold(section, label)[0]).groups())
    return n, m


def _example(sid: str) -> tuple[dict, dict]:
    """Claim values and rule substitutions of one demo example listing."""
    assert sid in config.site()["examples"]["ids"]
    s = next(x for x in bench.seeded() if x.id == sid)
    claims = {c.field: c.value for c in s.claims}
    subs = {f.rule_id: f.substitution or "" for f in engine.check_claims(s.claims)}
    return claims, subs


def _find(pattern: str, text: str) -> list[float]:
    m = re.search(pattern, text)
    assert m, (pattern, text)
    return [float(g) for g in m.groups()]


def _expected() -> tuple[dict[str, list[float]], dict[str, list[tuple[str, bool]]]]:
    """Numbers each caption must carry, and phrases that must appear when their source condition holds."""
    kit, kit_sub = _example("seed-005")
    pan, pan_sub = _example("seed-001")
    inv, inv_sub = _example("seed-003")
    ratio, limit = _find(r"= ([\d.]+) > ([\d.]+)$", pan_sub["PV-01"])
    amps, socket = _find(r"= ([\d.]+) A > socket ([\d.]+) A", inv_sub["IN-02"])
    (panels_w,) = _find(r"panels [\d.]+ W x [\d.]+ = ([\d.]+) W", kit_sub["KT-05"])
    (need,) = _find(r"= ([\d.]+) Wh; yield", kit_sub["KT-03"])
    (supply,) = _find(r"supply \(yield \+ battery\) = ([\d.]+) Wh", kit_sub["KT-03"])
    h1 = _num(_bold("H1", "Rules implemented")[0])
    products = _num(_bold("H2", "Products")[0])
    false_alarms = _num(_bold("H2", "False alarms")[0])
    listings = _num(_bold("H3", "Listings")[0])
    h3 = _pair("H3", "Planted findings caught")
    h4 = _pair("H4", "Planted findings caught end to end")
    accuracy = _num(_bold("H4", "**all**")[-1])
    places, median = (_num(v) for v in _bold("H6", "Horizontal peak sun hours"))
    (max_cost,) = _find(r"max USD ([\d.]+)", _line("H8", "Model read per listing"))
    h10 = _pair("H10 · Adversarial", "Caught (Impossible")
    run = (ROOT / "docs" / "mcp-run.md").read_text(encoding="utf-8")
    calls, drops = run.count("  call check_kit("), run.count("  -> drop")
    sun = [k for k, v in config.load("sunlight").items() if isinstance(v, dict) and "url" in v]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    event = _find(r"Agent Stack (\d+)", readme)
    (no_power,) = _find(r"\*\*Need:\*\* (\d+) million people", readme)
    h11 = _line("H11", "**With Nyata's tools")
    impossible = _find(r"impossible set (\d+)/(\d+) times; without them, (\d+)/(\d+)", h11)
    mixed = _find(r"(\d+)/(\d+) times with the tools, (\d+)/(\d+) without", _line("H11", "Mixed set"))
    (mean_cost,) = _find(r"mean \*\*USD ([\d.]+)\*\*", _line("H8", "Model read per listing"))
    nums = {
        "buka": [kit["headline_w"], kit["hours"]],
        "kad": [kit["headline_w"], panels_w],
        "panel": [pan["pmax_w"], 100 * ratio, 100 * limit],
        "penyongsang": [inv["headline_w"], round(amps), socket],
        "cara": [len(sun)],
        "matahari": [places, len(sun), median],
        "angka": [h1, products, false_alarms, listings, *h3],
        "model": [accuracy, *h4],
        "mcp": [calls, drops],
        "had": list(h10),
        "tutup": event,
        # equal arms are said once ("with the tools or without"); the subtler set gives both arms
        "bayar": [no_power, *impossible[:2], *mixed, mean_cost],
    }
    phrases = {
        "kad": [("less than half", supply < need / 2)],
        "model": [("under a tenth of a US cent", max_cost < 0.001)],
        "mcp": [("keeps the one", calls - drops == 1)],
        "bayar": [("with the tools or without", impossible[:2] == impossible[2:])],
    }
    return {k: sorted(round(float(n), 1) for n in v) for k, v in nums.items()}, phrases


def _load(name: str) -> dict:
    return json.loads((VIDEO / name).read_text(encoding="utf-8"))


def _mismatches(lines: list[dict]) -> list[tuple]:
    nums, phrases = _expected()
    bad = [
        (b["id"], _numbers(b["sari"]), nums.get(b["id"], []))
        for b in lines
        if _numbers(b["sari"]) != nums.get(b["id"], [])
    ]
    bad += [
        (b["id"], p) for b in lines for p, holds in phrases.get(b["id"], []) if not (holds and p in b["sari"])
    ]
    return bad


def test_every_caption_number_matches_its_labelled_source():
    assert _mismatches(_load("skrip.json")["baris"]) == []


@pytest.mark.parametrize(
    ("line", "old", "new"),
    [
        ("model", "36 of 41", "37 of 41"),
        ("matahari", "3.4%", "4.4%"),
        ("had", "only 2 of 12", "only 3 of 12"),
        ("angka", "Seventeen", "Eighteen"),
        ("buka", "eight hours", "nine hours"),
        ("kad", "less than half", "less than a third"),
        ("model", "95.7%", "96.7%"),
        ("penyongsang", "139 A", "140 A"),
        ("mcp", "Two fail", "Three fail"),
        ("bayar", "655 million", "656 million"),
        ("bayar", "from 2 of 8", "from 3 of 8"),
        ("bayar", "picked 0 of 30", "picked 1 of 30"),
    ],
)
def test_a_changed_caption_number_fails(line, old, new):
    lines = _load("skrip.json")["baris"]
    target = next(b for b in lines if b["id"] == line)
    assert old in target["sari"]
    target["sari"] = target["sari"].replace(old, new)
    assert _mismatches(lines) != []


def test_timeline_matches_script_and_length():
    lines = [b["id"] for b in _load("skrip.json")["baris"]]
    film = _load("filem.json")
    starts = [v["mula"] for v in film["suara"]]
    assert [v["id"] for v in film["suara"]] == lines
    assert starts == sorted(starts) and len(set(starts)) == len(starts)
    assert LENGTH_S[0] <= film["tempoh"] <= LENGTH_S[1]
    assert film["suara"][1]["mula"] < 15  # product on screen before 0:15
