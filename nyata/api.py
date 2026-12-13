"""HTTP API: /api/check/panel, /api/check/battery, /api/check/kit and share links.

Deterministic only: the same rules the page and the MCP tools use. No model call sits behind any route.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from nyata import __version__, config, engine, questions, shares, sunlight, sweep
from nyata.engine import COMPONENTS
from nyata.inputs import InputError, Values, parse, to_claims
from nyata.locale import lookup, pick_locale, text
from nyata.rules.battery import check_battery
from nyata.rules.common import Facts
from nyata.rules.panel import check_panel
from nyata.schema import Finding, Status

router = APIRouter(prefix="/api")


def _error(locale: str, status: int, key: str, **details: Any) -> JSONResponse:
    body = {"error": key, "message": text(locale, f"api.errors.{key}", **details), **details}
    return JSONResponse(body, status_code=status)


def render(findings: list[Finding], locale: str) -> list[dict[str, Any]]:
    out = []
    for f in findings:
        row = f.model_dump(mode="json")
        row["status_label"] = text(locale, f"status.{f.status.value}")
        row["message"] = text(locale, f.message_key)
        for i in row["inputs_used"]:  # a word unit ('day') reads in the card's language; symbols stay
            i["unit"] = lookup(config.messages(locale), f"unit.{i['unit']}") or i["unit"]
        out.append(row)
    return out


def summary(findings: list[Finding]) -> dict[str, int]:
    return {s.value: sum(1 for f in findings if f.status == s) for s in Status}


def result(values: Values, findings: list[Finding], locale: str, **extra: Any) -> dict[str, Any]:
    return {
        "version": __version__,
        "locale": locale,
        "input": values,
        "summary": summary(findings),
        "findings": render(findings, locale),
        **extra,
    }


async def _body(request: Request, locale: str) -> Any:
    limit = config.load("api")["request"]["max_body_bytes"]
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise InputError("too_large", max=limit)
    raw = await request.body()
    if len(raw) > limit:
        raise InputError("too_large", max=limit)
    try:
        return json.loads(raw or b"{}")
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InputError("bad_json") from exc


def _facts(values: Values, component: str) -> Facts:
    return Facts.from_claims(to_claims(values), component)


def _panel(values: Values, assumed: dict[str, str] | None = None) -> list[Finding]:
    return check_panel(_facts(values, "panel"))


def _battery(values: Values, assumed: dict[str, str] | None = None) -> list[Finding]:
    return check_battery(_facts(values, "battery"), _facts(values, "inverter"))


def _kit(values: Values, assumed: dict[str, str] | None = None) -> list[Finding]:
    return engine.check_claims(to_claims(values, assumed))


CHECKS: dict[str, tuple[tuple[str, ...], Callable[[Values, dict[str, str] | None], list[Finding]]]] = {
    "panel": (("panel",), _panel),
    "battery": (("battery", "inverter"), _battery),
    "kit": (COMPONENTS, _kit),
}


async def evaluate(kind: str, body: Any, locale: str) -> dict[str, Any]:
    """One check on a parsed body: the shared core of the HTTP routes and the MCP tools.

    Raises InputError for bad values and sunlight.SunError for a site Nyata cannot place."""
    allowed, check = CHECKS[kind]
    site = body.pop("site", None) if kind == "kit" and isinstance(body, dict) else None
    values = parse(body, allowed)
    extra: dict[str, Any] = {}
    assumed: dict[str, str] = {}
    if site is not None:
        extra["sun"] = await run_in_threadpool(sunlight.apply, site, values)
        assumed = sunlight.assumptions(extra["sun"])
    findings = check(values, assumed)
    if kind == "kit":
        extra["questions"] = questions.draft(findings)
    return result(values, findings, locale, check=kind, **extra)


async def _run(request: Request, kind: str) -> JSONResponse:
    locale = pick_locale(request)
    try:
        return JSONResponse(await evaluate(kind, await _body(request, locale), locale))
    except InputError as exc:
        status = 413 if exc.key == "too_large" else 422
        return _error(locale, status, exc.key, **exc.details)
    except sunlight.SunError:
        return _error(locale, 422, "bad_site")


@router.post("/check/panel")
async def check_panel_route(request: Request) -> JSONResponse:
    return await _run(request, "panel")


@router.post("/check/battery")
async def check_battery_route(request: Request) -> JSONResponse:
    return await _run(request, "battery")


@router.post("/check/kit")
async def check_kit_route(request: Request) -> JSONResponse:
    return await _run(request, "kit")


@router.post("/sweep")
async def sweep_route(request: Request) -> JSONResponse:
    """The card slider: one rule re-run across a range of one input. Values arrive already filled."""
    locale = pick_locale(request)
    try:
        body = await _body(request, locale)
        ask = body.pop("sweep", None) if isinstance(body, dict) else None
        if not isinstance(ask, dict) or not all(isinstance(ask.get(k), str) for k in ("rule_id", "input")):
            raise InputError("bad_sweep")
        values = parse(body, COMPONENTS)
    except InputError as exc:
        return _error(locale, 413 if exc.key == "too_large" else 422, exc.key, **exc.details)
    try:
        out = await run_in_threadpool(
            sweep.run, values, _kit, ask["rule_id"], ask["input"], lambda f: render(f, locale)
        )
    except sweep.SweepError as exc:
        return _error(locale, 422, exc.key)
    out["unit"] = lookup(config.messages(locale), f"unit.{out['unit']}") or out["unit"]
    return JSONResponse(out)


@router.post("/share")
async def share_create(request: Request) -> JSONResponse:
    locale = pick_locale(request)
    try:
        values = parse(await _body(request, locale), COMPONENTS)
    except InputError as exc:
        return _error(locale, 413 if exc.key == "too_large" else 422, exc.key, **exc.details)
    if not values:
        return _error(locale, 422, "empty")
    sid = shares.save(values)
    path = config.load("api")["share"]["path"] + sid
    return JSONResponse({"id": sid, "path": path, "url": config.site()["public_url"] + path}, status_code=201)


@router.get("/share/{sid}")
def share_read(sid: str, request: Request) -> JSONResponse:
    locale = pick_locale(request)
    values = shares.load(sid)
    if values is None:
        return _error(locale, 404, "share_not_found")
    findings = _kit(values)
    return JSONResponse(
        result(values, findings, locale, check="kit", share_id=sid, questions=questions.draft(findings))
    )
