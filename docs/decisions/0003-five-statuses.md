# 0003: Five statuses, and only code assigns them

- Status: accepted
- Date: 2026-12-11

## Context

A verdict card has to be fair to the seller and useful to the buyer. "Fake" and "real" are too blunt: a listing
can be wrong because it breaks physics, because two of its own numbers disagree, because the kit cannot do the
job it promises, or because we simply cannot tell.

## Decision

Every finding has exactly one of five statuses (English / Malay):

| Status | Malay | Used when |
|---|---|---|
| Possible | Mungkin | Within every sourced limit. Not a promise that the product is good. |
| Impossible | Mustahil | A clearly stated component number crosses a sourced hard limit (`kind: limit`). |
| Inconsistent | Bercanggah | Two numbers from the same listing cannot both be true (for example a label where Pmax equals Voc x Isc, or a headline that quotes peak power as the rating). |
| Unsupported | Tidak disokong | The parts may be real, but together they cannot do what the listing promises (run an air conditioner all night, power a 2000 W inverter from a small battery). Shown with the shortfall factor. |
| Unverifiable | Tak dapat disahkan | The claim sits in the record-class band, a needed value is missing, or the limit has no source yet. The card says what proof would settle it. |

Rules:

1. Statuses are assigned by deterministic rule code only. The language model reads listings into claims and
   may write a short explanation; it never picks or changes a status.
2. Impossible requires a sourced limit: the `Finding` schema rejects an Impossible finding without a bound that
   carries a source URL.
3. Labels are written in normal case in the UI and documents, never in capitals.
4. Each finding carries its rule id, formula, the numbers substituted, the limit with its source, and the
   margin, so a reader can redo the check by hand.

## Consequences

- Real products in the control set must never come out Impossible or Inconsistent. Any such result is a bug in
  a rule or a limit, and the benchmark report lists it.
- Seeded listings carry a hand-worked answer key per finding, so the engine is tested against arithmetic a
  person can follow.
