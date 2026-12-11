"""MCP server at /mcp: check_panel, check_battery and check_kit (PRD K13, H7).

The tools run the same engine as the HTTP API through api.evaluate; no model call sits behind them.
Tool names, wording and allowed hosts live in config/mcp.json; the fields each tool reads come from
config/fields.json, so the schema an agent sees always matches what the engine accepts.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from starlette.applications import Starlette

from nyata import __version__, api, config, sunlight
from nyata.inputs import InputError, catalogue
from nyata.locale import text

Values = dict[str, float | str]


def settings() -> dict[str, Any]:
    return config.load("mcp")


def _locale(asked: str) -> str:
    site = config.site()
    return asked if asked in site["locales"] else site["default_locale"]


def describe(name: str) -> str:
    """The tool description: the wording from config plus every field each component reads, with units."""
    spec = settings()["tools"][name]
    lines = [spec["description"], "", "Values by component (field [unit]):"]
    cat = catalogue()
    for component in spec["components"]:
        fields = ", ".join(_field(name, meta) for name, meta in cat[component].items())
        lines.append(f"- {component}: {fields}")
    lines.append(settings()["locale_note"])
    return "\n".join(lines)


def _field(name: str, meta: dict[str, Any]) -> str:
    if meta.get("options"):
        return f"{name} [one of: {' | '.join(meta['options'])}]"
    return f"{name} [{meta['unit'] or meta['kind']}]"


async def run_check(kind: str, body: dict[str, Any], locale: str) -> dict[str, Any]:
    """One tool call. Empty components are dropped; errors come back as tool errors in the asked language."""
    loc = _locale(locale)
    clean = {k: v for k, v in body.items() if v}
    try:
        return await api.evaluate(kind, clean, loc)
    except InputError as exc:
        raise ToolError(text(loc, f"api.errors.{exc.key}", **exc.details)) from exc
    except sunlight.SunError as exc:
        raise ToolError(text(loc, "api.errors.bad_site")) from exc


def build() -> MCPServer:
    cfg = settings()
    server = MCPServer(name=config.site()["name"], version=__version__, instructions=cfg["instructions"])
    hints = ToolAnnotations(
        readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
    )

    def register(name: str, fn: Any) -> None:
        spec = cfg["tools"][name]
        server.tool(name=name, title=spec["title"], description=describe(name), annotations=hints)(fn)

    async def check_panel(panel: Values, locale: str = "en") -> dict[str, Any]:
        return await run_check("panel", {"panel": panel}, locale)

    async def check_battery(
        battery: Values, inverter: Values | None = None, locale: str = "en"
    ) -> dict[str, Any]:
        return await run_check("battery", {"battery": battery, "inverter": inverter}, locale)

    async def check_kit(
        panel: Values | None = None,
        battery: Values | None = None,
        inverter: Values | None = None,
        controller: Values | None = None,
        kit: Values | None = None,
        usage: Values | None = None,
        site: dict[str, float | int | str] | None = None,
        locale: str = "en",
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "panel": panel,
            "battery": battery,
            "inverter": inverter,
            "controller": controller,
            "kit": kit,
            "usage": usage,
        }
        if site:
            body["site"] = site
        return await run_check("kit", body, locale)

    for name, fn in (
        ("check_panel", check_panel),
        ("check_battery", check_battery),
        ("check_kit", check_kit),
    ):
        register(name, fn)
    return server


server = build()


def http_app() -> Starlette:
    """The Streamable HTTP app; mount it last so it only answers its own path."""
    cfg = settings()
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=cfg["allowed_hosts"],
        allowed_origins=cfg["allowed_origins"],
    )
    return server.streamable_http_app(
        streamable_http_path=cfg["path"],
        stateless_http=cfg["stateless"],
        json_response=cfg["json_response"],
        transport_security=security,
    )


class Endpoint:
    """ASGI app mounted by nyata.app. A session manager runs once only, so each app start
    (each lifespan, including each test client) builds a fresh Streamable HTTP app."""

    def __init__(self) -> None:
        self.app = http_app()

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        await self.app(scope, receive, send)

    @contextlib.asynccontextmanager
    async def lifespan(self, _app: Any) -> AsyncIterator[None]:
        self.app = http_app()
        async with server.session_manager.run():
            yield


endpoint = Endpoint()
