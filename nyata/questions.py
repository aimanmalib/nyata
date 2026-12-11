"""Draft questions to the seller for values a check needed but the listing left out (PRD scope item 8).

Only findings that stopped for a missing value lead to a question; a missing sourced limit is our gap,
not the seller's. Nyata never sends anything: the drafts are text the person copies. Wording lives in
config/seller_questions.json.
"""

from __future__ import annotations

import re
from typing import Any

from nyata import config
from nyata.rules.findings import MISSING_INPUT
from nyata.schema import Finding, Status

_SPLIT = re.compile(r",\s*|\s+or\s+|\s+and\s+")


def missing_fields(f: Finding) -> list[str]:
    """Value names a finding stopped for (the rules write them as 'needs a, b')."""
    if (
        f.status != Status.UNVERIFIABLE
        or f.reason != MISSING_INPUT
        or not f.substitution.startswith("needs ")
    ):
        return []
    return [w for w in _SPLIT.split(f.substitution.removeprefix("needs ")) if w]


def draft(findings: list[Finding]) -> dict[str, Any] | None:
    """{'asks': [question ids], 'text': {lang: message}}, or None when nothing is worth asking."""
    cfg = config.load("seller_questions")
    asks: list[str] = []
    for f in findings:
        for name in missing_fields(f):
            q = cfg["fields"].get(name)
            if q and q not in asks:
                asks.append(q)
    if not asks:
        return None
    text = {}
    for lang in cfg["languages"]:
        t = cfg["text"][lang]
        lines = [t["intro"], *(f"{i}. {t[q]}" for i, q in enumerate(asks, 1)), t["outro"]]
        text[lang] = "\n".join(lines)
    return {"asks": asks, "languages": cfg["languages"], "text": text}
