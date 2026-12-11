# 0006: HTTP API, share links and the rate limit

- Status: accepted
- Date: 2026-12-11

## Context

The page, the MCP tools and other programs all need the same deterministic checks. A check has to be shareable
without keeping anything a person pasted, and the public routes need a rate limit that a caller cannot dodge by
writing a header.

## Decision

1. **Routes.** `POST /api/check/panel` (panel values), `POST /api/check/battery` (battery values plus the inverter
   it feeds), `POST /api/check/kit` (every component, or the reader's `claims` list). The body is
   `{component: {field: value}}`; the fields a component accepts, their unit and kind (`number` above zero,
   `signed`, or `text`) come from `config/fields.json`. A test fails if a rule reads a field that is not listed.
   Values the user types win over values from the reader. The answer carries the cleaned input, a count per
   status and every finding with its status label and message in the asked language (`?lang=` or
   `Accept-Language`). Errors are `{error, message, ...details}` with the message in the same language.
2. **Share links.** `POST /api/share` stores the cleaned values only (no listing text, quotes, images or
   address) in SQLite under `state/`. The id is the first 12 base32 characters of the SHA-256 of the canonical
   JSON, so the same check always gets the same link and ids cannot be walked. `GET /api/share/{id}` runs the
   rules again on the stored values, so a link always shows today's rules and limits.
3. **Client address.** The app sits behind Traefik on a private Docker network, which sits behind Cloudflare.
   `cf-connecting-ip` is believed only when the hop Traefik saw (the last `X-Forwarded-For` entry, read only
   when the direct peer is a private proxy address) is inside Cloudflare's published ranges. Ranges, with their
   source and access date, live in `config/api.json`.
4. **Rate limit.** 30 requests per 60 s per address on `/api/` and `/mcp` (PRD K13), as an in-memory sliding
   window in the single app process; 429 with `Retry-After`. Pages and `/healthz` are not limited. The tracked
   address table is bounded and drops the oldest entry first.

## Consequences

- One worker process. Running several workers would need a shared store for the limit; not needed at demo scale.
- Cloudflare ranges change rarely; the list is refreshed from the source URL when it does.
- Undo: revert the commits that add `nyata/api.py`, `nyata/inputs.py`, `nyata/netguard.py`, `nyata/shares.py`.
