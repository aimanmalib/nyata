"""The only module that talks to the language model.

The model reads; rules decide. This module owns the API key lookup, the spend ledger and the
budget guard (daily and total USD caps from config/llm.json). Listing extraction is added on top.
"""

from __future__ import annotations

import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from nyata import config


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

    def _db(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def record(self, purpose: str, model: str, usage: Usage, ts: float | None = None) -> float:
        usd = usage.cost_usd()
        with self._db() as db:
            db.execute(
                "INSERT INTO spend VALUES (?, ?, ?, ?, ?, ?)",
                (ts if ts is not None else time.time(), purpose, model, usage.input_tokens,
                 usage.output_tokens, usd),
            )
        return usd

    def spent(self, since: float = 0.0) -> float:
        with self._db() as db:
            row = db.execute("SELECT COALESCE(SUM(usd), 0) FROM spend WHERE ts >= ?", (since,))
            (total,) = row.fetchone()
        return float(total)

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


if __name__ == "__main__":  # pragma: no cover - manual smoke check
    print(f"ping cost USD {ping():.6f}")
