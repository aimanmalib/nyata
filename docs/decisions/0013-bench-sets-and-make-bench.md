# 0013 · Bench sets and `make bench`

Status: accepted (P6b)

## Context

PRD §2 and §5.4 require every public number to come from `docs/TEST-RESULTS.md`. That file has to be written by
a script, from a control set of real products and a seeded set of recreated listings.

## Decision

- **Controls** (`bench/controls/`, 30 products: 15 panels, 8 batteries, 4 inverters, 3 controllers). Each product
  file records the maker datasheet URL, the access date and the sha256 of the downloaded PDF. The PDFs themselves
  stay out of the repo for copyright reasons. Each product runs through the rules its own datasheet can exercise.
  A real product called Impossible or Inconsistent counts as a false alarm and fails the test suite.
- **Seeded listings** (`bench/seeded/`, 41: five written by hand, 36 written by `bench/make_seeded.py`). The
  generator holds one spec per listing: invented brand, EN/MS/ID text, the claims with their exact quotes, and the
  answer key worked out from the planted numbers. The key is never taken from an engine run. A test checks that
  the committed files match the generator's output.
- **Images**: every third seeded listing (13) is also rendered as a product card from our own HTML template with
  Playwright (`bench/render_cards.py`). For these listings the model gets only the image and no text.
- **`make bench` runs offline.** It reruns the engine and scores the committed model readings
  (`bench/readings.json`) and sun-hour lookups (`bench/sunlight.json`). `--read` and `--sun` refresh those files
  on the host with the key. Reads go through the same spend ledger and caps as the live site.
- Reading accuracy counts one field as right only when the model returns the answer key's value for the same
  component and field. End-to-end catch rate is model reading followed by the engine, with no user edits.
- `nyata/bench.py` holds the control pairing (a real controller with a real panel at 20 °C), which the tests and
  `make bench` share.

## Consequences

- H1 reports the rule count as measured. Distinct rule ids are below the PRD target of 20, and the report shows
  the real number.
- Engine timings in the report change from run to run. All other numbers change only when the sets or rules
  change.
- To undo: delete `bench/make_seeded.py` and the generated `seed-006`…`seed-041` files. The hand-written five and
  the controls do not depend on it.
