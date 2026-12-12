# 0016 · Reading notes after the H10 round, scored as "after fixes (not blind)"

Status: accepted (P6e)

## Context

ADR 0015 recorded the blind H10 round: 2 of 12 adversarial listings caught. Three of the ten misses came
from the reader, not the rules: a cell grid written as "4 x 9" was not read as 36 cells (adv-011), "plug
into the lighter socket" was not read as an inverter `connection` (adv-005), and plain "lithium" was read
as `lifepo4` with the 12 V output port taken as the pack voltage (adv-002). ADR 0015 also said that any
fix made from this set must be scored under its own label.

## Decision

- **Reading notes in config, not code.** `config/llm.json` `reader.reading_notes` holds three short notes:
  cell grids give `panel.cells` as rows x columns, quoted as written; the lighter or accessory socket gives
  `inverter.connection = accessory_socket` unless the listing gives a lower watt limit for the socket;
  bare "lithium", "Li-ion" or "18650" is not a chemistry and is never turned into `lifepo4`.
  `nyata/llm.py` adds the notes to the reader's system prompt. A test checks that each
  note names a field from `config/fields.json` and, for text fields, all of its option words.
- **The grid note is the one conversion the reader makes.** The base prompt says "do not convert". A
  grid of rows x columns is a cell count written in another form, and the quote still holds the exact
  listing text ("4 x 9"), so the shopper sees where 36 came from on the confirm step.
- **No new rules or limits.** The other misses need a field or a rule the product plan does not list
  (glass thickness, maximum PV watts on a controller), a sun-hours place the bench text does not give, or
  a limit the sources do not support (an unnamed chemistry stays under the most generous hard limit,
  360 Wh/kg). They stay as misses.
- **Two scores, both kept.** `bench/run.py --adversarial-after` reads the 12 listings again into
  `bench/adversarial/readings-after-fixes.json`. `docs/TEST-RESULTS.md` keeps the blind H10 table as it
  was and adds a section "H10 after fixes (not blind)" with a per-listing blind / after column. The README
  quotes the blind number as H10.

## What happened on the first tries

Each change to the notes was checked twice: on the 12 adversarial listings and on the 41 seeded listings
(H4), because the same prompt reads every listing on the website.

The first version of the grid note gave worked examples ("6 x 12" is 72). On the re-read the model
recorded adv-011 ("4 x 9") as 72 cells, copying the example's product, not the listing's. The note now
names no numbers ("multiply the two numbers printed in this listing"), and the second re-read gave 36.
A fourth note said a power station's output ports are not the pack voltage, and the chemistry note listed
an invented name as an example. On the seeded set the reader then left out "gel" and "aki kering" as
lead-acid and dropped 12 V inverter inputs. The planted findings caught end to end fell from 36 to 31 of
41. The fourth note was removed and the chemistry note now speaks only about bare "lithium" and names the
lead-acid words. Only the readings from the final notes are stored. Lessons for later notes: no worked
numbers, and no "leave it out" wording wider than the one word it is about.

## Result

- After fixes (not blind): 4 of 12 caught. adv-005 is a real catch: the socket is now read, and IN-02
  finds about 139 A through a 20 A socket. adv-009 is caught for the wrong reason: the reader took the
  invented "GEL-Lithium Hybrid" as lead-acid from the word "gel". The table says so in a note column
  (`bench/adversarial/after-notes.json`), so the honest after-fix count is 3 of 12.
- The seeded set read with the final notes: 202 of 211 fields right and 36 of 41 planted findings caught
  end to end, the same as before the notes.

## Consequences

- A reading fix can turn a miss into a catch only when a rule already exists for the value. The cell
  count from adv-011 is now read, but no planned rule uses a cell count without the cell size, so that
  listing can still be missed.
- The notes go out with every read on the website as well, so the demo's readings change. Recorded demo
  readings are keyed on the listing, not the prompt, and still play back.
- Rollback: delete `reader.reading_notes` and `bench/adversarial/readings-after-fixes.json`. The reader
  then sends the base prompt and the report shows only the blind round.
