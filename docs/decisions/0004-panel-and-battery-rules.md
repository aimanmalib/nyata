# 0004: How the panel and battery rules behave at the edges

- Status: accepted
- Date: 2026-12-11

## Context

The panel rules (PV-01 to PV-04) and battery rules (BT-01 to BT-04) are the first part of the engine. The
product plan gives the formulas. This record covers the choices the plan leaves open, so the cards stay
the same when the rules are read, tested or changed later.

## Decision

1. **Nothing to check, no finding.** A rule returns no finding when the listing does not state the number
   it checks (no mass, no PV-04). When the main number is stated but a number it needs is missing (power
   but no panel size), the rule returns Unverifiable with reason `missing-input` and names the field.
2. **Missing limit, Unverifiable.** When `config/bounds.json` has no entry for a limit a rule needs, the
   rule returns Unverifiable with reason `no-sourced-limit` and names the entry. Today that covers PV-04
   (panel mass per area), BT-03 (energy per litre) and BT-04 for lead-acid without a stated current.
   An entry counts as missing unless it has a number, a unit, a kind and an `https://` source link, so a
   limit with an empty or dropped source never decides a verdict.
3. **Edges belong to the seller.** A value exactly on a limit passes that limit. Only a value above it
   moves to the next status. Tests check one floating-point step on each side.
4. **Panel records depend on size.** PV-01 compares panels of 1.4 m2 and up with the large-module record
   and smaller panels with the record for any module size.
5. **PV-02 reasons in a fixed order:** `voc-isc-label` (fill factor at or above the label tolerance),
   then `ff-above-record`, then `mpp-outside-iv` (working voltage or current at or above the open-circuit
   or short-circuit value), then `vmp-imp-mismatch`. A low fill factor is a note on a Possible finding.
6. **Lithium iron phosphate packs are whole cells.** BT-01 accepts the stated voltage and the voltage of
   the smallest whole number of cells that reaches it, so a "12 V" LFP pack is checked at 4 x 3.2 = 12.8 V.
   For a whole-volt label that is already a whole number of cells (48 V) the next cell count (51.2 V) is
   also accepted. Lead-acid and other packs are checked at the stated voltage only.
7. **A typical rate cannot accuse.** BT-04 returns Unsupported only against a current the listing itself
   states (the BMS limit). Against the typical LFP rate of 1C it returns Unverifiable and asks for the
   battery's maximum continuous current.
8. **Unknown chemistry.** BT-02 compares a battery of unstated type with the highest hard limit of all
   types: above it is Impossible, below it is Unverifiable. Chemistry words are mapped to limit names in
   `config/chemistry.json`.
9. **Margin** on a card is the claimed value divided by the limit it was compared with. Above 1 means the
   limit was crossed.

## Consequences

- A real product in the control set must come out Possible or Unverifiable on every panel and battery
  rule. The test suite runs all control products and fails on any Impossible or Inconsistent.
- Rule tests use a frozen copy of the limits, so a limit can move in `config/bounds.json` without
  rewriting the arithmetic tests. The bench tests run the live file.
