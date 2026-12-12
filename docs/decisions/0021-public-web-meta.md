# 0021 · Public web meta: share image, crawlers, favicon and HEAD

Status: accepted (P10)

## Context

PRD §9.4 M5–M10 ask for a favicon, an absolute share image under 300 KB, title, description and a large Twitter
card in the raw HTML, crawler rules that let link-preview bots read the page, and HTML that Cloudflare does not
rewrite. Before this change the site still sent `noindex`, had no `/robots.txt` of its own (Cloudflare answered
with comments only), answered `/favicon.ico` with 404 and answered `HEAD /` with 405.

The build plan pointed the share image at the house event-card template. Rendered for this repo, that card shows
the name, the mark and the repository description, which still read "is being built during Agent Stack 48".

## Decision

- **The share image stays a capture of the real product** (`nyata/static/og.jpg`, 1200 × 630, 116 KB): the
  recreated SunPeak listing, its marked values and the verdict with one Impossible and one Possible stamp. A
  preview that shows the verdict says what Nyata does in one look; a text card repeats the title above it. The
  event card remains the GitHub social preview, which the house tooling owns.
- **`noindex` is off** (`config/site.json`). `/robots.txt` is served from `config/site.json` `robots.lines`:
  everything allowed except `/api/` and `/mcp`, which are for programs.
- **`/favicon.ico`** is built from `nyata/static/mark.svg` by `scripts/make_favicon.py` (16, 32 and 48 px PNGs
  packed into one ICO). The pages keep linking the SVG mark.
- **`HEAD` answers 200** on `/`, `/s/<id>`, `/healthz`, `/robots.txt` and `/favicon.ico`, so uptime checkers and
  preview bots that probe with HEAD do not see a dead site.
- HTML keeps `Cache-Control: no-cache, no-transform` (Cloudflare does not inject or recompress it).

## Consequences

Search engines may list the demo from now on. Changing the mark means running `scripts/make_favicon.py` again;
a test checks the ICO header and that the 16 and 32 px sizes are present.

Undo: set `noindex` to `true` in `config/site.json` and deploy the previous tag.
