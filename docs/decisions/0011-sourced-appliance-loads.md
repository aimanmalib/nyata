# 0011: Sourced appliance loads

Status: accepted (v0.3.3)

## Context

A listing's usage promise names an appliance ("runs a fan and a TV all night"), rarely its watts. KT-02 turns
the appliance into energy, KT-03 compares that energy with what the set supplies, and KT-04 compares the
appliance's start-up power with the inverter's peak. Until now only a 1 HP air conditioner was known, so
most promises came back Unverifiable.

## Decision

- `config/loads.json` holds seven more loads that listings commonly promise: a 16-inch stand fan, a small
  two-door fridge, a 32-inch LED TV, one 9 W LED bulb, a 125 W water pump, a 1 litre rice cooker while
  cooking, and a laptop on its charger.
- Each entry cites at least two manufacturer pages or data sheets in its note, with the URL of the one
  whose value is used in `source_url` and the access date. The value used is the lowest running input
  among them, so the need is never overstated against the seller.
- The fridge is a daily average (annual kWh divided by 8,760 h), so compressor cycling is already inside
  the figure and its duty cycle is 1.0. The laptop uses the smallest rated adapter, which is the most it
  can draw; the note says a shortfall against it is an upper estimate.
- A surge factor is set only when a source gives one. The water pump uses the ratio of starting to rated
  current from a manufacturer's single-phase pump table (the lowest ratio, rounded down). The others stay
  `null`, and KT-04 says Unverifiable for them.
- Listing words in English, Malay and Indonesian map to each load in `aliases`; the form's load list and its
  labels in every language come from the same keys.

## Consequences

- Tests read the live file but check only its shape: every load has an https source, a listing word, a
  label in every language, and a KT-03 verdict; KT-04 judges a load only when its surge factor is set.
  The owner can change values without breaking tests.
- A promise of several bulbs or several appliances still needs the total watts typed in; counts are not
  parsed.
