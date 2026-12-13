"""HTTP entry point: pages, the HTTP API, the listing reader and the MCP server."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from nyata import __version__, config, mcp_server, netguard, pages, reading, wellknown
from nyata.api import router as api_router
from nyata.locale import pick_locale, text

HERE = Path(__file__).resolve().parent

app = FastAPI(
    title="Nyata", version=__version__, docs_url=None, redoc_url=None, lifespan=mcp_server.endpoint.lifespan
)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
pages.templates = Jinja2Templates(directory=HERE / "templates")
app.include_router(api_router)
app.include_router(reading.router)
app.include_router(pages.router)
app.include_router(wellknown.router)
limiter = netguard.from_config()


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    """30 requests a minute per visitor on the API and MCP routes (PRD K13, K14); pages are not limited."""
    if netguard.limited_path(request.url.path):
        wait = limiter.hit(netguard.client_ip(request))
        if wait:
            locale = pick_locale(request)
            seconds = max(1, round(wait))
            body = {
                "error": "rate_limited",
                "message": text(locale, "api.errors.rate_limited"),
                "retry_after_s": seconds,
            }
            return JSONResponse(body, status_code=429, headers={"Retry-After": str(seconds)})
    return await call_next(request)


@app.api_route("/healthz", methods=["GET", "HEAD"])
def healthz() -> dict[str, str]:
    return {"status": "ok", "name": config.site()["name"], "version": __version__}


_deck = config.site()["deck"]


@app.get(_deck["route"], include_in_schema=False)
def deck_pdf() -> FileResponse:
    """The slide deck, byte for byte the file in the repo (docs/deck.pdf)."""
    path = config.ROOT / _deck["file"]
    if not path.is_file():
        return JSONResponse({"error": "not_found"}, status_code=404)
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=path.name,
        content_disposition_type="inline",
        # Edge caches must ask again: a re-rendered deck reaches judges at once (CHANGELOG 1.2.5).
        headers={"Cache-Control": _deck["cache_control"]},
    )


_robots = config.site()["robots"]


@app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
def robots_txt() -> PlainTextResponse:
    """Crawler rules from config/site.json: pages open to search and preview bots, machine routes closed."""
    return PlainTextResponse(
        "\n".join(_robots["lines"]) + "\n", headers={"Cache-Control": "public, max-age=3600"}
    )


@app.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
def favicon() -> FileResponse:
    """Browsers and preview bots ask the site root for this file whatever the page links."""
    return FileResponse(HERE / "static" / "favicon.ico", media_type="image/x-icon")


# Last: the MCP app answers only its own path (config/mcp.json); everything else falls through to 404 there.
app.mount("/", mcp_server.endpoint)
