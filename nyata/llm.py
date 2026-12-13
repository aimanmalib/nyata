"""The only module that talks to the language model.

The model reads; rules decide. This module owns the API key lookup, the spend ledger and the
budget guard (daily and total USD caps and reads per hour per address, from config/llm.json), and the three
jobs the model is allowed (PRD K3): read a listing into claims with evidence, turn a usage sentence into
{load, watts, hours}, and write a short explanation that must pass the number check in nyata/explain.py.
Every call goes through `guarded_call`. Without a live answer the recorded run is played back.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anthropic

from nyata import config, images, inputs, locale, replay
from nyata import explain as explain_mod
from nyata.schema import Claim, Finding, Provenance


class BudgetExceeded(RuntimeError):
    """Raised before a call when the daily or total spend cap is already reached."""


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int

    def cost_usd(self) -> float:
        price = config.llm()["price_usd_per_mtok"]
        return (self.input_tokens * price["input"] + self.output_tokens * price["output"]) / 1_000_000


def api_key() -> str | None:
    """Key from the environment, else from the key file named in config (KEY=value lines)."""
    cfg = config.llm()
    if os.environ.get(cfg["key_env"]):
        return os.environ[cfg["key_env"]]
    path = Path(os.path.expanduser(cfg["key_file"]))
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == cfg["key_env"]:
            return value.strip().strip("'\"") or None
    return None


class Ledger:
    """Append-only spend log in SQLite under state/."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or config.state_dir() / Path(config.llm()["ledger_path"]).name
        with self._db() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS spend (ts REAL NOT NULL, purpose TEXT NOT NULL,"
                " model TEXT NOT NULL, input_tokens INTEGER NOT NULL,"
                " output_tokens INTEGER NOT NULL, usd REAL NOT NULL)"
            )
            db.execute("CREATE TABLE IF NOT EXISTS reads (ts REAL NOT NULL, who TEXT NOT NULL)")

    def _db(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def record(self, purpose: str, model: str, usage: Usage, ts: float | None = None) -> float:
        usd = usage.cost_usd()
        with self._db() as db:
            db.execute(
                "INSERT INTO spend VALUES (?, ?, ?, ?, ?, ?)",
                (
                    ts if ts is not None else time.time(),
                    purpose,
                    model,
                    usage.input_tokens,
                    usage.output_tokens,
                    usd,
                ),
            )
        return usd

    def spent(self, since: float = 0.0) -> float:
        with self._db() as db:
            row = db.execute("SELECT COALESCE(SUM(usd), 0) FROM spend WHERE ts >= ?", (since,))
            (total,) = row.fetchone()
        return float(total)

    def _who(self, ip: str) -> str:
        """Keyed hash of the client address; the address itself is never stored."""
        salt_path = self.path.parent / config.llm()["reads_salt_file"]
        if not salt_path.is_file():
            salt_path.write_text(secrets.token_hex(32), encoding="utf-8")
            salt_path.chmod(0o600)
        salt = salt_path.read_text(encoding="utf-8").strip().encode()
        return hmac.new(salt, ip.encode(), hashlib.sha256).hexdigest()[:32]

    def record_read(self, ip: str, ts: float | None = None) -> None:
        with self._db() as db:
            when = ts if ts is not None else time.time()
            db.execute("INSERT INTO reads VALUES (?, ?)", (when, self._who(ip)))

    def reads_last_hour(self, ip: str, now: float | None = None) -> int:
        now = time.time() if now is None else now
        with self._db() as db:
            row = db.execute(
                "SELECT COUNT(*) FROM reads WHERE who = ? AND ts > ?", (self._who(ip), now - 3600)
            )
            (n,) = row.fetchone()
        return int(n)

    def check(self, now: float | None = None) -> None:
        """Raise BudgetExceeded when either cap in config/llm.json is reached."""
        budget = config.llm()["budget"]
        now = time.time() if now is None else now
        day_start = now - (now % 86400)
        if self.spent() >= budget["usd_total"]:
            raise BudgetExceeded("total")
        if self.spent(day_start) >= budget["usd_per_day"]:
            raise BudgetExceeded("daily")


def client():
    """Anthropic client, or None when no key is configured (the app then runs in replay mode)."""
    key = api_key()
    if not key:
        return None
    import anthropic

    return anthropic.Anthropic(api_key=key, max_retries=2, timeout=60.0)


def ping(ledger: Ledger | None = None) -> float:
    """One tiny call to prove the key works; the cost goes to the ledger. Returns USD spent."""
    ledger = ledger or Ledger()
    ledger.check()
    c = client()
    if c is None:
        raise RuntimeError("no model key configured")
    cfg = config.llm()
    msg = c.messages.create(
        model=cfg["model"],
        max_tokens=64,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": "Reply with the single word: ok"}],
    )
    return ledger.record("ping", cfg["model"], Usage(msg.usage.input_tokens, msg.usage.output_tokens))


_DEFAULT: Any = object()


@dataclass(frozen=True)
class CallResult:
    raw: dict[str, Any] | None
    reason: str | None  # None = live answer; else why the live model was not used
    usd: float = 0.0


def guarded_call(
    *,
    purpose: str,
    key: str,
    request: dict[str, Any],
    kwargs: dict[str, Any],
    tool_name: str,
    ledger: Ledger,
    model_client: Any = _DEFAULT,
    ip: str | None = None,
    record: bool = False,
    now: float | None = None,
) -> CallResult:
    """One model call behind every guard: key present, spend caps, reads per hour per address.

    Returns the tool input the model wrote, or the reason there is none (the caller then plays back a
    recording). With `record`, a live answer is saved as a recording under config/llm.json `replay_dir`.
    """
    c = client() if model_client is _DEFAULT else model_client
    if c is None:
        return CallResult(None, "no_key")
    try:
        ledger.check(now=now)
    except BudgetExceeded as exc:
        return CallResult(None, f"budget_{exc}")
    limit = config.llm()["budget"]["reads_per_hour_per_ip"]
    if ip is not None and ledger.reads_last_hour(ip, now=now) >= limit:
        return CallResult(None, "rate_limited")
    try:
        msg = c.messages.create(**kwargs)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
        return CallResult(None, "key_rejected")
    except anthropic.RateLimitError:
        return CallResult(None, "provider_busy")
    except anthropic.APIStatusError:
        return CallResult(None, "provider_error")
    except anthropic.APIConnectionError:
        return CallResult(None, "provider_unreachable")
    usage = Usage(int(msg.usage.input_tokens), int(msg.usage.output_tokens))
    usd = ledger.record(purpose, kwargs["model"], usage, ts=now)
    if ip is not None:
        ledger.record_read(ip, ts=now)
    if getattr(msg, "stop_reason", None) == "refusal":
        return CallResult(None, "refused", usd)
    raw = next(
        (b.input for b in msg.content if getattr(b, "type", None) == "tool_use" and b.name == tool_name), None
    )
    if not isinstance(raw, dict):
        return CallResult(None, "no_tool_call", usd)
    if record:
        replay.save(
            key,
            kind=purpose,
            model=kwargs["model"],
            request=request,
            raw=raw,
            usage={"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens},
        )
    return CallResult(raw, None, usd)


# --- The three jobs ---------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Reading:
    """Claims read from one listing. mode: live | replay | unavailable (then the manual form is used)."""

    mode: str
    reason: str | None
    claims: list[Claim]
    dropped: list[str]
    usd: float = 0.0


class ReadError(ValueError):
    def __init__(self, key: str, **details: Any):
        super().__init__(key)
        self.key, self.details = key, details


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def reader_system() -> str:
    """The reader's system prompt: the base text plus the reading notes from config/llm.json (ADR 0016)."""
    rcfg = config.llm()["reader"]
    notes = rcfg.get("reading_notes") or []
    if not notes:
        return rcfg["system"]
    return rcfg["system"] + "\n\nReading notes:\n" + "\n".join(f"- {n}" for n in notes)


def reader_tool() -> dict[str, Any]:
    """Tool schema built from config/fields.json, so the model can only name fields the rules read."""
    cat = inputs.catalogue()
    keys = [f"{c}.{f}" for c, fields in cat.items() for f in fields]
    specs = [spec for fields in cat.values() for spec in fields.values()]
    words = sorted({w for spec in specs for w in spec.get("options", [])})
    item = {
        "type": "object",
        "additionalProperties": False,
        "required": ["field", "value_number", "value_text", "quote", "image_index", "box_px"],
        "properties": {
            "field": {"type": "string", "enum": keys, "description": "component.field"},
            "value_number": {"type": ["number", "null"], "description": "the number as stated"},
            "value_text": {
                "anyOf": [{"type": "string", "enum": words}, {"type": "null"}],
                "description": "option word",
            },
            "quote": {"type": ["string", "null"], "description": "shortest exact text with the value"},
            "image_index": {"type": ["integer", "null"], "description": "0-based image with the value"},
            "box_px": {
                "type": ["array", "null"],
                "items": {"type": "number"},
                "description": "[x0, y0, x1, y1] pixels around the printed value",
            },
        },
    }
    return {
        "name": config.llm()["reader"]["tool_name"],
        "description": "Record every value the listing states, each with its evidence.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["claims"],
            "properties": {"claims": {"type": "array", "items": item}},
        },
    }


def claims_from_raw(
    raw: dict[str, Any], text: str, imgs: list[images.Image]
) -> tuple[list[Claim], list[str]]:
    """Model tool input -> claims. Values the listing does not evidence are dropped, never guessed."""
    cfg = config.llm()["reader"]
    cat = inputs.catalogue()
    haystack = _squash(text)
    claims: list[Claim] = []
    dropped: list[str] = []
    seen: set[str] = set()
    for item in (raw.get("claims") or [])[: cfg["max_claims"]]:
        name = str(item.get("field", ""))
        component, _, field = name.partition(".")
        spec = cat.get(component, {}).get(field)
        if spec is None or name in seen:
            dropped.append(f"{name}:{'duplicate' if spec else 'unknown_field'}")
            continue
        raw_value = item.get("value_text") if spec["kind"] == "text" else item.get("value_number")
        if spec["kind"] == "text" and raw_value not in spec.get("options", []):
            dropped.append(f"{name}:bad_option")
            continue
        try:
            value = inputs.clean(component, field, raw_value)
        except inputs.InputError as exc:
            dropped.append(f"{name}:{exc.key}")
            continue
        quote = (item.get("quote") or "").strip()[: cfg["max_quote_chars"]] or None
        index, box = item.get("image_index"), item.get("box_px")
        if quote and _squash(quote) in haystack:
            prov = Provenance(kind="quote", quote=quote)
        elif isinstance(index, int) and 0 <= index < len(imgs) and isinstance(box, list):
            frac = images.box_fraction(imgs[index], box)
            if frac is None:
                dropped.append(f"{name}:bad_box")
                continue
            prov = Provenance(kind="image_region", image_index=index, bbox=frac, quote=quote)
        else:
            dropped.append(f"{name}:no_evidence")
            continue
        seen.add(name)
        claims.append(
            Claim(id=name, component=component, field=field, value=value, unit=spec["unit"], provenance=prov)
        )
    return claims, dropped


def read_listing(
    text: str,
    blobs: list[bytes] | None = None,
    *,
    ip: str | None = None,
    ledger: Ledger | None = None,
    model_client: Any = _DEFAULT,
    record: bool = False,
    now: float | None = None,
) -> Reading:
    """Listing text and up to the configured number of images -> claims with evidence (PRD §3.1 item 3)."""
    cfg, rcfg = config.llm(), config.llm()["reader"]
    text = (text or "").strip()
    if len(text) > rcfg["max_listing_chars"]:
        raise ReadError("listing_too_long", max=rcfg["max_listing_chars"])
    imgs = images.load_all(blobs or [])
    if not text and not imgs:
        raise ReadError("empty_listing")
    k = replay.key("read", text, [i.sha256 for i in imgs])
    content: list[dict[str, Any]] = []
    for n, img in enumerate(imgs):
        content.append({"type": "text", "text": f"Image {n}:"})
        data = base64.standard_b64encode(img.data).decode("ascii")
        source = {"type": "base64", "media_type": img.media_type, "data": data}
        content.append({"type": "image", "source": source})
    body = text or "(no text; read the images)"
    content.append({"type": "text", "text": f"{rcfg['user_intro']}\n\n{body}"})
    tool = reader_tool()
    result = guarded_call(
        purpose="read",
        key=k,
        request={"text": text, "image_sha256": [i.sha256 for i in imgs]},
        kwargs={
            "model": cfg["model"],
            "max_tokens": rcfg["max_tokens"],
            "system": reader_system(),
            "tools": [tool],
            "tool_choice": {"type": "tool", "name": tool["name"]},
            "output_config": {"effort": cfg["effort"]},
            "messages": [{"role": "user", "content": content}],
        },
        tool_name=tool["name"],
        ledger=ledger or Ledger(),
        model_client=model_client,
        ip=ip,
        record=record,
        now=now,
    )
    raw, mode = result.raw, "live"
    if raw is None:
        rec = replay.find(k)
        raw, mode = (rec["raw"], "replay") if rec else (None, "unavailable")
    if raw is None:
        return Reading(mode, result.reason, [], [], result.usd)
    claims, dropped = claims_from_raw(raw, text, imgs)
    return Reading(mode, result.reason, claims, dropped, result.usd)


@dataclass(frozen=True)
class UsageReading:
    source: str  # rules | live | replay
    reason: str | None
    claims: list[Claim]
    usd: float = 0.0


def _usage_by_rules(text: str) -> dict[str, Any]:
    cfg = config.llm()["usage_parser"]
    low = _squash(text)
    out: dict[str, Any] = {}
    aliases = config.load("loads")["aliases"]
    for alias in sorted(aliases, key=len, reverse=True):
        if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", low):
            out["load"] = aliases[alias]
            break
    hours = "|".join(re.escape(w) for w in cfg["hour_words"])
    m = re.search(rf"(\d+(?:[.,]\d+)?)\s*(?:{hours})(?!\w)", low)
    if m:
        out["hours"] = float(m.group(1).replace(",", "."))
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:w|watt|watts)(?!\w)", low)
    if m:
        out["load_w"] = float(m.group(1).replace(",", "."))
    days = "|".join(re.escape(w) for w in cfg["day_count_words"])
    m = re.search(rf"(\d+(?:[.,]\d+)?)\s*(?:{days})(?!\w)", low)
    if m:
        out["days"] = float(m.group(1).replace(",", "."))
        low = low[: m.start()] + " " + low[m.end() :]  # '2 days' is a count, not the period 'day'
    for period in ("night", "day"):
        if any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", low) for w in cfg[f"{period}_words"]):
            out["period"] = period
            break
    return out


def _usage_claims(values: dict[str, Any], text: str) -> list[Claim]:
    cat = inputs.catalogue()["usage"]
    out = []
    for field in cat:
        if values.get(field) is None:
            continue
        try:
            value = inputs.clean("usage", field, values[field])
        except inputs.InputError:
            continue
        if cat[field]["kind"] == "text" and value not in cat[field].get("options", []):
            continue
        quote = text.strip()[: config.llm()["reader"]["max_quote_chars"]]
        out.append(
            Claim(
                id=f"usage.{field}",
                component="usage",
                field=field,
                value=value,
                unit=cat[field]["unit"],
                provenance=Provenance(kind="quote", quote=quote) if quote else Provenance(kind="user"),
            )
        )
    return out


def parse_usage(
    text: str,
    *,
    ip: str | None = None,
    ledger: Ledger | None = None,
    model_client: Any = _DEFAULT,
    record: bool = False,
    now: float | None = None,
) -> UsageReading:
    """'Runs a 1 HP aircond 8 hours at night' -> usage claims. Fixed word lists first; the model only
    when they find no load or no hours."""
    found = _usage_by_rules(text)
    if ("load" in found or "load_w" in found) and ("hours" in found or "days" in found):
        return UsageReading("rules", None, _usage_claims(found, text))
    cfg, ucfg = config.llm(), config.llm()["usage_parser"]
    loads = list(config.load("loads")["loads"])
    tool = {
        "name": ucfg["tool_name"],
        "description": "Record the load, its watts, the hours or days, and day or night the sentence states.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["load", "load_w", "hours", "days", "period"],
            "properties": {
                "load": {"anyOf": [{"type": "string", "enum": loads}, {"type": "null"}]},
                "load_w": {"type": ["number", "null"]},
                "hours": {"type": ["number", "null"]},
                "days": {"type": ["number", "null"]},
                "period": {"anyOf": [{"type": "string", "enum": ["day", "night"]}, {"type": "null"}]},
            },
        },
    }
    k = replay.key("usage", text)
    result = guarded_call(
        purpose="usage",
        key=k,
        request={"text": text},
        kwargs={
            "model": cfg["model"],
            "max_tokens": ucfg["max_tokens"],
            "system": ucfg["system"],
            "tools": [tool],
            "tool_choice": {"type": "tool", "name": tool["name"]},
            "output_config": {"effort": cfg["effort"]},
            "messages": [{"role": "user", "content": f"{config.llm()['reader']['user_intro']}\n\n{text}"}],
        },
        tool_name=tool["name"],
        ledger=ledger or Ledger(),
        model_client=model_client,
        ip=ip,
        record=record,
        now=now,
    )
    raw, source = result.raw, "live"
    if raw is None:
        rec = replay.find(k)
        raw, source = (rec["raw"], "replay") if rec else ({}, "rules")
    merged = {**{f: v for f, v in raw.items() if v is not None}, **found}
    return UsageReading(source, result.reason, _usage_claims(merged, text), result.usd)


def _findings_brief(findings: list[Finding], loc: str) -> list[dict[str, Any]]:
    return [
        {
            "rule_id": f.rule_id,
            "status": f.status.value,
            "claim": f.claim,
            "message": locale.text(loc, f.message_key),
            "inputs": [{"name": i.name, "value": i.value, "unit": i.unit} for i in f.inputs_used],
            "limit": f.bound.model_dump(exclude={"source_url"}) if f.bound else None,
            "margin": f.margin,
            "working": f.substitution,
        }
        for f in findings
    ]


def explain(
    findings: list[Finding],
    loc: str,
    *,
    ledger: Ledger | None = None,
    model_client: Any = _DEFAULT,
    record: bool = False,
    now: float | None = None,
) -> explain_mod.Explanation:
    """Short plain-words explanation (PRD K3 c). It never decides: it must pass the K4 number check,
    otherwise the fixed sentences from config/i18n are used."""
    cfg, ecfg = config.llm(), config.llm()["explainer"]
    if not findings:
        return explain_mod.template(findings, loc)
    brief = json.dumps(_findings_brief(findings, loc), ensure_ascii=False, sort_keys=True)
    language = cfg["languages"].get(loc, cfg["languages"]["en"])
    tool = {
        "name": ecfg["tool_name"],
        "description": "Write the explanation, one short sentence per rule.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["sentences"],
            "properties": {
                "sentences": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["rule_id", "text"],
                        "properties": {"rule_id": {"type": "string"}, "text": {"type": "string"}},
                    },
                }
            },
        },
    }
    k = replay.key("explain", brief, extra=loc)
    result = guarded_call(
        purpose="explain",
        key=k,
        request={"findings": json.loads(brief), "locale": loc},
        kwargs={
            "model": cfg["model"],
            "max_tokens": ecfg["max_tokens"],
            "system": ecfg["system"].format(language=language),
            "tools": [tool],
            "tool_choice": {"type": "tool", "name": tool["name"]},
            "output_config": {"effort": cfg["effort"]},
            "messages": [{"role": "user", "content": f"Findings JSON:\n{brief}"}],
        },
        tool_name=tool["name"],
        ledger=ledger or Ledger(),
        model_client=model_client,
        record=record,
        now=now,
    )
    raw = result.raw
    if raw is None:
        rec = replay.find(k)
        raw = rec["raw"] if rec else None
    if raw is None:
        return explain_mod.template(findings, loc)
    sentences = [
        explain_mod.Sentence(str(s.get("rule_id", "")), str(s.get("text", "")).strip())
        for s in raw.get("sentences") or []
    ]
    return explain_mod.choose(sentences, findings, loc, ecfg["max_sentences"])


if __name__ == "__main__":  # pragma: no cover - manual smoke check
    print(f"ping cost USD {ping():.6f}")
