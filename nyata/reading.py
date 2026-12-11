"""Listing reading over HTTP: POST /api/read streams a reading as server-sent events; POST /api/explain
words a verdict.

The model only reads (claims with evidence) and words (sentences that pass the K4 number check). The
verdict between the two comes from /api/check/kit, after the person confirms or edits what was read (K3, K5).
Uploaded images stay in memory for one reading and are never written anywhere (PRD §3.1 item 3).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException

from nyata import api, config, images, llm, netguard
from nyata.engine import COMPONENTS
from nyata.inputs import InputError, catalogue, parse
from nyata.locale import pick_locale, text

router = APIRouter(prefix="/api")


def _limits() -> dict[str, Any]:
    return config.load("api")["read"]


def sse(event: str, data: dict[str, Any]) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode()


def banner(locale: str, mode: str, reason: str | None) -> dict[str, str] | None:
    """The honest notice shown when the live model did not read the listing (PRD K10)."""
    if mode == "live" or reason is None:
        return None
    why = text(locale, f"read.reasons.{reason}")
    return {"kind": mode, "message": text(locale, f"read.banner.{mode}", why=why)}


def claim_rows(reading: llm.Reading, locale: str) -> list[dict[str, Any]]:
    cat = catalogue()
    out = []
    for c in reading.claims:
        row = c.model_dump(mode="json")
        row["label"] = text(locale, f"field.{c.component}.{c.field}")
        row["component_label"] = text(locale, f"component.{c.component}")
        row["kind"] = cat[c.component][c.field]["kind"]
        out.append(row)
    return out


async def _form(request: Request) -> tuple[str, list[bytes]]:
    lim = _limits()
    declared = request.headers.get("content-length", "")
    if not declared.isdigit():
        raise InputError("length_required")
    if int(declared) > lim["max_body_bytes"]:
        raise InputError("too_large", max=lim["max_body_bytes"])
    max_images = config.llm()["images"]["max_count"]
    try:
        form = await request.form(
            max_files=max_images + 1, max_fields=lim["max_fields"], max_part_size=lim["max_text_bytes"]
        )
    except MultiPartException as exc:
        raise InputError("bad_form") from exc
    listing = form.get("text")
    blobs = []
    for part in form.getlist("images"):
        if isinstance(part, UploadFile):
            data = await part.read()
            if data:
                blobs.append(data)
    if len(blobs) > max_images:
        raise InputError("too_many_images", max=max_images)
    return (listing if isinstance(listing, str) else "").strip(), blobs


async def _stream(listing: str, blobs: list[bytes], ip: str, locale: str) -> AsyncIterator[bytes]:
    yield sse("stage", {"stage": "reason", "state": "running"})
    reading = await asyncio.to_thread(llm.read_listing, listing, blobs, ip=ip)
    yield sse(
        "reading",
        {
            "mode": reading.mode,
            "reason": reading.reason,
            "banner": banner(locale, reading.mode, reading.reason),
            "claims": claim_rows(reading, locale),
            "dropped": len(reading.dropped),
            "images": len(blobs),
        },
    )
    yield sse("stage", {"stage": "reason", "state": "done" if reading.claims else "empty"})
    yield sse("done", {})


@router.post("/read")
async def read_route(request: Request):
    """Text and up to six images in; a stream of stage and reading events out."""
    locale = pick_locale(request)
    try:
        listing, blobs = await _form(request)
        imgs = images.load_all(blobs)  # type and size errors answer before the stream starts
    except InputError as exc:
        status = {"too_large": 413, "length_required": 411}.get(exc.key, 422)
        return api._error(locale, status, exc.key, **exc.details)
    except images.ImageError as exc:
        status = 413 if exc.key == "image_too_large" else 422
        return api._error(locale, status, exc.key, **exc.details)
    rcfg = config.llm()["reader"]
    if not listing and not imgs:
        return api._error(locale, 422, "empty_listing")
    if len(listing) > rcfg["max_listing_chars"]:
        return api._error(locale, 422, "listing_too_long", max=rcfg["max_listing_chars"])
    headers = {"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"}
    stream = _stream(listing, blobs, netguard.client_ip(request), locale)
    return StreamingResponse(stream, media_type="text/event-stream", headers=headers)


@router.post("/explain")
async def explain_route(request: Request) -> JSONResponse:
    """Confirmed values in; the rule findings and a short wording of them out. The wording never decides."""
    locale = pick_locale(request)
    try:
        values = parse(await api._body(request, locale), COMPONENTS)
    except InputError as exc:
        return api._error(locale, 413 if exc.key == "too_large" else 422, exc.key, **exc.details)
    findings = api._kit(values)
    words = await asyncio.to_thread(llm.explain, findings, locale)
    return JSONResponse(
        {
            "source": words.source,
            "sentences": [{"rule_id": s.rule_id, "text": s.text} for s in words.sentences],
        }
    )
