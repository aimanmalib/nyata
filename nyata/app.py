"""HTTP entry point. Pages, API and MCP routes are added slice by slice."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from nyata import __version__, config

HERE = Path(__file__).resolve().parent

app = FastAPI(title="Nyata", version=__version__, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")


def pick_locale(request: Request) -> str:
    """?lang= wins, then the first supported Accept-Language tag, then the site default."""
    site = config.site()
    supported = site["locales"]
    asked = request.query_params.get("lang", "")
    if asked in supported:
        return asked
    for part in request.headers.get("accept-language", "").split(","):
        tag = part.split(";")[0].strip().lower()[:2]
        if tag in supported:
            return tag
    return site["default_locale"]


def page_headers() -> dict[str, str]:
    headers = {"Cache-Control": "no-cache, no-transform"}
    if config.site().get("noindex"):
        headers["X-Robots-Tag"] = "noindex"
    return headers


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "name": config.site()["name"], "version": __version__}


@app.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    locale = pick_locale(request)
    context = {"site": config.site(), "t": config.messages(locale), "locale": locale, "version": __version__}
    return templates.TemplateResponse(request, "home.html", context, headers=page_headers())
