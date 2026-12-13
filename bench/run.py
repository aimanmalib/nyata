"""`make bench`: run the control and seeded sets and write docs/TEST-RESULTS.md.

Every public number comes from here.

Offline by default: it reruns the engine on the committed sets and reuses the committed model readings
(bench/readings.json) and sun-hour lookups (bench/sunlight.json). On the host with the model key:
  uv run python bench/run.py --read   # read every seeded listing with the model again (spend -> ledger)
  uv run python bench/run.py --adversarial  # read the H10 adversarial listings again (spend -> ledger)
  uv run python bench/run.py --adversarial-after  # the same, saved as the non-blind "after fixes" score
  uv run python bench/run.py --sun    # look the bench places up in PVGIS and NASA POWER again
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nyata import bench, config, engine, sunlight  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_eval  # noqa: E402

from nyata.schema import Status  # noqa: E402

HERE = Path(__file__).resolve().parent
READINGS = HERE / "readings.json"
SUNLIGHT = HERE / "sunlight.json"
IMAGES = HERE / "seeded" / "images"
ADVERSARIAL = HERE / "adversarial"
ADV_READINGS = ADVERSARIAL / "readings.json"
ADV_AFTER = ADVERSARIAL / "readings-after-fixes.json"  # read with the ADR 0016 notes: not blind
ADV_AFTER_NOTES = ADVERSARIAL / "after-notes.json"  # reviewer caveats per listing, shown in the table
RULE_PREFIX = {"panel": "PV", "battery": "BT", "inverter": "IN", "controller": "CC", "kit": "KT"}
OUT = config.ROOT / "docs" / "TEST-RESULTS.md"
MEASURED = config.CONFIG_DIR / "measured.json"  # the figures the home page shows, from this same run
FLAGS = {Status.IMPOSSIBLE, Status.INCONSISTENT}
SUN_PLACES = 24  # first N places in config/places.json, in file order
ENGINE_REPEATS = 20
PLURAL = {"panel": "panels", "battery": "batteries", "inverter": "inverters", "controller": "controllers"}


def pct(a: int, b: int) -> str:
    return f"{a / b * 100:.1f}%" if b else "n/a"


def quantile(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def run_controls() -> dict:
    rows, alarms = [], []
    for c in bench.controls():
        fs = bench.control_findings(c)
        bad = [f for f in fs if f.status in FLAGS]
        alarms += [(c.id, f.rule_id, f.status.value, f.substitution) for f in bad]
        rows.append((c.kind, c.id, len(fs)))
    kinds = {k: sum(1 for r in rows if r[0] == k) for k in ("panel", "battery", "inverter", "controller")}
    return {"count": len(rows), "kinds": kinds, "findings": sum(r[2] for r in rows), "alarms": alarms}


def run_seeded() -> dict:
    planted = caught = agree = honest = 0
    misses, extra, times = [], [], []
    listings = bench.seeded()
    for s in listings:
        t0 = time.perf_counter()
        for _ in range(ENGINE_REPEATS):
            got = {f.rule_id: f for f in engine.check_claims(s.claims)}
        times.append((time.perf_counter() - t0) / ENGINE_REPEATS * 1000)
        keyed = {e.rule_id for e in s.expected}
        for e in s.expected:
            x = got.get(e.rule_id)
            ok = x is not None and x.status == e.status and (not e.reason or x.reason == e.reason)
            if e.status == Status.POSSIBLE:
                honest += 1
                agree += ok
            else:
                planted += 1
                caught += ok
            if not ok:
                misses.append((s.id, e.rule_id, e.status.value, x.status.value if x else "not produced"))
        extra += [
            (s.id, f.rule_id, f.status.value) for r, f in got.items() if r not in keyed and f.status in FLAGS
        ]
    langs = {lang: sum(1 for s in listings if s.language == lang) for lang in ("en", "ms", "id")}
    return {
        "count": len(listings),
        "langs": langs,
        "planted": planted,
        "caught": caught,
        "honest": honest,
        "agree": agree,
        "misses": misses,
        "extra": extra,
        "engine_ms": times,
    }


def image_ids() -> set[str]:
    return {p.stem for p in IMAGES.glob("seed-*.png")}


def read_all() -> None:
    from nyata import llm

    out = {}
    for s in bench.seeded():
        img = IMAGES / f"{s.id}.png"
        blobs, text = ([img.read_bytes()], "") if s.id in image_ids() else ([], s.text)
        t0 = time.perf_counter()
        r = llm.read_listing(text, blobs)
        ms = (time.perf_counter() - t0) * 1000
        claims = [[c.component, c.field, c.value] for c in r.claims]
        out[s.id] = {"input": "image" if blobs else "text", "mode": r.mode, "reason": r.reason, "usd": r.usd}
        out[s.id] |= {"ms": round(ms), "claims": claims, "dropped": r.dropped}
        print(f"{s.id}: {r.mode} {len(claims)} claims {r.usd:.5f} USD {ms:.0f} ms")
    meta = {"model": config.llm()["model"], "read_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")}
    READINGS.write_text(json.dumps({"meta": meta, "listings": out}, indent=1) + "\n", encoding="utf-8")


def same(a, b) -> bool:
    if isinstance(a, str) or isinstance(b, str):
        return str(a).casefold() == str(b).casefold()
    return abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))


def score_readings() -> dict | None:
    if not READINGS.exists():
        return None
    data = json.loads(READINGS.read_text(encoding="utf-8"))
    by_input: dict[str, list[int]] = {"text": [0, 0], "image": [0, 0]}
    wrong, usd, ms, caught, planted = [], [], [], 0, 0
    for s in bench.seeded():
        r = data["listings"].get(s.id)
        if not r or r["mode"] != "live":
            continue
        got = {(c, f): v for c, f, v in r["claims"]}
        for cl in s.claims:
            if cl.provenance.kind == "assumption":
                continue
            v = got.get((cl.component, cl.field))
            ok = v is not None and same(v, cl.value)
            by_input[r["input"]][0] += ok
            by_input[r["input"]][1] += 1
            if not ok:
                wrong.append((s.id, r["input"], f"{cl.component}.{cl.field}", cl.value, v))
        usd.append(r["usd"])
        ms.append(r["ms"])
        read = [c for c in _claims_from(r["claims"])] + [
            c for c in s.claims if c.provenance.kind == "assumption"
        ]
        found = {f.rule_id: f for f in engine.check_claims(read)}
        for e in s.expected:
            if e.status != Status.POSSIBLE:
                planted += 1
                x = found.get(e.rule_id)
                caught += x is not None and x.status == e.status
    return {
        "meta": data["meta"],
        "by_input": by_input,
        "wrong": wrong,
        "usd": usd,
        "ms": ms,
        "e2e": (caught, planted),
    }


def _claims_from(rows):
    from nyata.schema import Claim

    out = []
    for n, (comp, field, value) in enumerate(rows):
        prov = {"kind": "user"}
        out.append(Claim(id=f"r{n}", component=comp, field=field, value=value, unit="", provenance=prov))
    return out


def look_up_sun() -> None:
    rows = []
    for p in sunlight.places()[:SUN_PLACES]:
        s = sunlight.lookup(p["lat"], p["lon"])
        cc = s.get("cross_check") or {}
        rows.append(
            {
                "name": p["name"],
                "country": p["country"],
                "pvgis_horizontal": cc.get("pvgis_horizontal"),
                "nasa_horizontal": cc.get("nasa_horizontal"),
                "difference_pct": cc.get("difference_pct"),
                "peak_sun_hours_tilted": s["peak_sun_hours"],
            }
        )
        print(rows[-1])
    meta = {"looked_up": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")}
    SUNLIGHT.write_text(json.dumps({"meta": meta, "places": rows}, indent=1) + "\n", encoding="utf-8")


def h1_counts() -> tuple[int, int]:
    src = "".join(p.read_text() for p in (config.ROOT / "nyata" / "rules").glob("*.py"))
    rules = len(set(re.findall(r'rid, claim = "([A-Z]{2}-\d\d)"', src)))
    res = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-m", "not browser"],
        capture_output=True,
        text=True,
        cwd=config.ROOT,
    )
    # pyproject addopts adds -q, so this prints "file: count" per test file.
    tests = sum(int(n) for n in re.findall(r"^tests/\S+: (\d+)$", res.stdout, re.M))
    return rules, tests


def h5_section() -> list[str]:
    path = config.ROOT / "bench" / "live_checks.json"
    if not path.exists():
        return ["", "## H5 · Public demo without sign-up", "", "Not measured yet."]
    live = json.loads(path.read_text(encoding="utf-8"))
    form, read = live["manual_form_s"], live["image_read_s"]
    return [
        "",
        "## H5 · Public demo without sign-up",
        "",
        f"Measured on the public URL ({live['device']}); copied from `bench/live_checks.json`.",
        "",
        f"- Manual form to verdict: {form['min']:.2f}–{form['max']:.2f} s"
        f" (target ≤ {form['target']} s; {form['version']}).",
        f"- Screenshot listing read to verdict: median **{statistics.median(read['runs']):.2f} s**"
        f" over {len(read['runs'])} runs (target ≤ {read['target']} s; {read['version']}; {read['note']}).",
        f"- Horizontal overflow at 320 px and on iPhone 13: {live['overflow_px']} px.",
    ]


def h7_section() -> list[str]:
    from nyata import mcp_server

    tools = sorted(config.load("mcp")["tools"])
    out = [
        "",
        "## H7 · MCP tools callable by a plain MCP client",
        "",
        f"- Tools at `{config.load('mcp')['path']}`: **{len(tools)}** ({', '.join(f'`{t}`' for t in tools)});"
        f" server `{mcp_server.server.name}`, deterministic, no model call.",
    ]
    run = config.ROOT / "docs" / "mcp-run.md"
    if run.exists():
        text = run.read_text(encoding="utf-8")
        head = next((ln for ln in text.splitlines() if ln.startswith("Generated by")), "")
        rec = next((ln for ln in text.splitlines() if ln.startswith("Recommendation:")), "")
        out += [
            "- Recorded agent run: [`docs/mcp-run.md`](mcp-run.md), against "
            + head.split(" against ", 1)[-1],
            f"- {rec.replace('Recommendation:', 'Agent recommendation:')}",
        ]
    else:
        out += ["- Recorded agent run: not yet (`examples/agent.py --record docs/mcp-run.md`)."]
    return out


def adversarial() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(ADVERSARIAL.glob("adv-*.json"))]


def read_adversarial(path: Path = ADV_READINGS) -> None:
    """H10: read each adversarial listing with the model, as the demo does (text only, no confirmation)."""
    from nyata import llm

    out = {}
    for a in adversarial():
        t0 = time.perf_counter()
        r = llm.read_listing(a["text"])
        ms = (time.perf_counter() - t0) * 1000
        claims = [[c.component, c.field, c.value] for c in r.claims]
        out[a["id"]] = {"mode": r.mode, "reason": r.reason, "usd": r.usd, "ms": round(ms), "claims": claims}
        out[a["id"]]["dropped"] = r.dropped
        print(f"{a['id']}: {r.mode} {len(claims)} claims {r.usd:.5f} USD {ms:.0f} ms")
    meta = {"model": config.llm()["model"], "read_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")}
    path.write_text(json.dumps({"meta": meta, "listings": out}, indent=1) + "\n", encoding="utf-8")


def score_adversarial(path: Path = ADV_READINGS) -> dict | None:
    """Caught = an Impossible or Inconsistent finding from a rule on the component the adversary targeted."""
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for a in adversarial():
        r = data["listings"].get(a["id"])
        if not r or r["mode"] != "live":
            rows.append({**a, "read": 0, "on_target": [], "flags": [], "caught": False, "live": False})
            continue
        found = engine.check_claims(_claims_from(r["claims"]))
        mine = [f for f in found if f.rule_id.startswith(RULE_PREFIX[a["target"]])]
        flags = [f for f in found if f.status in FLAGS]
        caught = any(f.status in FLAGS for f in mine)
        rows.append({**a, "read": len(r["claims"]), "on_target": mine, "flags": flags, "caught": caught})
        rows[-1]["live"] = True
    return {"meta": data["meta"], "rows": rows, "usd": sum(r["usd"] for r in data["listings"].values())}


def h10_section(adv: dict | None) -> list[str]:
    head = ["", "## H10 · Adversarial round: listings written to get past the checker", ""]
    if not adv:
        return head + ["Not measured yet (run `bench/run.py --adversarial` on the host)."]
    rows = adv["rows"]
    langs = {k: sum(1 for r in rows if r["language"] == k) for k in ("en", "ms", "id")}
    caught = sum(r["caught"] for r in rows)
    guessed = sum(r["expect"] == "caught" for r in rows)
    live = sum(r["live"] for r in rows)

    def cell(fs):
        return ", ".join(f"{f.rule_id} {f.status.value}" for f in fs) or "no rule ran"

    table = [
        [
            r["id"],
            r["language"],
            r["target"],
            r["trick"],
            r["expect"],
            cell(r["on_target"]),
            "**caught**" if r["caught"] else "missed",
        ]
        for r in rows
    ]
    meta = adv["meta"]
    return head + [
        f"- Listings: **{len(rows)}** (" + ", ".join(f"{v} {k}" for k, v in langs.items()) + "),"
        " in `bench/adversarial/`, written by a second agent that saw only the public description",
        "  and the list of fields the reader can fill, not the rule code or the limit values"
        " ([brief](../bench/adversarial/BRIEF.md)).",
        "  Each file keeps the agent's own false claim, the physics it says proves the claim false,"
        " and its prediction.",
        "  Brands are invented and every listing is labelled `recreated listing`.",
        f"- Read by `{meta['model']}` ({meta['read_at']}; {live} live reads, total USD {adv['usd']:.4f}),"
        " then the rules ran on what was read,",
        "  with no confirmation step: a value the reader missed stays missed.",
        "- Caught (Impossible or Inconsistent from a rule on the targeted component):"
        f" **{caught} / {len(rows)} ({pct(caught, len(rows))})**.",
        f"  The adversary expected {guessed} to be caught.",
        "",
        *_table(["listing", "lang", "target", "trick", "agent expected", "rules on target", "result"], table),
    ]


def _table(head: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return out + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]


def report(ctl: dict, seed: dict, reads: dict | None, sun: dict | None, h1: tuple[int, int]) -> str:
    L = [
        "# Test results",
        "",
        "Generated by `make bench` (`bench/run.py`); do not edit by hand.",
        "Every number in the README, deck and video comes from this file.",
        "",
        "## H1 · Physics rules with unit tests",
        "",
        f"- Rules implemented: **{h1[0]}** (distinct rule ids in `nyata/rules/`).",
        f"- Tests collected without the browser suite: **{h1[1]}**",
        "  (`pytest --collect-only -m 'not browser'`).",
        "",
        "## H2 · Honest controls: real products from maker datasheets",
        "",
        f"- Products: **{ctl['count']}** ("
        + ", ".join(f"{v} {PLURAL[k]}" for k, v in ctl["kinds"].items())
        + "), each with datasheet URL, access date and file sha256 in `bench/controls/`.",
        f"- Rule findings run on their own datasheet values: {ctl['findings']}.",
        f"- False alarms (a real product called Impossible or Inconsistent): **{len(ctl['alarms'])}**.",
    ]
    if ctl["alarms"]:
        L += ["", *_table(["product", "rule", "status", "working"], [list(a) for a in ctl["alarms"]])]
    L += [
        "",
        "## H3 · Seeded set: recreated listings with planted false claims",
        "",
        f"- Listings: **{seed['count']}** (" + ", ".join(f"{v} {k}" for k, v in seed["langs"].items()) + ").",
        "  Brands are invented and every listing is labelled `recreated listing`;",
        "  answer keys come from the planted numbers (`bench/make_seeded.py`), not from running the engine.",
        f"- Planted findings caught from the answer-key claims: **{seed['caught']} / {seed['planted']}"
        f" ({pct(seed['caught'], seed['planted'])})**.",
        f"- Honest values left alone (key says Possible, engine agrees): {seed['agree']} / {seed['honest']}.",
        f"- Extra Impossible/Inconsistent findings outside the answer key: {len(seed['extra'])}.",
    ]
    if seed["misses"]:
        L += [
            "",
            "Misses:",
            "",
            *_table(["listing", "rule", "key", "engine"], [list(m) for m in seed["misses"]]),
        ]
    if seed["extra"]:
        L += [
            "",
            "Extra findings:",
            "",
            *_table(["listing", "rule", "status"], [list(x) for x in seed["extra"]]),
        ]
    L += ["", "## H4 · Model reading accuracy on the seeded set", ""]
    if reads:
        t, i = reads["by_input"]["text"], reads["by_input"]["image"]
        tot = [t[0] + i[0], t[1] + i[1]]
        L += [
            f"Model `{reads['meta']['model']}`, read {reads['meta']['read_at']}.",
            "A field counts as right when the model returns the answer key's value for that component",
            "and field (assumed sun hours excluded).",
            "",
            *_table(
                ["input", "fields right", "rate"],
                [
                    ["listing text", f"{t[0]} / {t[1]}", pct(*t)],
                    ["product image only", f"{i[0]} / {i[1]}", pct(*i)],
                    ["**all**", f"**{tot[0]} / {tot[1]}**", f"**{pct(*tot)}**"],
                ],
            ),
            "",
            f"- Planted findings caught end to end (model reading → engine, no user edits): "
            f"**{reads['e2e'][0]} / {reads['e2e'][1]} ({pct(*reads['e2e'])})**.",
        ]
        if reads["wrong"]:
            rows = [[w[0], w[1], w[2], w[3], "missing" if w[4] is None else w[4]] for w in reads["wrong"]]
            L += [
                "",
                "Fields read wrong or missed:",
                "",
                *_table(["listing", "input", "field", "key", "read"], rows),
            ]
    else:
        L += ["Not measured yet (`bench/readings.json` missing; run `bench/run.py --read` on the host)."]
    L += h5_section()
    L += ["", "## H6 · Two sun-hour sources compared", ""]
    if sun:
        rows = [
            [p["name"], p["country"], p["pvgis_horizontal"], p["nasa_horizontal"], p["difference_pct"]]
            for p in sun["places"]
        ]
        diffs = [abs(p["difference_pct"]) for p in sun["places"] if p["difference_pct"] is not None]
        L += [
            f"Horizontal peak sun hours (kWh/m²/day, yearly mean) from `PVGIS` and `NASA POWER`, looked up"
            f" {sun['meta']['looked_up']}. Places: **{len(diffs)}**; median absolute difference"
            f" **{statistics.median(diffs):.1f}%**, largest {max(diffs):.1f}%.",
            "",
            *_table(["place", "country", "`PVGIS`", "`NASA POWER`", "difference %"], rows),
        ]
    else:
        L += ["Not measured yet (`bench/sunlight.json` missing; run `bench/run.py --sun`)."]
    L += h7_section()
    L += ["", "## H8 · Cost and latency", ""]
    em = seed["engine_ms"]
    L += [
        f"- Rule engine per listing: p50 {quantile(em, 0.5):.2f} ms,"
        f" p95 {quantile(em, 0.95):.2f} ms (this machine)."
    ]
    if reads and reads["usd"]:
        u, m = reads["usd"], reads["ms"]
        L += [
            f"- Model read per listing: mean **USD {statistics.mean(u):.4f}**, max USD {max(u):.4f}"
            f" ({len(u)} reads, total USD {sum(u):.4f}).",
            f"- Model read latency: p50 {quantile(m, 0.5) / 1000:.1f} s,"
            f" p95 {quantile(m, 0.95) / 1000:.1f} s.",
        ]
    L += h10_section(score_adversarial())
    L += h10_after_section(score_adversarial(), score_adversarial(ADV_AFTER))
    L += agent_eval.h11_section(agent_eval.load_result())
    return "\n".join(L) + "\n"


def h10_after_section(blind: dict | None, after: dict | None) -> list[str]:
    """Second H10 score, read with the ADR 0016 reading notes. Not blind: the notes came from the misses."""
    if not blind or not after:
        return []
    caught = sum(r["caught"] for r in after["rows"])
    was = {r["id"]: r["caught"] for r in blind["rows"]}
    notes = json.loads(ADV_AFTER_NOTES.read_text(encoding="utf-8")) if ADV_AFTER_NOTES.exists() else {}
    wrong = [i for i, n in notes.items() if n.startswith("Caught for the wrong reason")]
    table = [
        [
            r["id"],
            r["target"],
            "caught" if was.get(r["id"]) else "missed",
            ", ".join(f"{f.rule_id} {f.status.value}" for f in r["on_target"]) or "no rule ran",
            "**caught**" if r["caught"] else "missed",
            notes.get(r["id"], ""),
        ]
        for r in after["rows"]
    ]
    meta = after["meta"]
    return [
        "",
        "### H10 after fixes (not blind)",
        "",
        "- The same 12 listings, read again after reading notes were added to the reader prompt"
        " (`config/llm.json` `reader.reading_notes`, [ADR 0016](decisions/0016-reader-notes-after-h10.md)).",
        "  The notes were written from the blind misses, so this score is **not blind**."
        " No rule or limit was changed. The blind score above is the H10 number.",
        f"- Read by `{meta['model']}` ({meta['read_at']}; total USD {after['usd']:.4f}).",
        f"- Caught after fixes: **{caught} / {len(after['rows'])} ({pct(caught, len(after['rows']))})**"
        + (f", of which {len(wrong)} for the wrong reason (see note)." if wrong else "."),
        "",
        *_table(["listing", "target", "blind", "rules on target after fixes", "after fixes", "note"], table),
    ]


def measured(ctl: dict, seed: dict, reads: dict | None, rules: int, agent: dict | None) -> dict:
    """The few figures the home page's Measured section shows, taken from the same run as the report."""
    out: dict = {
        "_note": "Written by `make bench` (bench/run.py) with docs/TEST-RESULTS.md; do not edit by hand.",
        "rules": rules,
        "controls": ctl["count"],
        "false_alarms": len(ctl["alarms"]),
        "seeded_listings": seed["count"],
        "seeded_caught": seed["caught"],
        "seeded_planted": seed["planted"],
        "read_usd_mean": f"{statistics.mean(reads['usd']):.4f}" if reads and reads["usd"] else None,
        "agent": None,
    }
    if agent:
        out["agent"] = {
            name: {
                arm: {"flagged": row["recommended_flagged"], "n": row["runs"]}
                for arm in ("with_tools", "without_tools")
                for row in [agent[arm]["by_set"][name]]
            }
            for name in (agent["impossible_set"], "mixed")
            if name in agent["with_tools"]["by_set"]
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--read", action="store_true", help="read every seeded listing with the model again")
    ap.add_argument("--adversarial", action="store_true", help="read the H10 adversarial listings again")
    ap.add_argument(
        "--adversarial-after",
        action="store_true",
        help="read them with today's reader as the non-blind score",
    )
    ap.add_argument(
        "--sun", action="store_true", help="look the bench places up in PVGIS and NASA POWER again"
    )
    args = ap.parse_args()
    if args.read:
        read_all()
    if args.sun:
        look_up_sun()
    if args.adversarial:
        read_adversarial()
    if args.adversarial_after:
        read_adversarial(ADV_AFTER)
    ctl, seed = run_controls(), run_seeded()
    sun = json.loads(SUNLIGHT.read_text(encoding="utf-8")) if SUNLIGHT.exists() else None
    reads, h1 = score_readings(), h1_counts()
    OUT.write_text(report(ctl, seed, reads, sun, h1), encoding="utf-8")
    page = measured(ctl, seed, reads, h1[0], agent_eval.load_result())
    MEASURED.write_text(json.dumps(page, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(config.ROOT)} and {MEASURED.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
