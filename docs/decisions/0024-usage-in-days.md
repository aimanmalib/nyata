# 0024 · Use stated in days

Status: accepted (JQ5)

## Context

The first judging pass pasted a listing that promised a fridge "2 hari tanpa matahari" (two days without sun). The
reader had no field for a count of days, and its system prompt forbids converting values, so `usage.hours` stayed empty
and KT-03 (can the set run the promised use) never ran on the claim that mattered most.

## Decision

- `config/fields.json` gains `usage.days` (number, unit `day`). The reader's tool schema is built from that file, so
  the model can now record "2 hari" as `usage.days = 2` with its quote. It still converts nothing.
- Code converts: when a listing states days and no hours, `nyata/days.py` (called by `engine.parts`) sets hours = days x `hours_per_day`
  (`config/llm.json`, `usage_parser`). The derived hours cite the `usage.days` claim as their input, so the card shows
  where the number came from. Stated hours always win over days.
- The usage sentence parser reads a number followed by a word in `day_count_words` ("day", "days", "hari") as days.
  That match is removed before the period words are read, so "2 days" is a count and a bare "day" or "siang" without a
  number is still the daytime period.

## Consequences

- "2 hari" and "2 days" now give 48 hours of use; "for 24 hours" and "selama 30 jam" are unchanged.
- The manual form shows one more usage field, "Days of use" / "Hari guna".
- `make bench`: H4 reading scores are unchanged; only the test count and the engine timing in H1 and H8 moved.
- Undo: remove `usage.days` from `config/fields.json` and the two `usage_parser` keys; the engine then never sees days.
