"""Read-only access to the JSON files in config/. Code reads values; it never stores them."""

from __future__ import annotations

import json
import os
from functools import cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = Path(os.environ.get("NYATA_CONFIG_DIR", ROOT / "config"))


@cache
def load(name: str) -> dict[str, Any]:
    """Load config/<name>.json (name may include a sub-path such as 'i18n/en')."""
    path = CONFIG_DIR / f"{name}.json"
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def site() -> dict[str, Any]:
    return load("site")


def llm() -> dict[str, Any]:
    return load("llm")


def bounds() -> dict[str, Any]:
    return load("bounds")["bounds"]


def messages(locale: str) -> dict[str, Any]:
    if locale not in site()["locales"]:
        locale = site()["default_locale"]
    return load(f"i18n/{locale}")


def state_dir() -> Path:
    path = Path(os.environ.get("NYATA_STATE_DIR", ROOT / "state"))
    path.mkdir(parents=True, exist_ok=True)
    return path
