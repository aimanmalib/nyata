# Contributing to Nyata

Thank you for taking the time. Nyata checks solar kit listings against physics, so the most useful contributions are
better limits, better sources and listings that the checker gets wrong.

## Set up

You need Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync --frozen
uv run --frozen uvicorn nyata.app:app --port 8000   # http://127.0.0.1:8000
```

Without a model key the page runs in replay mode: the manual form, the limit slider and the recorded reads all work.

## Tests

```sh
uv run --frozen ruff check .
uv run --frozen pytest -q -m 'not browser'   # rules, API, MCP, reader fixtures
make test                                    # the full gate, including the browser tests
make bench                                   # rebuilds docs/TEST-RESULTS.md without calling the model
```

Tests never call the model. Reader tests use fake clients and recorded replies (`tests/fixtures/`, `demo/replay/`).

## Ground rules

- **No physics numbers in code.** Every limit lives in `config/bounds.json` with a value, a unit, an `https` source and an
  access date. A limit without a source is left out and the rule returns "Unverifiable".
- **The model never decides.** It reads values and writes text. Pass or fail comes from a rule in `nyata/rules/`.
- **Text shown to people lives in `config/i18n/en.json` and `config/i18n/ms.json`**, with the same keys in both.
- **Recreated listings only.** Example and test listings use invented brands and carry the label `recreated listing`.
  Do not add real sellers, real shop pages or scraped listings.
- Keep modules under 800 lines. Add a test with every rule change, including the exact edge of the limit.

## Reporting a wrong verdict

Open an issue with the listing values (not the seller's name), the verdict you got, and the source you think shows the
right answer. A maker datasheet is the best source.

## Pull requests

Small pull requests with one change are easiest to review. Describe what changed and how you tested it; the template asks
for this. By contributing you agree that your work is released under the MIT licence of this project.
