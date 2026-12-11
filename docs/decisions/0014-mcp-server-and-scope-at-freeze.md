# 0014 · MCP server at `/mcp`, and scope at the freeze

Status: accepted (P6c)

## Context

PRD K13 and H7 ask for the same checks as an MCP server (Streamable HTTP) with three deterministic tools, a
plain MCP client that calls them, and one recorded agent run. Gate G2 also asks that H1–H8 are measured in
`docs/TEST-RESULTS.md` and that whatever falls out of scope is written down before the breadth freeze.

## Decision

- **One check core.** `nyata.api.evaluate(kind, body, locale)` parses the values, fills sun hours from a site when
  one is given, runs the rules and drafts seller questions. The HTTP routes and the MCP tools both call it, so a
  tool answer equals the API answer for the same input (a test compares them).
- **Server.** The official `mcp` Python SDK (`MCPServer`), mounted last in the FastAPI app so it answers only its
  own path. Stateless Streamable HTTP with JSON responses: there is nothing to remember between calls, and a
  restart drops no session. Tools are marked read-only and idempotent. Each app start builds a fresh session
  manager, because one can only run once.
- **Config, not code.** `config/mcp.json` holds the path, the allowed hosts and origins (DNS-rebinding protection
  stays on), the server instructions and each tool's title, description and components. The field list each tool
  shows a calling agent is built from `config/fields.json` at start, with units and the allowed words for text
  fields.
- **Limits.** `/mcp` is already in `config/api.json` `rate_limit.path_prefixes`: 30 calls a minute per visitor,
  shared with the HTTP API. Errors come back as MCP tool errors worded from `config/i18n` in the asked language.
- **Example agent.** `examples/agent.py` is a plain MCP client with no model, so the run repeats exactly. It calls
  `check_kit` on three recreated listings (`examples/candidates.json`) and drops any listing with an Impossible,
  Inconsistent or Unsupported finding. `--record docs/mcp-run.md` writes the run; `make bench` links it under H7.
- **H5 in the results file.** The browser timings measured on the public URL at v0.1.0 and v0.2.0 are kept in
  `bench/live_checks.json`, and `make bench` copies them into `docs/TEST-RESULTS.md`, so every H1–H8 number sits
  in one generated file.

## Scope at the freeze

- **H1 rule count.** PRD §5 lists 17 rules (PV-01..04, BT-01..04, IN-01..02, CC-01..02, KT-01..05). All 17 are
  implemented and tested. The target of 20 is higher than the list it counts, so no rules were invented to reach
  it; the results file reports 17. The test target (≥ 150) is met.
- **H10 (adversarial round)** is decided in its own slice (P6d) and is the first item in the PRD §7 cut order.
- **Field set** (`bench/field/`) needs listings collected by hand by the owner; none have arrived, so it is not built.
- **Directory listings** of the MCP server (PRD S5) wait for the owner's word and are not part of the entry.

## Rollback

Remove the `app.mount` line in `nyata/app.py`; the HTTP API is unchanged by the server, so nothing else depends on it.
