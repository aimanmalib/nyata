# Changelog

All notable changes to Nyata are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/). Every version below was built during Agent Stack 48
(11 to 13 December 2026); times are UTC.

## [1.2.12] - 2026-12-13

### Changed
- The demo video link on the site footer, in the README and in the submission text now points at the 204 s cut
  with the who-pays scene (ADR 0027); the earlier 191 s cut is no longer linked.

## [1.2.11] - 2026-12-13

### Added
- An agent card at `/.well-known/agent-card.json` in the A2A 1.0.0 format, built from config: the three MCP tools as
  skills and the MCP server as the only interface. Nyata serves no A2A endpoint, and the card says so (ADR 0026).
- `/.well-known/wellknown-verify.txt` serves one line from a host folder outside the repo, or 404 when there is none.

## [1.2.10] - 2026-12-13

### Fixed
- A card for a use stated in days now shows days everywhere the listing's number appears: the slider reads
  "Days of use 2 days" / "Hari guna 2 hari" (it read "2 h"), and sliding it keeps the "Values used" cell in days
  while the substitution shows the hours (ADR 0025).

## [1.2.9] - 2026-12-13

### Changed
- The days-to-hours conversion now lives in its own module, `nyata/days.py`, so the rule engine reads no model
  settings. Results are the same as 1.2.8.

## [1.2.8] - 2026-12-13

### Fixed
- A use stated in days ("2 hari", "2 days") is now read as `usage.days`, and code turns it into hours (days x 24,
  from `config/llm.json`) when no hours are stated, so KT-03 checks it. A bare "day" is still the daytime period
  (ADR 0024).

## [1.2.7] - 2026-12-13

### Added
- Four sections under the tool on the home page: How it works, Measured, For agents and Limits, in English and
  Malay. Measured reads `config/measured.json`, which `make bench` now writes from the same run as
  `docs/TEST-RESULTS.md` (a test keeps the two in step). For agents shows the `claude mcp add` command for
  `https://nyata.sasateguh.com/mcp` and a `curl` example, each with a copy button.
- Footer links to the source code, the demo video and the slides.

## [1.2.6] - 2026-12-13

### Added
- H11 in `docs/TEST-RESULTS.md`: a shopping agent (`claude-haiku-5-5`) with and without Nyata's MCP tools on 46
  tasks (`bench/agent_tasks.py`, `bench/agent_eval.py`, ADR 0023). Impossible set: 0/30 with the tools, 0/30 without;
  mixed set, a flagged listing recommended 0/8 with the tools, 2/8 without. Every call and choice is in
  `bench/agent_eval_runs.json`.
- The same result in the README, slide 6 of the deck and the submission text.

## [1.2.5] - 2026-12-13

### Fixed
- `/deck.pdf` now sends `Cache-Control: no-cache` (value in `config/site.json`), so a cache in front of the site
  checks with the server before handing out the deck. After 1.2.4 the public link kept serving the previous deck for
  hours from such a cache.

## [1.2.4] - 2026-12-13

### Changed
- Slide 9 of the deck ("Who it helps and how it pays") now states the need with two sourced figures (IEA, Tracking
  SDG 7 2026: 655 million people without electricity; the off-grid solar trade body's 2025 market report: more than
  10 million solar kits sold by its affiliates), compares the existing way with Nyata, gives an example price for a
  listing check next to the measured model cost of USD 0.0004 a read, and lists three next steps. Sources, access
  date and the price arithmetic are in `docs/decisions/0022-market-figures.md`. README carries the same sourced line.

## [1.2.3] - 2026-12-12

### Fixed
- "Show the math" on a card now follows the slider: the substitution, the slid number, the limit and the ratio are the
  engine's own values at the slider's step (`/api/sweep` returns them for every step). Before, the panel kept the
  listing's numbers after the verdict had changed. Reset brings the listing's math back.
- A second "Read this listing" click while a reading is still streaming is ignored, so two readings cannot race for
  the result area.

## [1.2.2] - 2026-12-12

### Changed
- The demo film (`video/demo.mp4`) is rendered again from screenshots of the live v1.2.1 page, so the example listing
  scene shows the listing picture that 1.2.0 added. Voice, timing and captions are unchanged.

## [1.2.1] - 2026-12-12

### Added
- `video/demo.vtt`: English captions for the demo film, built by `scripts/make_captions.py` from the film script and
  the measured length of each voice line.

### Changed
- `tests/test_schema.py` follows the repo's `ruff format` style; no test changed.

## [1.2.0] - 2026-12-12

### Added
- Each example listing on the home page shows its listing picture, a recreated product card made by
  `bench/render_cards.py --examples` from the repo's own template.
- `assets/cover.jpg` (1920 x 1080), the submission cover, built by `scripts/make_cover.py` from the live-page screenshots.
- `docs/submission.md`: the submission form text, numbers taken from `docs/TEST-RESULTS.md`.

## [1.1.0] - 2026-12-12

### Added
- `/deck.pdf`: the judges' slide deck, the same file as `docs/deck.pdf`.
- `/robots.txt` from `config/site.json`: pages open to search and link-preview bots, API and MCP routes closed.
- `/favicon.ico`, built from the brand mark by `scripts/make_favicon.py`.

### Changed
- The site is indexable: the `noindex` header and tag are gone.
- `HEAD` requests on pages, `/healthz`, `/robots.txt` and `/favicon.ico` answer 200 instead of 405.

## [1.0.0] - 2026-12-12

### Added
- README for judges and users, in English with a Malay section: the judge's path, how to run it, the rules and their
  sources, the measured results and the limits.
- `demo/run.sh`: one command that builds and starts Nyata in Docker from a fresh clone, with no model key (manual form,
  limit slider and recorded reads work).
- CI tests `demo/run.sh` under bash 3.2, the bash that ships with macOS.
- Community files: contributing guide, code of conduct, security policy, issue and pull request templates.

## [0.5.2] - 2026-12-12 00:31

### Fixed
- The version string matches the deployed tag.

## [0.5.1] - 2026-12-12 00:29

### Added
- Reader notes for cell grids ("4 x 9"), the lighter socket and a bare "lithium", sent with every listing read.
- A second, non-blind score for the adversarial round, shown next to the blind score with a note for each caveat.

## [0.5.0] - 2026-12-11 22:06

### Added
- MCP server at `/mcp` with `check_panel`, `check_battery` and `check_kit`, and an example shopping agent that calls them
  before it recommends a listing.
- `make bench`: 30 control products from maker datasheets, 41 recreated listings with planted false claims, model reading
  accuracy, two sun-hour sources, cost and latency, written to `docs/TEST-RESULTS.md`.

## [0.4.0] - 2026-12-11 21:26

### Added
- Limit slider on each verdict card: drag a watt, amp-hour or size value and the status changes exactly at the limit.
- Appliance loads from maker datasheets (fan, fridge, TV, LED bulb, water pump, rice cooker, laptop).

## [0.3.0] - 2026-12-11 20:28

### Added
- Sun hours for the buyer's place from `PVGIS`, cross-checked with `NASA POWER`; 62 places in Southeast Asia from GeoNames.
- Usage claims ("runs a fridge 24 hours") checked against the panels, battery and local sun.
- Questions to ask the seller, in English, Malay and Indonesian.

## [0.2.0] - 2026-12-11 19:53

### Added
- Listing reader: paste text or upload screenshots, watch the read, confirm or edit each value, then the rules decide.
- Spending limits for the model and a replay mode with recorded reads when no key is set or the limit is reached.

## [0.1.0] - 2026-12-11 18:45

### Added
- Rule engine for panels, batteries, inverters, controllers and whole kits, each limit with a source and access date.
- HTTP API, share links and the home page with three recreated example listings, English and Malay.

## [0.0.1] - 2026-12-11 16:47

### Added
- First deploy: health check and a placeholder page.

[1.2.5]: https://github.com/aimanmalib/nyata/compare/v1.2.4...v1.2.5
[1.2.4]: https://github.com/aimanmalib/nyata/compare/v1.2.3...v1.2.4
[1.2.3]: https://github.com/aimanmalib/nyata/compare/v1.2.2...v1.2.3
[1.2.2]: https://github.com/aimanmalib/nyata/compare/v1.2.1...v1.2.2
[1.2.1]: https://github.com/aimanmalib/nyata/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/aimanmalib/nyata/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/aimanmalib/nyata/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/aimanmalib/nyata/compare/v0.5.2...v1.0.0
[0.5.2]: https://github.com/aimanmalib/nyata/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/aimanmalib/nyata/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/aimanmalib/nyata/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/aimanmalib/nyata/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/aimanmalib/nyata/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/aimanmalib/nyata/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/aimanmalib/nyata/compare/v0.0.1...v0.1.0
[0.0.1]: https://github.com/aimanmalib/nyata/releases/tag/v0.0.1
