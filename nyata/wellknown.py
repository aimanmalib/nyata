"""Discovery files under /.well-known/ (ADR 0026).

- agent-card.json: an A2A 1.0.0 Agent Card built from config (site name, URL, MCP path, one skill per tool).
  Its one interface is the MCP server; no A2A endpoint is served, and the card says so.
- the verify file: one line read from a host folder outside git (config/site.json verify_file); missing = 404.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse, PlainTextResponse

from nyata import __version__, config

router = APIRouter()


def card_settings() -> dict[str, Any]:
    return config.load("agent_card")


def agent_card() -> dict[str, Any]:
    """The card, assembled from config each time so a config change needs no code change."""
    spec = card_settings()
    site = config.site()
    mcp = config.load("mcp")
    base = site["public_url"].rstrip("/")
    tags = spec["skill_tags"]
    return {
        "name": site["name"],
        "description": spec["description"],
        "supportedInterfaces": [{"url": base + mcp["path"], **spec["interface"]}],
        "version": __version__,
        "documentationUrl": site["links"]["github"] + spec["documentation_path"],
        "capabilities": dict(spec["capabilities"]),
        "defaultInputModes": list(spec["defaultInputModes"]),
        "defaultOutputModes": list(spec["defaultOutputModes"]),
        "skills": [
            {"id": tool, "name": t["title"], "description": t["description"], "tags": list(tags[tool])}
            for tool, t in mcp["tools"].items()
        ],
    }


def verify_path() -> Path:
    spec = config.site()["verify_file"]
    return Path(os.environ.get("NYATA_VERIFY_DIR") or spec["dir"]) / spec["file"]


def verify_line() -> str | None:
    """The first line of the host file, or None when the file is missing, empty or too large."""
    path = verify_path()
    try:
        if not path.is_file() or path.stat().st_size > config.site()["verify_file"]["max_bytes"]:
            return None
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    line = lines[0].strip() if lines else ""
    return line or None


@router.api_route(card_settings()["route"], methods=["GET", "HEAD"], include_in_schema=False)
def agent_card_json() -> JSONResponse:
    return JSONResponse(agent_card(), headers={"Cache-Control": card_settings()["cache_control"]})


@router.api_route(config.site()["verify_file"]["route"], methods=["GET", "HEAD"], include_in_schema=False)
def verify_txt() -> PlainTextResponse:
    line = verify_line()
    if line is None:
        return PlainTextResponse("not found\n", status_code=404, headers={"Cache-Control": "no-store"})
    return PlainTextResponse(line + "\n", headers={"Cache-Control": "no-store"})
