"""Sun hours and the coldest morning for a location (PRD K11): PVGIS first, NASA POWER as the cross-check.

Peak sun hours = average daily irradiation on the panel plane in kWh/m2 (1 kWh/m2 = one hour at the STC
1000 W/m2). The verdict uses the yearly average on the optimally tilted plane, the reading kindest to the
seller; the worst month is reported beside it. If PVGIS fails, NASA's horizontal value stands in (lower,
so still not overstated against the buyer). If both fail the sun hours stay unknown: the rules then say
Unverifiable rather than guess. Sources, grid and cache length live in config/sunlight.json.
"""

from __future__ import annotations

import calendar
import json
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from typing import Any

import httpx

from nyata import config

Fetch = Callable[[str, dict[str, Any]], dict[str, Any]]
MONTHS = [m.upper() for m in calendar.month_abbr[1:]]
DAYS = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


class SunError(ValueError):
    """A source answered with something this module cannot read."""


def settings() -> dict[str, Any]:
    return config.load("sunlight")


def fetch_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    with httpx.Client(timeout=settings()["timeout_s"]) as client:
        resp = client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()


def grid(lat: float, lon: float) -> tuple[float, float]:
    step = settings()["grid_deg"]
    return round(round(lat / step) * step, 4), round(round(lon / step) * step, 4)


def _pvgis(body: dict[str, Any]) -> dict[str, Any]:
    cfg = settings()["pvgis"]
    sums: dict[int, list[float]] = {}
    flat: dict[int, list[float]] = {}
    try:
        for row in body["outputs"]["monthly"]:
            sums.setdefault(int(row["month"]), []).append(float(row[cfg["tilted"]]))
            flat.setdefault(int(row["month"]), []).append(float(row[cfg["horizontal"]]))
        db = body["inputs"]["meteo_data"]["radiation_db"]
    except (KeyError, TypeError, ValueError) as exc:
        raise SunError("pvgis") from exc
    if sorted(sums) != list(range(1, 13)):
        raise SunError("pvgis months")
    tilted = [sum(v) / len(v) / DAYS[m - 1] for m, v in sorted(sums.items())]
    horiz = [sum(v) / len(v) / DAYS[m - 1] for m, v in sorted(flat.items())]
    return {"monthly": tilted, "monthly_horizontal": horiz, "database": db}


def _nasa(body: dict[str, Any]) -> dict[str, Any]:
    cfg = settings()["nasa"]
    try:
        par = body["properties"]["parameter"]
        horiz = [float(par[cfg["horizontal"]][m]) for m in MONTHS]
        temps = [float(par[cfg["min_temp"]][m]) for m in MONTHS]
    except (KeyError, TypeError, ValueError) as exc:
        raise SunError("nasa") from exc
    fill = cfg["fill_value"]
    if any(v == fill or v < 0 for v in horiz):
        raise SunError("nasa fill value")
    temps_ok = [t for t in temps if t != fill]
    return {"monthly_horizontal": horiz, "min_temp_c": min(temps_ok) if temps_ok else None}


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(config.state_dir() / settings()["db_file"])
    conn.execute(
        "CREATE TABLE IF NOT EXISTS sun (key TEXT PRIMARY KEY, body TEXT NOT NULL, fetched REAL NOT NULL)"
    )
    return conn


def _cached(source: str, lat: float, lon: float, fetch: Fetch, parse: Callable) -> dict[str, Any] | None:
    key = f"{source}:{lat:.4f},{lon:.4f}"
    max_age = settings()["cache_days"] * 86400
    with closing(_db()) as conn:
        row = conn.execute("SELECT body, fetched FROM sun WHERE key = ?", (key,)).fetchone()
        if row and time.time() - row[1] < max_age:
            return json.loads(row[0])
        cfg = settings()[source]
        try:
            out = parse(
                fetch(
                    cfg["url"],
                    {
                        "lat" if source == "pvgis" else "latitude": lat,
                        "lon" if source == "pvgis" else "longitude": lon,
                        **cfg["params"],
                    },
                )
            )
        except (httpx.HTTPError, SunError, ValueError):
            return json.loads(row[0]) if row else None  # a stale answer beats none
        out["fetched"] = time.strftime("%Y-%m-%d", time.gmtime())
        conn.execute("INSERT OR REPLACE INTO sun VALUES (?, ?, ?)", (key, json.dumps(out), time.time()))
        conn.commit()
        return out


def _avg(monthly: list[float]) -> float:
    return sum(v * d for v, d in zip(monthly, DAYS, strict=True)) / sum(DAYS)


def _source(name: str) -> dict[str, str]:
    cfg = settings()[name]
    return {"name": cfg["name"], "owner": cfg["owner"], "url": cfg["about_url"]}


def lookup(lat: float, lon: float, fetch: Fetch | None = None) -> dict[str, Any]:
    """Sun hours for one location. 'peak_sun_hours' is None when neither source answered."""
    fetch = fetch or fetch_json
    glat, glon = grid(lat, lon)
    pv = _cached("pvgis", glat, glon, fetch, _pvgis)
    na = _cached("nasa", glat, glon, fetch, _nasa)
    out: dict[str, Any] = {
        "lat": glat,
        "lon": glon,
        "peak_sun_hours": None,
        "worst_month": None,
        "min_ambient_c": None,
        "plane": None,
        "source": None,
        "cross_check": None,
    }
    if pv:
        monthly, out["plane"], out["source"] = (
            pv["monthly"],
            "optimal_tilt",
            {**_source("pvgis"), "database": pv["database"]},
        )
    elif na:
        monthly, out["plane"], out["source"] = na["monthly_horizontal"], "horizontal", _source("nasa")
    else:
        return out
    out["peak_sun_hours"] = round(_avg(monthly), 2)
    out["monthly"] = [round(v, 2) for v in monthly]
    worst = min(range(12), key=lambda i: monthly[i])
    out["worst_month"] = {"month": worst + 1, "peak_sun_hours": round(monthly[worst], 2)}
    if na:
        out["min_ambient_c"] = na["min_temp_c"]
    if pv and na:
        a, b = _avg(pv["monthly_horizontal"]), _avg(na["monthly_horizontal"])
        out["cross_check"] = {
            **_source("nasa"),
            "pvgis_horizontal": round(a, 2),
            "nasa_horizontal": round(b, 2),
            "difference_pct": round((b - a) / a * 100, 1),
        }
    return out


def places() -> list[dict[str, Any]]:
    return config.load("places")["places"]


def resolve(site: Any) -> tuple[float, float, dict[str, Any] | None]:
    """A request's 'site' ({'place': GeoNames id} or {'lat', 'lon'}) as (lat, lon, place or None)."""
    if not isinstance(site, dict):
        raise SunError("bad_site")
    if "place" in site:
        match = [p for p in places() if p["id"] == site["place"]]
        if not match:
            raise SunError("bad_site")
        return match[0]["lat"], match[0]["lon"], match[0]
    lat, lon = site.get("lat"), site.get("lon")
    cfg = settings()
    for v, (lo, hi) in ((lat, cfg["lat_range"]), (lon, cfg["lon_range"])):
        if isinstance(v, bool) or not isinstance(v, int | float) or not lo <= v <= hi:
            raise SunError("bad_site")
    return float(lat), float(lon), None


FILLS = (("peak_sun_hours", "peak_sun_hours"), ("min_ambient_c", "min_ambient_c"))


def apply(site: Any, values: dict[str, dict[str, Any]], fetch: Fetch | None = None) -> dict[str, Any]:
    """Look the site up and fill the kit's sun hours and coldest morning where the person gave none.

    Values the person typed always win. Returns the sun block the page and API show beside the verdict."""
    lat, lon, place = resolve(site)
    sun = lookup(lat, lon, fetch)
    filled = []
    for field, key in FILLS:
        if sun[key] is not None and field not in values.get("kit", {}):
            values.setdefault("kit", {})[field] = sun[key]
            filled.append(f"kit.{field}")
    return {**sun, "place": place, "filled": filled}


def assumptions(sun: dict[str, Any]) -> dict[str, str]:
    """Claim id -> note for every value `apply` filled, so the engine sees it as an assumption."""
    src = (sun.get("source") or {}).get("name", "")
    note = settings()["assumption_note"]
    return {cid: note.format(source=src) for cid in sun.get("filled", [])}
