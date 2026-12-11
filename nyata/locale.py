"""Pick the reader's language and look up UI strings. Strings live in config/i18n, never in code."""

from __future__ import annotations

from typing import Any

from starlette.requests import Request

from nyata import config


def pick_locale(request: Request) -> str:
    """?lang= wins, then the first supported Accept-Language tag, then the site default."""
    site = config.site()
    supported = site["locales"]
    asked = request.query_params.get("lang", "")
    if asked in supported:
        return asked
    for part in request.headers.get("accept-language", "").split(","):
        tag = part.split(";")[0].strip().lower()[:2]
        if tag in supported:
            return tag
    return site["default_locale"]


def lookup(messages: dict[str, Any], key: str) -> str | None:
    """Dotted key ('finding.pv01.possible') to its string, or None when absent."""
    node: Any = messages
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node if isinstance(node, str) else None


def text(locale: str, key: str, **values: Any) -> str:
    """The string for `key` in `locale`, with {placeholders} filled. Falls back to the key itself."""
    found = lookup(config.messages(locale), key)
    return key if found is None else found.format(**values)
