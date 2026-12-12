# 0018 · Slide deck

Status: accepted (P8)

## Context

PRD §9.2 asks for a PDF of at most 12 slides built by the house deck engine from `deck/kandungan.json`, with each slide
labelled by the judging criterion it answers. Every number on a slide must be in a listed source file, the text must be
at least 24 px on a 1920 px slide, links must be clickable, and the same PDF must be in the repo (`docs/deck.pdf`), on the
demo (`/deck.pdf`) and in the upload folder.

## Decision

- **Sources for numbers:** `docs/TEST-RESULTS.md`, `config/bounds.json` and `README.md`. The engine refuses to build when
  a number on a slide is missing from them.
- **Criterion labels use the event's own words** from the FAQ: technical quality, innovation, practical utility,
  demonstrated functionality. The PRD's shorthand "Technical execution" is replaced by "Technical quality" on slides 4
  and 5, because the label is meant to quote the official wording.
- **Colours and fonts come from the product.** The theme is `nyata/static/site.css` (paper, ink, amber accent, Figtree,
  Geist Mono, fonts embedded from the repo). `deck/tema.css` only adds `--font-display`, the name the engine reads for the
  headline face; without it the engine falls back to a face the product does not use.
- **Images are made from files already in the repo,** by `scripts/deck_media.py`, with no network: a vertical
  listing-to-verdict diagram drawn in the product's fonts and colours (it counts the rules from `nyata/rules/` and reads the
  model name from `config/llm.json`), the PV-01 card cut from the README screenshot, the README desktop and iPhone
  screenshots in a browser and a phone frame, and a recreated listing from the seeded set with its empty middle band cut
  out. Image aspect ratios match the engine's figure column so nothing is letterboxed.
- **`/deck.pdf`** is served by the app from `docs/deck.pdf` (path in `config/site.json` `deck`), and the Docker image copies
  that one file from `docs/`. A test compares the served bytes with the repo file, and another compares `deck/JANA.json`
  with the PDF.
- **Rebuild after any change to numbers or screenshots:** `uv run python scripts/deck_media.py`, then the deck engine
  (`python3 -P -E <house tools>/pakej dek .`). The engine writes `deck/index.html`, `deck/meta.json`, `deck/JANA.json` and
  `docs/deck.pdf` together.

## Consequences

- The link check in the deck reviewer reports the GitHub links as 404 until the repository is public; the links are
  correct for the published repo.
- The live site serves `/deck.pdf` from the next deploy.
