# 0025 · A use stated in days is shown in days on the card

Status: accepted (JQ5 follow-up to ADR 0024)

## Context

After ADR 0024 the hours derived from "2 hari" cited the `usage.days` claim, but kept the unit `h`. The card slider
took its value from the listing (2) and its unit from that derived input (`h`), so it read "Days of use 2 h", the flip
read "1.1707 h", and moving the slider rewrote the "Values used" cell from "48 h" to "1 h" while the substitution
line showed 24 h.

## Decision

- `nyata/days.py` `as_stated` (called by `engine.check_claims`) rewrites an input that cites the days claim with a
  different unit back to the stated days: value 2, unit `day`. The rules still run on 48 h, and the substitution
  line still shows the hours, so the card reads "Days of use 2 days" next to "... x 48 h = ...".
- A word unit is localised in the API response: `unit.day` in `config/i18n/{en,ms}.json` ("days" / "hari") is
  applied to `inputs_used` and to the `/api/sweep` `unit`. Symbols (W, Wh, h) are unchanged. MCP keeps `day`.
- The card script (`nyata/static/slider.js`) is not changed; it already moves the cell named by the claim.

## Consequences

- Slider, flip text and "Values used" all speak days; the substitution speaks hours. A browser test pins
  "2 days" / "2 hari" before and "1 days" / "1 hari" after a slide, with 48 h and 24 h in the substitution.
- Undo: drop the `as_stated` call in `engine.check_claims`; cards go back to citing 48 h.
