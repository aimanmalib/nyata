"""HTTP entry point. Pages, API and MCP routes are added slice by slice."""

from __future__ import annotations

from fastapi import FastAPI

from nyata import __version__, config

app = FastAPI(title="Nyata", version=__version__, docs_url=None, redoc_url=None)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "name": config.site()["name"], "version": __version__}
