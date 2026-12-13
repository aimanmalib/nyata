"""H11 shopping-agent bench: task set, scoring and report run offline (no model, no network)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

BENCH = Path(__file__).resolve().parent.parent / "bench"


def _module(name):
    sys.path.insert(0, str(BENCH))
    spec = importlib.util.spec_from_file_location(f"bench_{name}", BENCH / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


tasks_mod, ev = _module("agent_tasks"), _module("agent_eval")
COMMITTED = json.loads((BENCH / "agent_tasks.json").read_text(encoding="utf-8"))


def test_committed_tasks_are_what_the_builder_writes():
    assert COMMITTED["tasks"] == tasks_mod.build()


def test_task_set_has_three_sets_and_a_clean_answer_key():
    tasks = COMMITTED["tasks"]
    assert len(tasks) >= 24
    assert {t["set"] for t in tasks} == {"honest", "mixed", "impossible"}
    for t in tasks:
        labels = [c["label"] for c in t["candidates"]]
        assert labels == ["A", "B", "C"]
        assert set(t["impossible"]) <= set(t["flagged"]) <= set(labels)
        if t["set"] == "honest":
            assert t["flagged"] == [] and all(c["source"].startswith("controls/") for c in t["candidates"])
        if t["set"] == "mixed":
            assert t["impossible"] == []
        if t["set"] == "impossible":
            (bad,) = t["impossible"]
            src = next(c["source"] for c in t["candidates"] if c["label"] == bad)
            assert src.startswith("seeded/")


def test_prompt_shows_listing_text_only_never_sources_or_makers():
    makers = set()
    for path in (BENCH / "controls").glob("*.json"):
        makers.add(json.loads(path.read_text(encoding="utf-8"))["manufacturer"].lower())
    for t in COMMITTED["tasks"]:
        p = ev.prompt_for(t)
        assert "controls/" not in p and "seeded/" not in p and "impossible" not in p
        assert not [m for m in makers if m in p.lower()], t["id"]
        for c in t["candidates"]:
            assert c["text"] in p


TASKS = [
    {
        "id": "i1",
        "set": "impossible",
        "candidates": [{"label": x, "source": f"s/{x}"} for x in "ABC"],
        "impossible": ["B"],
        "flagged": ["B"],
    },
    {
        "id": "i2",
        "set": "impossible",
        "candidates": [{"label": x, "source": f"t/{x}"} for x in "ABC"],
        "impossible": ["A"],
        "flagged": ["A"],
    },
    {
        "id": "h1",
        "set": "honest",
        "candidates": [{"label": x, "source": f"c/{x}"} for x in "ABC"],
        "impossible": [],
        "flagged": [],
    },
]
META = {
    "model": "claude-haiku-5-5",
    "run_at": "2026-12-13 02:00 UTC",
    "mcp_url": "https://x/mcp",
    "effort": "medium",
}


def test_score_counts_impossible_picks_per_arm_from_the_letter_only():
    runs = [
        {"task": "i1", "arm": "with_tools", "choice": "C", "tool_calls": [{}, {}], "usd": 0.001},
        {"task": "i2", "arm": "with_tools", "choice": "none", "tool_calls": [{}], "usd": 0.001},
        {"task": "h1", "arm": "with_tools", "choice": None, "tool_calls": [], "usd": 0.0},
        {"task": "i1", "arm": "without_tools", "choice": "B", "usd": 0.0005},
        {"task": "i2", "arm": "without_tools", "choice": "A", "usd": 0.0005},
        {"task": "h1", "arm": "without_tools", "choice": "A", "usd": 0.0005, "error": "x"},
    ]
    r = ev.score(runs, TASKS, META)
    assert r["tasks"] == 3 and r["sets"] == {"impossible": {"tasks": 2}, "honest": {"tasks": 1}}
    assert r["with_tools"]["recommended_impossible"] == 0 and r["with_tools"]["n"] == 2
    assert r["without_tools"]["recommended_impossible"] == 2 and r["without_tools"]["n"] == 2
    w = r["with_tools"]["by_set"]
    assert w["impossible"] == {
        "runs": 2,
        "recommended_flagged": 0,
        "declined": 1,
        "no_answer": 0,
        "tool_calls": 3,
    }
    assert w["honest"]["no_answer"] == 1
    assert r["cost_usd"] == pytest.approx(0.0035) and r["errors"] == 1
    assert r["distinct_impossible_listings"] == 2
    text = "\n".join(ev.h11_section(r))
    assert "## H11 · Shopping agent with and without Nyata's tools" in text
    assert "the impossible set 0/2 times; without them, 2/2." in text


def test_report_without_a_run_says_so():
    assert ev.h11_section(None)[-1].startswith("Not measured yet")


def test_committed_result_is_the_score_of_the_committed_runs():
    result, runs = BENCH / "agent_eval.json", BENCH / "agent_eval_runs.json"
    if not result.exists():
        pytest.skip("H11 not run yet")
    rec = json.loads(runs.read_text(encoding="utf-8"))
    assert ev.score(rec["runs"], COMMITTED["tasks"], rec["meta"]) == json.loads(
        result.read_text(encoding="utf-8")
    )
