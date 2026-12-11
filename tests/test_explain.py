"""PRD K4: a model sentence may only use rule ids that ran and numbers the rules produced."""

import pytest
from llm_fakes import FakeClient

from nyata import config, engine, explain, inputs, llm


@pytest.fixture
def findings():
    values = {"panel": {"pmax_w": 300, "length_mm": 1000, "width_mm": 500}}
    return engine.check_claims(inputs.to_claims(values))


def _good(findings):
    f = next(f for f in findings if f.inputs_used)
    n = f.inputs_used[0].value
    return [explain.Sentence(f.rule_id, f"{f.rule_id}: the listing states {n:g}.")]


def test_sentence_with_rule_numbers_passes(findings):
    assert explain.check(_good(findings), findings, 6) is None


def test_invented_number_falls_back_to_template(findings):
    rid = findings[0].rule_id
    out = explain.choose([explain.Sentence(rid, f"{rid}: this panel makes 987654 W.")], findings, "en", 6)
    assert out.source == "template" and out.rejected.startswith("unsupported_number")
    assert [s.rule_id for s in out.sentences] == [f.rule_id for f in findings]


def test_rule_that_did_not_run_is_rejected(findings):
    assert explain.check([explain.Sentence("ZZ-99", "ZZ-99: fine.")], findings, 6).startswith("unknown_rule")


def test_too_many_sentences_rejected(findings):
    assert explain.check(_good(findings) * 7, findings, 6) == "too_many_sentences"


def test_percentages_and_separators_are_readings_of_known_numbers():
    known = {0.2034, 1500.0}
    assert explain.number_ok("20.3", known)
    assert explain.number_ok("20", known)
    assert explain.number_ok("1,500", known) and explain.number_ok("1.500", known)
    assert not explain.number_ok("21", known)


def test_decimal_numbers_compare_at_the_places_written():
    # K4 regression: a written x.5 used to pass against a whole known number (2.5 vs 3).
    assert not explain.number_ok("2.5", {3.0})
    assert not explain.number_ok("209.5", {210.0})
    assert not explain.number_ok("1.5", {1.0, 2.0})
    assert explain.number_ok("2.6", {2.64})
    assert explain.number_ok("26", {0.264})
    assert explain.number_ok("1,000", {1000.0})
    assert explain.number_ok("2,6", {2.64})


def test_made_up_decimal_sentence_is_rejected(findings):
    known = explain.known_numbers(findings)
    fake = next(f"{n - 0.5:g}" for n in sorted(known) if n == int(n) and n > 1 and (n - 0.5) not in known)
    f = findings[0]
    reason = explain.check([explain.Sentence(f.rule_id, f"{f.rule_id}: about {fake}.")], findings, 6)
    assert reason == f"unsupported_number:{f.rule_id}:{fake}"


def test_template_uses_config_strings(findings):
    t = explain.template(findings, "ms")
    assert t.source == "template" and all(s.text.startswith(s.rule_id + ": ") for s in t.sentences)


def test_explain_call_uses_the_check(findings, tmp_path):
    ledger = llm.Ledger(tmp_path / "l.sqlite3")
    rid = findings[0].rule_id
    bad = FakeClient({"sentences": [{"rule_id": rid, "text": "It is 31337 W."}]})
    assert llm.explain(findings, "en", ledger=ledger, model_client=bad).source == "template"
    good = FakeClient({"sentences": [{"rule_id": s.rule_id, "text": s.text} for s in _good(findings)]})
    out = llm.explain(findings, "en", ledger=ledger, model_client=good)
    assert out.source == "model"
    assert config.llm()["languages"]["en"] in good.calls[0]["system"]


def test_recorded_explanations_pass_the_check():
    for sid in config.site()["examples"]["ids"]:
        import json

        listing = json.loads((config.ROOT / "bench/seeded" / f"{sid}.json").read_text())
        claims = llm.read_listing(listing["text"], model_client=None).claims
        findings = engine.check_claims(claims)
        for loc in config.site()["locales"]:
            out = llm.explain(findings, loc, model_client=None)
            assert out.source in {"model", "template"}
            assert explain.check(out.sentences, findings, 6) is None or out.source == "template"
