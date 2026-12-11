# 0002: Every limit has a source, or its rule says Unverifiable

- Status: accepted
- Date: 2026-12-11

## Context

Nyata calls a seller's claim impossible only when it breaks a physical limit. That word is only fair if the
limit is real, current and checkable by anyone. The product plan gave starting values; each had to be checked
against a primary or maker source before the engine may use it.

## Decision

1. All limits, tolerances and assumptions live in `config/bounds.json`. Each entry has `value`, `unit`,
   `source_url`, `accessed`, `note` and a `kind`:
   - `limit`: a hard bound. Crossing it can produce Impossible or Inconsistent.
   - `typical`: the edge of normal products. Crossing it gives Unverifiable (ask for a datasheet), never Impossible.
   - `tolerance`: rounding room when comparing two numbers from the same label.
   - `assumption`: a value we must assume (performance ratio, usable depth of discharge). It is shown on the
     card with its label, and the user can change it.
2. A limit without a strong enough source is left out of the file. The rule that needs it then returns
   Unverifiable and says which limit is missing. We do not guess. The table below lists the limits left out.
3. Code reads these values and never holds its own copy. Changing a limit is a one-line edit in the JSON file.

## What changed from the starting values

| Entry | Plan start | Now | Why |
|---|---|---|---|
| `eta_certified_max` | 0.264 | 0.344 | The plan asked for the best certified module of any technology. Version 68 of the efficiency tables (Green et al., 2026) lists a 34.4% triple-junction module. 26.4% is the best silicon module. |
| `eta_certified_max_large` | (none) | 0.294 | For full-size panels (14,000 cm2 and up) the record is a 29.4% perovskite/silicon tandem. Using the small-module record for a 2 m2 panel would let too much through. |
| `lifepo4_wh_per_kg_hard` | 210 | 240 | A maker announced 240 Wh/kg LFP cells (Farasis, 2025). A pack cannot beat its bare cells, so this is the honest ceiling. |
| `lead_acid_wh_per_kg_typical` / `_hard` | 40 / 50 | 50 / 170 | A real 12 V 100 Ah AGM battery from the control set reaches 46 Wh/kg, so 40 would flag a real product. 50 is the top of the practical range; 170 Wh/kg is the theoretical energy of the reaction itself (Wiley-VCH handbook), which no finished battery can exceed. |
| `nmc_wh_per_kg_hard` | 300 | 360 | A 356 Wh/kg lithium cell was shown at CES 2026 (ProLogium). The ceiling sits above it. |
| `accessory_socket_max_a` | 10-15 | 20 | Vehicle manuals rate the socket at 15 A or 20 A. We take the higher figure, in the seller's favour. |
| `ff_max_silicon_module` | 0.86 | 0.86 | Confirmed: the best silicon module fill factor in Version 68 is 86.0%. |
| `performance_ratio_pwm` | 0.55 | 0.57 | Worked out from the MPPT value and the 19% PWM gap in Victron's white paper. |
| `lead_acid_continuous_c_rate` | 0.2 | left out | No primary source yet. BT-04 on lead-acid without a stated current is Unverifiable. |
| `battery_wh_per_litre_hard` | (to check) | left out | No strong source. BT-03 is first in line to be cut. |
| `panel_kg_per_m2_min` | from controls | left out for now | Measured from the control set once it has 15 panels. |

## Consequences

- When a value is raised, fewer claims are called impossible. We accept that: a false accusation costs more
  than a missed one, and the typical band still asks the seller for proof.
- Sources age. Each entry carries its access date, and the benchmark report lists them.
