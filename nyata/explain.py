"""Checks a model-written explanation against the rule output, or falls back to fixed sentences (PRD K4).

Every sentence must name the id of a rule that ran (for example PV-01), and every number in a sentence must
appear in that listing's findings: an input, a limit, a margin, or a number in the worked substitution.
One failed sentence and the whole explanation is replaced by the deterministic one built from config/i18n.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from nyata import locale
from nyata.schema import Finding

RULE_ID = re.compile(r"\b[A-Z]{2}-\d{2}\b")
NUMBER = re.compile(r"(?<![\w.,])[-−]?\d+(?:[.,]\d+)*")


@dataclass(frozen=True)
class Sentence:
    rule_id: str
    text: str


@dataclass(frozen=True)
class Explanation:
    sentences: list[Sentence]
    source: str  # "model" | "template"
    rejected: str | None = None  # why the model's sentences were not used


def known_numbers(findings: Iterable[Finding]) -> set[float]:
    out: set[float] = set()
    for f in findings:
        for i in f.inputs_used:
            out.add(float(i.value))
        if f.bound is not None:
            out.add(float(f.bound.value))
        if f.margin is not None:
            out.add(float(f.margin))
        for text in (f.substitution, f.formula):
            for token in NUMBER.findall(RULE_ID.sub(" ", text)):
                out.update(_readings(token))
    return out


def _readings(token: str) -> set[float]:
    """Every value a written number can mean: 1,000 = 1000 or 1.0; 1.000 = 1.0 or 1000; 2,5 = 2.5."""
    token = token.replace("−", "-")
    seps = [c for c in token if c in ".,"]
    values: set[float] = set()
    if not seps:
        values.add(float(token))
        return values
    for decimal in ".,":
        group = "," if decimal == "." else "."
        parts = token.split(decimal)
        if len(parts) > 2:
            continue
        whole = parts[0]
        if group in whole:
            chunks = whole.split(group)
            if not all(len(c) == 3 for c in chunks[1:]):
                continue
            whole = "".join(chunks)
        try:
            values.add(float(whole + ("." + parts[1] if len(parts) == 2 else "")))
        except ValueError:
            continue
    return values


def _decimals(token: str) -> list[int]:
    m = re.search(r"[.,](\d+)$", token)
    return sorted({0, len(m.group(1))}) if m else [0]


def number_ok(token: str, known: set[float]) -> bool:
    """A written number passes when it is a known number (or that number as a percentage), as rounded."""
    for value in _readings(token):
        for n in known:
            for scaled in (n, n * 100):
                for d in _decimals(token):
                    if abs(round(scaled, d) - value) <= 10 ** (-d) / 2 + 1e-9:
                        return True
    return False


def check(sentences: list[Sentence], findings: list[Finding], max_sentences: int) -> str | None:
    """None when the sentences pass K4, else a short reason."""
    if not sentences:
        return "empty"
    if len(sentences) > max_sentences:
        return "too_many_sentences"
    ran = {f.rule_id for f in findings}
    known = known_numbers(findings)
    for s in sentences:
        cited = set(RULE_ID.findall(s.text)) | {s.rule_id}
        if not cited or not cited <= ran:
            return f"unknown_rule:{','.join(sorted(cited - ran)) or s.rule_id}"
        for token in NUMBER.findall(RULE_ID.sub(" ", s.text)):
            if not number_ok(token, known):
                return f"unsupported_number:{s.rule_id}:{token}"
    return None


def template(findings: list[Finding], loc: str) -> Explanation:
    """One fixed sentence per finding from config/i18n; no model, no numbers that are not on the card."""
    return Explanation(
        [Sentence(f.rule_id, f"{f.rule_id}: {locale.text(loc, f.message_key)}") for f in findings],
        "template",
    )


def choose(sentences: list[Sentence], findings: list[Finding], loc: str, max_sentences: int) -> Explanation:
    reason = check(sentences, findings, max_sentences)
    if reason is None:
        return Explanation(sentences, "model")
    fallback = template(findings, loc)
    return Explanation(fallback.sentences, "template", rejected=reason)
