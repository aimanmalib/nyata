"""config/loads.json: every load a listing may promise is sourced, named in the listing's words, and checked.

These tests read the live file but only lock its SHAPE (sources, aliases, the rules answering), never the
watts or the words themselves: the file is the owner's to change.
"""

import pytest
from rule_bounds import BOUNDS

from nyata import config, inputs, llm
from nyata.rules.common import Facts
from nyata.rules.kit import Parts, kt03_usage, kt04_surge
from nyata.schema import Status

LOADS = config.load("loads")
KEYS = sorted(LOADS["loads"])
NONE = Facts()


def fx(**v):
    return Facts.from_values(v)


def usage_parts(usage, inverter=NONE):
    kit = fx(panel_count=2, peak_sun_hours=4.8)
    battery = fx(chemistry="lifepo4", energy_wh=1280)
    return Parts(fx(pmax_w=200), battery, inverter, NONE, kit, usage)


@pytest.mark.parametrize("key", KEYS)
def test_every_load_is_sourced(key):
    e = LOADS["loads"][key]
    assert e["source_url"].startswith("https://"), key
    assert e["accessed"] and e["note"], key
    assert e["watts"] > 0 and 0 < e["duty_cycle"] <= 1, key
    assert e["surge_factor"] is None or e["surge_factor"] >= 1, key


@pytest.mark.parametrize("key", KEYS)
def test_every_load_has_a_word_besides_its_key(key):
    words = [a for a, k in LOADS["aliases"].items() if k == key and a != key]
    assert words, f"{key}: no listing word maps to it"
    assert all(a == a.casefold() for a in words), key  # the reader compares casefolded text


def test_aliases_point_at_loads_and_the_form_offers_them_all():
    assert set(LOADS["aliases"].values()) <= set(LOADS["loads"])
    assert set(inputs.catalogue()["usage"]["load"]["options"]) == set(LOADS["loads"])


@pytest.mark.parametrize("key", KEYS)
def test_every_load_has_a_label_in_every_language(key):
    for loc in config.site()["locales"]:
        assert config.messages(loc)["option"].get(key), (loc, key)


@pytest.mark.parametrize("alias", sorted(LOADS["aliases"]))
def test_a_usage_sentence_names_the_load_without_the_model(alias):
    got = llm._usage_by_rules(f"Boleh jalan {alias} 5 jam setiap malam")
    assert got.get("load") == LOADS["aliases"][alias] and got.get("hours") == 5


@pytest.mark.parametrize("key", KEYS)
def test_kt03_judges_every_load(key):
    x = kt03_usage(usage_parts(fx(load=key, hours=4, period="night")), BOUNDS)
    assert x.rule_id == "KT-03" and x.status in {Status.POSSIBLE, Status.UNSUPPORTED}, key
    assert key in x.substitution and "need" in x.substitution


@pytest.mark.parametrize("key", KEYS)
def test_kt04_judges_a_load_only_when_its_surge_is_sourced(key):
    x = kt04_surge(usage_parts(fx(load=key, hours=1), fx(peak_w=100000)), BOUNDS)
    if LOADS["loads"][key]["surge_factor"] is None:
        assert x.reason == "no-sourced-limit" and f"loads.{key}.surge_factor" in x.substitution
    else:
        assert x.status == Status.POSSIBLE and x.reason is None
