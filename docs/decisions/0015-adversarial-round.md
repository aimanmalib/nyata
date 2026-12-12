# 0015 · Adversarial round (H10): measured once, blind, and reported as it fell

Status: accepted (P6d)

## Context

PRD H10 asks a second agent, one that has not seen the rule code, to write 12 listings meant to get past the
checker, and asks us to report which ones were caught and which were missed. H10 is the first thing to cut
under PRD §7. We ran it before the breadth freeze.

## Decision

- **Who wrote the set.** A separate agent got the public description, the list of fields the reader can
  fill, and the brief in `bench/adversarial/BRIEF.md`. It used no tools and read no files. Its answer is
  stored as written, with two changes: invented brand names that might belong to real companies were
  swapped for made-up ones, and `id` and `label` were added. Its `truth` working is its own and has not
  been checked.
- **How it is scored.** The pipeline is the demo's: the model reads the text, the rules run on what it
  read, and nobody confirms the values in between. A listing is **caught** when a rule on the targeted
  component returns Impossible or Inconsistent. `make bench` scores it offline from the committed readings
  (`bench/adversarial/readings.json`), and `bench/run.py --adversarial` reads the set again on the host.
- **No tuning against this set without saying so.** The first blind score is the H10 number: 2 of 12, and
  the adversary itself expected 3. Once the set is used to improve the reader or the rules it is no longer
  blind. Any later score from it gets its own label, and the blind score stays in the record.

## Why the ten misses happened (from the readings)

- **The reader gave the rules nothing to check.** The cell grid "4 x 9" was not turned into 36 cells
  (adv-011). "Plug into the lighter socket" was not read as `connection` (adv-005). For adv-002 the reader
  turned "lithium" into `lifepo4` and took the 12 V output as the pack voltage, which made 1440 Wh look
  consistent.
- **The value was read but no rule covers it.** PV-04 found 1.1 kg on 0.5 m2 below the glass-panel band.
  It said Unverifiable ("light for glass") on purpose, because flexible panels without glass exist, and
  "3.2 mm glass" is not a field the rules read (adv-012). A cross-check of inverter power against the battery's BMS current does not exist (adv-004).
  Neither does controller output power against a PV wattage (adv-008). An unnamed chemistry has no
  energy-density limit (adv-009).
- **Context the demo asks the user for.** Daily-yield claims depend on a place. The bench reads text only,
  so KT-01 has no sun hours to use (adv-007, adv-010). On the website the user picks a place before the
  kit check.

## Consequences

- H10 appears in `docs/TEST-RESULTS.md` next to H1–H8, and the README can quote only that number.
- Each miss in the list above is a possible reader or rule improvement. Picking which ones to make is a
  separate step, and its results are reported as a non-blind second score.
- Rollback: delete `bench/adversarial/` and `h10_section`. The report then says "Not measured yet".
