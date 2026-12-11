# 0010: Sunlight by location, the town list, and questions to the seller

Status: accepted (v0.3.0)

## Context

The usage checks (KT-01, KT-03) need the sun hours where the panels will sit, and the cold-voltage check
(CC-02) needs the coldest morning. Listings almost never state either. The plan names two free public
sources (PRD K11), a short town list with no outside geocoder (K12), and draft questions for values the
listing leaves out (scope item 8).

## Decision

- `POST /api/check/kit` takes an optional `site`: `{"place": <GeoNames id>}` from `config/places.json`, or
  `{"lat", "lon"}`. Anything else is refused with `bad_site` (422) in the reader's language.
- PVGIS 5.3 (`MRcalc`, every year it holds) is the main source. Peak sun hours = average daily
  irradiation in kWh/m2 on the optimally tilted plane; the verdict uses the yearly average, the reading
  kindest to the seller, and the worst month is shown beside it.
- NASA POWER climatology is the cross-check. Both sources' flat-ground yearly averages and their
  difference are returned and shown. NASA's coldest monthly `T2M_MIN` fills `min_ambient_c`.
- If PVGIS fails, NASA's flat-ground value is used (lower, so not overstated). If both fail, nothing is
  filled and the yield checks say Unverifiable, with a banner. Nothing is guessed.
- Answers are cached in SQLite under `state/` per 0.1 degree cell for 30 days. A stale answer is used
  when a source is down. Source URLs, grid, cache length and timeout live in `config/sunlight.json`.
- Values the person typed always win; filled values are reported in `sun.filled` and drop out again
  when the person picks another place.
- `config/places.json` holds 62 towns from GeoNames `cities15000` (CC BY 4.0, credited in the footer),
  rebuilt by `scripts/places.py`: by population within each country, at least `build.min_km` apart.
- Findings that stopped for a missing value (`missing-input`) become draft questions in English, Malay
  and Indonesian from `config/seller_questions.json`. Sun hours and temperature are never asked of the
  seller. Nyata never sends anything; the person copies the text.

## Consequences

- Tests never reach the network: a test-wide stub makes both sources fail, and tests that need sunlight
  pass answers recorded from the real APIs (`tests/fixtures/sun/`).
- Share links store the filled sun hours as plain values, so a shared check opens the same without a
  second lookup.
- The worst month is shown, not judged. A promise that only holds on the yearly average still reads as
  Possible; the chart makes the weak months visible.
