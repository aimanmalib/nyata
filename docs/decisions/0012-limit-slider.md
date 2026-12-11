# 0012: The limit slider on each finding card

Status: accepted (v0.4.0)

## Context

A verdict card says a claim is Impossible or Unverifiable and shows the formula. People believe it faster when
they can move the claimed number and watch the verdict change exactly where the sourced limit sits. The plan
allowed two ways: a copy of the rules in JavaScript built from `config/bounds.json`, or a fast local API call.

## Decision

- No second copy of the rules. `POST /api/sweep` takes the values the card was checked with, a rule ID and
  one number field (for example `panel.pmax_w`), and reruns the same engine at every step of a range.
- The range starts at the listing's number times `span` from `config/api.json` and is widened so the rule's
  limit fits (from the finding's margin). Steps are 1, 2 or 5 times a power of ten and the grid always
  passes through the listing's own number, so the slider starts exactly on it.
- Each place where the verdict or its message changes is narrowed by bisection; the answer lists the
  segments (status and message per range) and the flips (where the status changes). The page paints the
  segments as bands on the track, marks each flip with a tick and the listing's number with a dotted line,
  and switches the card's stamp and message from the segments while sliding, with no request per move.
- The sweep for the top card is fetched with the verdict so its marks show at once; other cards fetch theirs
  the first time someone touches the slider. The route shares the API rate limit.
- Only fields of kind `number` with a positive value can be slid. The language model plays no part.

## Consequences

- Tests check that every segment end matches a direct engine run, that every flip sits between its two
  verdicts, that the panel efficiency flip lands on the sourced record, and, in Chromium and WebKit, that
  the card changes one step either side of that limit without a new check request.
- Rules with a kinked or stepped response still slide correctly, since every step is a real engine run; a
  change narrower than one step shows as a band edge between two steps.
- Rollback: drop the slider call in `finding()` in `app.js`; the route can stay.
