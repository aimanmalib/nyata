"""The live limits file against the bench sets: answer keys must match, real products must pass."""

import ast
import json
from pathlib import Path

import pytest

from nyata import config
from nyata.rules import check_claims
from nyata.rules.battery import check_battery
from nyata.rules.common import Facts
from nyata.rules.controller import check_controller
from nyata.rules.inverter import check_inverter
from nyata.rules.panel import check_panel
from nyata.schema import ControlProduct, SeededListing, Status

BENCH = Path(__file__).resolve().parent.parent / "bench"
SEEDED = sorted((BENCH / "seeded").glob("*.json"))
CONTROLS = sorted((BENCH / "controls").glob("*.json"))
IMPLEMENTED = ("PV-", "BT-", "IN-", "CC-", "KT-")


def _load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def _seed_cases():
    for p in SEEDED:
        s = SeededListing(**_load(p))
        for e in s.expected:
            if e.rule_id.startswith(IMPLEMENTED):
                yield pytest.param(s, e, id=f"{s.id}-{e.rule_id}")


@pytest.mark.parametrize(("listing", "expected"), list(_seed_cases()))
def test_seeded_answer_key(listing, expected):
    got = {x.rule_id: x for x in check_claims(listing.claims)}
    assert expected.rule_id in got, f"{expected.rule_id} not produced"
    x = got[expected.rule_id]
    assert x.status == expected.status, x.substitution
    if expected.reason:
        assert x.reason == expected.reason


# A real panel to pair with a real controller: its own nominal PV power at 12 V, on a tropical morning.
PAIR_PANEL = "panel-renogy-rsp100dc.json"


def _controller_case(c: ControlProduct):
    panel = ControlProduct(**_load(BENCH / "controls" / PAIR_PANEL)).values
    n = int(c.values["max_pv_power_w"]["12"] // panel["pmax_w"])
    kit = Facts.from_values({"panel_count": n, "min_ambient_c": 20})
    ctl = Facts.from_values(
        {k: v for k, v in c.values.items() if not isinstance(v, (list, dict))} | {"battery_v": 12}
    )
    return check_controller(ctl, Facts.from_values(panel), kit, Facts())


def _control_findings(c: ControlProduct):
    f = Facts.from_values(c.values)
    if c.kind == "controller":
        return _controller_case(c)
    if c.kind == "inverter":
        return check_inverter(f)
    return check_panel(f) if c.kind == "panel" else check_battery(f)


@pytest.mark.parametrize("path", CONTROLS, ids=lambda p: p.stem)
def test_real_products_are_never_called_impossible_or_inconsistent(path):
    c = ControlProduct(**_load(path))
    findings = _control_findings(c)
    assert findings, "a control product should exercise at least one rule"
    bad = [
        (x.rule_id, x.status.value, x.substitution)
        for x in findings
        if x.status in {Status.IMPOSSIBLE, Status.INCONSISTENT}
    ]
    assert not bad


def test_real_battery_feeds_a_real_inverter():
    battery = Facts.from_values(
        ControlProduct(**_load(BENCH / "controls/battery-victron-lfp-smart-12-8-100.json")).values
    )
    inverter = Facts.from_values(
        ControlProduct(**_load(BENCH / "controls/inverter-victron-phoenix-12-1200.json")).values
    )
    x = check_battery(battery, inverter)[-1]
    assert (x.rule_id, x.status) == ("BT-04", Status.POSSIBLE)


def _all_findings():
    out = []
    for p in SEEDED:
        out += check_claims(SeededListing(**_load(p)).claims)
    for p in CONTROLS:
        out += _control_findings(ControlProduct(**_load(p)))
    return out


def _lookup(messages, key):
    node = messages
    for part in key.split("."):
        node = node[part]
    return node


@pytest.mark.parametrize("locale", ["en", "ms"])
def test_every_message_key_has_text(locale):
    msgs = config.messages(locale)
    for x in _all_findings():
        assert isinstance(_lookup(msgs, x.message_key), str), x.message_key


@pytest.mark.parametrize("locale", ["en", "ms"])
def test_every_finding_text_is_used_by_some_rule_reason(locale):
    """No orphan strings: each finding.* key matches a rule id and a reason or status the code can emit."""
    src = "".join(
        (Path(__file__).resolve().parent.parent / "nyata/rules" / n).read_text()
        for n in ("panel.py", "battery.py", "inverter.py", "controller.py", "kit.py", "findings.py")
    )
    for rule, texts in config.messages(locale)["finding"].items():
        for tail in texts:
            word = tail.replace("_", "-")
            assert f'"{word}"' in src or tail in {s.value for s in Status} or word in src, f"{rule}.{tail}"


def test_no_limit_values_in_rule_code():
    """Limits live in config/bounds.json; rule code must not hold a copy of one as a number (ADR 0002)."""
    consts = set()
    for p in (Path(__file__).resolve().parent.parent / "nyata/rules").glob("*.py"):
        consts |= {
            n.value
            for n in ast.walk(ast.parse(p.read_text()))
            if isinstance(n, ast.Constant) and isinstance(n.value, float)
        }
    for name, b in config.bounds().items():
        v = b["value"]
        if isinstance(v, float) and v != 1.0:
            assert v not in consts, f"{name} value {v} appears in rule code"


@pytest.mark.parametrize(
    "path", [p for p in CONTROLS if p.stem.startswith("controller-")], ids=lambda p: p.stem
)
def test_harvest_cap_never_understates_a_real_controller(path):
    """mppt_charge_v_factor must let a real MPPT controller pass its own nominal PV power."""
    from nyata.rules.controller import mppt_cap_w

    c = ControlProduct(**_load(path))
    for volts, watts in c.values["max_pv_power_w"].items():
        ctl = Facts.from_values({"type": c.values["type"], "rated_current_a": c.values["rated_current_a"]})
        cap = mppt_cap_w(ctl, Facts.from_values({"nominal_v": float(volts)}))
        assert cap >= watts, (volts, cap, watts)
