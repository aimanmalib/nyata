"""Rebuild config/places.json from a GeoNames cities15000.txt dump.

Usage: python3 scripts/places.py <path to cities15000.txt> <accessed YYYY-MM-DD>

The countries and how many towns each gets live in config/places.json under "build"; this script keeps
them and replaces "places". Towns are picked by population within each country, skipping any town closer
than build.min_km to one already picked, so the list spreads over the map
instead of one city's suburbs. Source: GeoNames
(https://download.geonames.org/export/dump/), CC BY 4.0.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

PLACES = Path(__file__).resolve().parent.parent / "config" / "places.json"


def _km(a: dict, b: dict) -> float:
    la1, la2 = math.radians(a["lat"]), math.radians(b["lat"])
    dlo = math.radians(b["lon"] - a["lon"])
    c = math.sin(la1) * math.sin(la2) + math.cos(la1) * math.cos(la2) * math.cos(dlo)
    return 6371.0 * math.acos(max(-1.0, min(1.0, c)))


def main(dump: str, accessed: str) -> None:
    doc = json.loads(PLACES.read_text(encoding="utf-8"))
    quota: dict[str, int] = doc["build"]["quota"]
    rows: dict[str, list[tuple[int, dict]]] = {c: [] for c in quota}
    for line in Path(dump).read_text(encoding="utf-8").splitlines():
        f = line.split("\t")
        if f[8] not in quota or not f[7].startswith("PPL"):
            continue
        place = {
            "id": int(f[0]),
            "name": f[2],
            "country": f[8],
            "lat": round(float(f[4]), 2),
            "lon": round(float(f[5]), 2),
        }
        rows[f[8]].append((int(f[14] or 0), place))
    picked = []
    for country, n in quota.items():
        best: list[dict] = []
        for _, place in sorted(rows[country], key=lambda r: (-r[0], r[1]["name"])):
            if len(best) < n and all(_km(place, q) >= doc["build"]["min_km"] for q in best):
                best.append(place)
        picked += sorted(best, key=lambda p: p["name"])
    doc["places"] = picked
    doc["attribution"]["accessed"] = accessed
    PLACES.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(picked)} places written to {PLACES}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
