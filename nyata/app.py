"""HTTP entry point. Pages, API and MCP routes are added slice by slice."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from nyata import __version__, config, netguard
from nyata.api import router as api_router
from nyata.locale import pick_locale, text

HERE = Path(__file__).resolve().parent

app = FastAPI(title="Nyata", version=__version__, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
app.include_router(api_router)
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
