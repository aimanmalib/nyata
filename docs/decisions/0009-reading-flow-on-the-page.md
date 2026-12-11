# 0009: Reading flow on the page

Status: accepted (v0.2.0)

## Context

The listing reader (ADR 0008) existed as a library. The page needed a way to paste a listing or upload
screenshots, show what the model read and where each value came from, let the person correct it, and only
then let the rules decide (PRD K3, K5, K19).

## Decision

- `POST /api/read` takes a multipart form (`text`, up to six `images`) and answers with server-sent events:
  `stage` (reason running), `reading` (claims with evidence, `mode` live/replay/unavailable, a banner when
  the live model was not used, count of dropped values), `stage` (reason done or empty), `done`. Upload
  errors (empty, too long, too many images, wrong type, too large) answer as plain JSON before the stream.
  The body cap and form limits live in `config/api.json` `read`.
- The browser reads the stream with `fetch` and a body reader, since `EventSource` only sends GET.
- The confirm step lists each value in an editable box beside its evidence: the quoted words, or the area
  of the person's own picture, cut out in the browser from the bounding box. Images never come back from
  the server and are not stored.
- Confirmed values go to the existing `/api/check/kit`. `POST /api/explain` then words the findings; it
  returns sentences and their source (model or fixed template) and never a status.
- The trace shows the four stages named in the event brief: Reason (model reads), Connect (values matched
  to sourced limits), Act (rules run), Prove (wording checked against the rule numbers).
- The example buttons go through the same reader. Each example has a recorded reading, so the judge path
  works with no key or after the spend cap.

## Consequences

- `/api/explain` does not count against the per-address reading limit; the daily and total spend caps in
  `config/llm.json` still bound it, and the 30 requests a minute limit applies to all of `/api/`.
- `python-multipart` is now a direct dependency (it was already installed through `mcp`).
- Undo: `git revert` of the three v0.2.0 commits and redeploy v0.1.1.
