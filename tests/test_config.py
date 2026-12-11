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


def test_unknown_locale_falls_back_to_default():
    assert config.messages("xx") == config.messages(config.site()["default_locale"])


def test_every_bound_has_source_and_access_date():
    for name, b in config.bounds().items():
        for field in ("value", "unit", "source_url", "accessed", "note"):
            assert field in b, f"{name} lacks {field}"


def test_five_statuses_present():
    assert set(config.messages("en")["status"]) == {
        "possible", "impossible", "inconsistent", "unsupported", "unverifiable"}
