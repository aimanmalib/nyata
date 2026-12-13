"""HTML pages: the home page with example listings, manual form and verdict card; shared checks at /s/<id>.

Pages hold no physics. The browser posts to the same /api/check routes the MCP tools and scripts use.
"""

from __future__ import annotations

import json
import re
from functools import cache
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape

from nyata import __version__, config, shares
from nyata.inputs import catalogue
from nyata.locale import pick_locale
from nyata.schema import SeededListing

router = APIRouter()
templates: Jinja2Templates | None = None


def page_headers() -> dict[str, str]:
    headers = {"Cache-Control": "no-cache, no-transform"}
    if config.site().get("noindex"):
        headers["X-Robots-Tag"] = "noindex"
    return headers


def marked(text: str, quotes: list[str]) -> Markup:
    """Listing text with every quoted value wrapped in <mark>, longest quote first, escaped throughout."""
    wanted = sorted({q for q in quotes if q and q in text}, key=len, reverse=True)
    if not wanted:
        return escape(text)
    pattern = re.compile("|".join(re.escape(q) for q in wanted))
    out, last = [], 0
    for m in pattern.finditer(text):
        out.append(str(escape(text[last : m.start()])))
        out.append(f"<mark>{escape(m.group(0))}</mark>")
        last = m.end()
    out.append(str(escape(text[last:])))
    return Markup("".join(out))


@cache
def examples() -> list[dict[str, Any]]:
    """The recreated listings named in config/site.json, with their claims as API values."""
    spec = config.site()["examples"]
    folder = config.ROOT / spec["dir"]
    pictures = config.ROOT / "nyata" / "static" / spec.get("image_dir", "")
    out = []
    for sid in spec["ids"]:
        listing = SeededListing.model_validate_json((folder / f"{sid}.json").read_text(encoding="utf-8"))
        quotes = [c.provenance.quote or "" for c in listing.claims if c.provenance.kind == "quote"]
        claims = [c.model_dump(mode="json") for c in listing.claims]
        out.append(
            {
                "id": listing.id,
                "language": listing.language,
                "brand": listing.brand,
                "title": listing.title,
                "text": marked(listing.text, quotes),
                "raw_text": listing.text,
                "image": f"{spec['image_dir']}/{sid}.png" if (pictures / f"{sid}.png").is_file() else None,
                "claims_json": json.dumps({"claims": claims}, ensure_ascii=False),
            }
        )
    return out


def form_fields() -> list[dict[str, Any]]:
    """Components and their fields for the manual form, in config order."""
    return [
        {"component": comp, "fields": [{"name": n, **spec} for n, spec in fields.items()]}
        for comp, fields in catalogue().items()
    ]


CLIENT_KEYS = ("home", "status", "share", "component", "field", "option", "read", "site", "ask")


def client_strings(t: dict[str, Any]) -> str:
    """The strings the page script needs, so no UI text is written in JavaScript."""
    return json.dumps({k: t[k] for k in CLIENT_KEYS}, ensure_ascii=False).replace("</", "<\\/")


def read_limits() -> dict[str, Any]:
    """Upload limits for the listing reader, from config/llm.json."""
    lim, chars = config.llm()["images"], config.llm()["reader"]["max_listing_chars"]
    mb = lim["max_bytes"] // (1024 * 1024)
    return {"max": lim["max_count"], "mb": mb, "accept": ",".join(lim["media_types"]), "chars": chars}


def place_groups(t: dict[str, Any]) -> list[dict[str, Any]]:
    """Towns for the location picker, grouped by country in the order config/places.json lists them."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for p in config.load("places")["places"]:
        groups.setdefault(p["country"], []).append(p)
    return [{"name": t["country"][c], "places": ps} for c, ps in groups.items()]


def lower_sections() -> dict[str, Any]:
    """Values for the sections under the tool: figures from `make bench`, agent snippets, links."""
    site, api = config.site(), config.load("api")
    agents = site["agents"]
    mcp_url = site["public_url"] + config.load("mcp")["path"]
    path = config.CONFIG_DIR / "measured.json"
    body = json.dumps(agents["curl_body"], separators=(",", ":"))
    return {
        "measured": config.load("measured") if path.is_file() else None,
        "mcp_url": mcp_url,
        "mcp_name": agents["mcp_name"],
        "curl": (
            f"curl -s -X POST {site['public_url']}{agents['curl_path']} \\\n"
            f"  -H 'content-type: application/json' \\\n  -d '{body}'"
        ),
        "rate": api["rate_limit"]["requests"],
        "links": site["links"],
    }


def render(request: Request, share_id: str | None = None, share_found: bool = False) -> HTMLResponse:
    assert templates is not None
    locale = pick_locale(request)
    t = config.messages(locale)
    context = {
        "site": config.site(),
        "t": t,
        "locale": locale,
        "version": __version__,
        "examples": examples(),
        "form": form_fields(),
        "strings": client_strings(t),
        "share_id": share_id,
        "share_found": share_found,
        "share_path": config.load("api")["share"]["path"],
        "read_limits": read_limits(),
        "place_groups": place_groups(t),
        "default_place": config.load("places")["default_place"],
        "places_credit_url": config.load("places")["attribution"]["url"],
        **lower_sections(),
    }
    status = 404 if share_id and not share_found else 200
    headers = page_headers()
    return templates.TemplateResponse(request, "home.html", context, status_code=status, headers=headers)


@router.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    return render(request)


@router.api_route("/s/{sid}", methods=["GET", "HEAD"], response_class=HTMLResponse)
def shared(sid: str, request: Request) -> HTMLResponse:
    """A shared check: the page loads its values from /api/share/<id> and runs them again."""
    return render(request, share_id=sid, share_found=shares.load(sid) is not None)
