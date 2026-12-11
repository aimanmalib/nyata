"""Share links. A link stores the structured values of one check and nothing else: no listing text, no
images, no address. The id is a hash of the values, so the same check always gives the same link.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from datetime import UTC, datetime

from nyata import config
from nyata.inputs import Values


def _settings() -> dict:
    return config.load("api")["share"]


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(config.state_dir() / _settings()["db_file"])
    con.execute(
        "CREATE TABLE IF NOT EXISTS shares"
        " (id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL)"
    )
    return con


def canonical(values: Values) -> str:
    return json.dumps(values, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def share_id(payload: str) -> str:
    digest = hashlib.sha256(payload.encode()).digest()
    return base64.b32encode(digest).decode().lower()[: _settings()["id_chars"]]


def valid_id(text: str) -> bool:
    return re.fullmatch(rf"[a-z2-7]{{{_settings()['id_chars']}}}", text) is not None


def save(values: Values) -> str:
    payload = canonical(values)
    sid = share_id(payload)
    with closing(_db()) as con, con:
        con.execute(
            "INSERT OR IGNORE INTO shares (id, payload, created_at) VALUES (?, ?, ?)",
            (sid, payload, datetime.now(UTC).isoformat(timespec="seconds")),
        )
        stored = con.execute("SELECT payload FROM shares WHERE id = ?", (sid,)).fetchone()[0]
    if stored != payload:
        raise RuntimeError("share id collision")
    return sid


def load(sid: str) -> Values | None:
    if not valid_id(sid):
        return None
    with closing(_db()) as con:
        row = con.execute("SELECT payload FROM shares WHERE id = ?", (sid,)).fetchone()
    return None if row is None else json.loads(row[0])
