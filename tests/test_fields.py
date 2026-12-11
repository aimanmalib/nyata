"""config/fields.json lists every value the rules read, with a label in every language."""

import re
from pathlib import Path

from nyata import config
from nyata.engine import COMPONENTS
from nyata.locale import lookup

RULES = Path(__file__).resolve().parent.parent / "nyata" / "rules"
READ = re.compile(r"\.(?:num|text|signed|used)\(\"([a-z_0-9]+)\"")


def test_components_match_the_engine():
    assert tuple(config.load("fields")["components"]) == COMPONENTS


def test_every_field_a_rule_reads_is_listed():
    listed = {f for fields in config.load("fields")["components"].values() for f in fields}
    read = {m for path in RULES.glob("*.py") for m in READ.findall(path.read_text())}
    assert read, "the pattern found no field reads; update it with the rule code"
    assert read <= listed, f"rules read fields missing from config/fields.json: {sorted(read - listed)}"


def test_field_specs_are_well_formed_and_labelled():
    for component, fields in config.load("fields")["components"].items():
        for name, spec in fields.items():
            assert spec["kind"] in {"number", "signed", "text"}, f"{component}.{name}"
            assert isinstance(spec["unit"], str)
            for locale in config.site()["locales"]:
                messages = config.messages(locale)
                assert lookup(messages, f"field.{component}.{name}"), f"{locale}: field.{component}.{name}"
                assert lookup(messages, f"component.{component}"), f"{locale}: component.{component}"
