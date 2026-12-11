"""The bench sets as the engine sees them: real control products and seeded listings, checked the same way
by the tests (tests/test_rules_bench.py) and by `make bench` (bench/run.py)."""

from __future__ import annotations

import json
from pathlib import Path

from nyata import config
from nyata.rules.battery import check_battery
from nyata.rules.common import Facts
from nyata.rules.controller import check_controller
from nyata.rules.inverter import check_inverter
from nyata.rules.panel import check_panel
from nyata.schema import ControlProduct, Finding, SeededListing

BENCH = config.ROOT / "bench"
# A real panel to pair with a real controller: its own nominal PV power at 12 V, on a tropical morning.
PAIR_PANEL = "panel-renogy-rsp100dc"
PAIR_AMBIENT_C = 20


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def controls() -> list[ControlProduct]:
    return [ControlProduct(**_load(p)) for p in sorted((BENCH / "controls").glob("*.json"))]


def seeded() -> list[SeededListing]:
    return [SeededListing(**_load(p)) for p in sorted((BENCH / "seeded").glob("seed-*.json"))]


def _controller_case(c: ControlProduct) -> list[Finding]:
    panel = ControlProduct(**_load(BENCH / "controls" / f"{PAIR_PANEL}.json")).values
    n = int(c.values["max_pv_power_w"]["12"] // panel["pmax_w"])
    kit = Facts.from_values({"panel_count": n, "min_ambient_c": PAIR_AMBIENT_C})
    ctl = Facts.from_values(
        {k: v for k, v in c.values.items() if not isinstance(v, (list, dict))} | {"battery_v": 12}
    )
    return check_controller(ctl, Facts.from_values(panel), kit, Facts())


def control_findings(c: ControlProduct) -> list[Finding]:
    """Every rule a real product's own datasheet values can exercise, on their own."""
    f = Facts.from_values(c.values)
    if c.kind == "controller":
        return _controller_case(c)
    if c.kind == "inverter":
        return check_inverter(f)
    return check_panel(f) if c.kind == "panel" else check_battery(f)
