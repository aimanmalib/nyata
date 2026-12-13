# 0026 · An agent card under /.well-known/, and a host verify file

Status: accepted (JQ6)

## Context

Agents that look for tools read discovery files at fixed paths before they read a README. Nyata already serves three
MCP tools at `/mcp`, but nothing at `/.well-known/` told an agent so. The A2A specification 1.0.0
(<https://a2a-protocol.org/latest/specification/>, read 2026-12-13) defines an Agent Card at
`/.well-known/agent-card.json` with required fields `name`, `description`, `supportedInterfaces`, `version`,
`capabilities`, `defaultInputModes`, `defaultOutputModes` and `skills`. Its official bindings are `JSONRPC`, `GRPC` and
`HTTP+JSON`; `protocolBinding` is an open-form string. Nyata serves none of the three.

A directory that lists a site may also ask the owner to place a one-line token at a path under `/.well-known/`.

## Decision

- `nyata/wellknown.py` serves `/.well-known/agent-card.json`, built on each request from config: name and URL from
  `config/site.json`, MCP path and one skill per tool (id, title, description) from `config/mcp.json`, version from the
  package, and the rest (description, binding, modes, skill tags, cache header) from `config/agent_card.json`.
- The one interface is the MCP URL with the open-form binding `MCP`. A2A clients that speak only the official bindings
  skip it. The description says plainly that no A2A endpoint is served, and a test fails if an official binding appears.
- `/.well-known/wellknown-verify.txt` serves the first line of a file in a host folder outside git, mounted read-only
  into the container (`config/site.json` `verify_file`; `NYATA_VERIFY_DIR` overrides the folder for local runs and
  tests). The folder is mounted, not the single file, so a replaced file reaches the container. Missing, empty or
  oversized file = 404. No file is placed by this change, and nothing is registered anywhere.

## Consequences

- An agent that reads the card finds the MCP URL and the three tools without the README.
- Undo: drop `wellknown.router` from `nyata/app.py`; both paths return 404 again.
