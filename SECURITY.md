# Security policy

## Supported versions

Only the latest release and the live demo at <https://nyata.sasateguh.com> receive fixes.

## Reporting a vulnerability

Please report privately through GitHub:
[Security → Report a vulnerability](https://github.com/aimanmalib/nyata/security/advisories/new).
Do not open a public issue for a security problem.

Include what you found, the steps to reproduce it and the impact you expect. You should get a reply within seven days.

## What is in scope

- The web app, the HTTP API under `/api/` and the MCP server at `/mcp`.
- Rate limits and the model spending limits.
- Share links, which store listing values only (no images, no names).

Uploaded screenshots are read in memory and are not stored. Please do not run load tests against the public demo.
