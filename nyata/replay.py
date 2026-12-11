"""Recorded model runs, played back when the live model is not available (PRD K10).

A recording is one real call: what was asked (listing text and image hashes, never the images), the model's
raw tool input and the usage. Files live in the folder named by config/llm.json `replay_dir`, one JSON per
key. The same files are the fixtures the tests read, so CI never calls the model.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any

from nyata import config


def directory() -> Path:
    return config.ROOT / config.llm()["replay_dir"]


def normalise_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def key(kind: str, text: str, image_sha256: list[str] | None = None, extra: str = "") -> str:
    """Stable key for one request: kind + whitespace-normalised text + image hashes in order."""
    payload = json.dumps(
        [kind, normalise_text(text), list(image_sha256 or []), extra], ensure_ascii=False, sort_keys=True
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def find(k: str, folder: Path | None = None) -> dict[str, Any] | None:
    path = (folder or directory()) / f"{k}.json"
    if not path.is_file():
        return None
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def save(
    k: str,
    *,
    kind: str,
    model: str,
    request: dict[str, Any],
    raw: Any,
    usage: dict[str, int],
    folder: Path | None = None,
) -> Path:
    folder = folder or directory()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{k}.json"
    body = {
        "id": k,
        "kind": kind,
        "model": model,
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "request": request,
        "raw": raw,
        "usage": usage,
    }
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def all_recordings(kind: str | None = None, folder: Path | None = None) -> list[dict[str, Any]]:
    folder = folder or directory()
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob("*.json")):
        rec = json.loads(path.read_text(encoding="utf-8"))
        if kind is None or rec.get("kind") == kind:
            out.append(rec)
    return out
