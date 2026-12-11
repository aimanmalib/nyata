import json

from nyata import config


def _keys(obj, prefix=""):
    out = set()
    for k, v in obj.items():
        out.add(prefix + k)
        if isinstance(v, dict):
            out |= _keys(v, prefix + k + ".")
    return out


def test_every_config_file_is_valid_json():
    files = sorted(config.CONFIG_DIR.rglob("*.json"))
    assert files
    for f in files:
        json.loads(f.read_text(encoding="utf-8"))


def test_i18n_locales_have_identical_keys():
    locales = config.site()["locales"]
    key_sets = [_keys(config.load(f"i18n/{loc}")) for loc in locales]
    assert all(ks == key_sets[0] for ks in key_sets)


def test_no_i18n_key_shadows_a_dict_method():
    # Jinja reads t.share.copy as dict.copy, so a key named like a dict method
    # prints "<built-in method ...>" on the page instead of the text.
    for loc in config.site()["locales"]:
        clash = {k for k in _keys(config.load(f"i18n/{loc}")) if k.split(".")[-1] in dir(dict)}
        assert not clash, clash


def test_unknown_locale_falls_back_to_default():
    assert config.messages("xx") == config.messages(config.site()["default_locale"])


def test_every_bound_has_source_and_access_date():
    for name, b in config.bounds().items():
        for field in ("value", "unit", "source_url", "accessed", "note"):
            assert field in b, f"{name} lacks {field}"


def test_every_bound_source_is_an_https_link_with_a_number():
    for name, b in config.bounds().items():
        assert isinstance(b["source_url"], str) and b["source_url"].startswith("https://"), name
        assert len(b["source_url"]) > len("https://"), name
        assert isinstance(b["value"], int | float) and not isinstance(b["value"], bool), name
        assert b["unit"] and b["kind"], name


def test_every_live_bound_is_read_as_a_sourced_limit():
    from nyata.rules.common import limit

    for name in config.bounds():
        assert limit(name) is not None, name


def test_five_statuses_present():
    assert set(config.messages("en")["status"]) == {
        "possible",
        "impossible",
        "inconsistent",
        "unsupported",
        "unverifiable",
    }
