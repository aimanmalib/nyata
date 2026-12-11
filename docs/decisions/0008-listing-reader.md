# 0008 Listing reader, usage parser and explainer

Status: accepted, 12 December 2026

## Context

The model has exactly three jobs (PRD K3): read a listing into claims, turn a sentence about use into
{load, watts, hours}, and write a short explanation. It never decides a verdict. Every value needs its
evidence (K5), every number in an explanation must come from the rules (K4), and spend has hard caps with a
playback mode when the caps are reached or the key fails (K10).

## Decision

- One module, `nyata/llm.py`, talks to the model, through the official `anthropic` SDK. Model, effort, prices,
  caps, prompts and tool names live in `config/llm.json`. Every call goes through `guarded_call`: key present,
  daily and total USD caps from the spend ledger, reads per hour per address. Addresses are stored only as a
  keyed hash (salt file in `state/`).
- Reading uses a strict tool whose field list is generated from `config/fields.json`, so the model can only
  name fields the rules read; text fields accept only the option words. The tool is forced (the configured
  Haiku model accepts a forced tool choice).
- Evidence is checked in code. A quote must appear in the listing text (case and spacing ignored); otherwise
  the value needs an image index and a pixel box, which is turned into fractions of the image using the size
  the model views it at (`nyata/images.py`, limits in config). Values without evidence, outside the field
  list, repeated, or failing the same number checks as the API are dropped and listed, never repaired.
- Images are checked from their bytes (PNG, JPEG, WebP, GIF; count and size caps in config), held in memory for
  one call and never written. Recordings keep image hashes only.
- The usage parser tries fixed word lists first (load aliases from `config/loads.json`, hour, day and night
  words from `config/llm.json`) and calls the model only when they find no load or no hours.
- The explainer's sentences pass `nyata/explain.py`: each names a rule that ran, and each number equals a
  number in the findings (inputs, limits, margins, worked substitution; percentages and thousands separators
  allowed). One failure and the fixed sentences from `config/i18n` are used instead.
- Playback: real runs are saved under `demo/replay/` by `scripts/record_replays.py`. Without a live answer
  (no key, cap reached, rate limited, provider error, refusal) the recording for the same text and image
  hashes is used; with none, the result says `unavailable` and the manual form is the way in. Tests answer
  from the same recordings through a fake client, so CI never calls the model.

## Consequences

- Changing the model, prompts, caps or image limits is a config edit; a new field is one entry in
  `config/fields.json` and reaches the tool schema on its own.
- A listing that is not recorded cannot be read once the caps are reached; the page must say so (P4b).
- Undo: revert the commits of this change; the rule engine and the API do not depend on the reader.
