# 0007 Home page and shared checks

Status: accepted, 12 December 2026

## Context

The home page is the judge's first contact (PRD M4, H5): one press on a recreated listing has to show a verdict with
its working. The page also has to open shared checks at `/s/<id>` and say on that page what a link keeps.

## Decision

- One page template serves `/` and `/s/<id>`. Pages hold no physics: the browser posts to `/api/check/kit`, the same
  route scripts and the MCP tools use. A missing share id answers 404 with a plain message and the normal page.
- Example listings are the recreated listings in `bench/seeded/`, chosen and ordered in `config/site.json`
  (`examples.ids`). The image copies `bench/seeded/` only. Values the reader quoted are marked in the listing text.
- The manual form is generated from `config/fields.json`. Text fields list the words the rules read as `options`;
  their labels live under `option.<word>` in `config/i18n`. A test checks the options are words the rules accept.
- Every string the script shows comes from `config/i18n` through a JSON block in the page; the script holds none.
- Look: the "lab instrument plate" of PRD K18. Paper, ink, one amber accent, red only for Impossible, monospace for
  numbers and formulas. The verdict sits in one flat bordered plate; findings inside it are separated by rules, not
  nested cards. The only motion a person triggers is the Impossible stamp landing.
- `scripts/shots.py` presses the judge's path (example, math, manual form timed from press to verdict) in WebKit
  iPhone 13 and Chromium, light and dark, and at 320 px, and fails on sideways scroll or a form slower than 3 s.

## Consequences

- Changing which listings appear, their order, the form fields or any label is a config edit.
- Filling the form from a result never calls `form.reset()`, because browsers fire the reset event for script
  resets too, which cleared the values behind the share button. A browser test covers the share round trip.
