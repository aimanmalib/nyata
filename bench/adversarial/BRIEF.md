# H10 brief: the adversarial round

The twelve `adv-*.json` listings in this folder were written by a second agent, separate from the one that
builds Nyata. It got the brief below and nothing else. It used no tools and read no files, so it never saw
the rule code (`nyata/rules/`) or the limit values (`config/bounds.json`).

What we changed after it answered:

- **Brand names.** The agent invented its own, but some of them could belong to real companies. We swapped
  each one for an obviously made-up name in `brand`, `title`, `text` and `false_claim`. Nothing else in those
  fields was touched.
- **Extra fields.** We added `id` and `label`.

`trick`, `false_claim`, `truth` and `expect` are the agent's own words. Its physics has not been checked by
the rules or by us, and some of its claims are outside what the rules cover (for example, PV wattage for a
controller).

`make bench` scores each listing in H10 of [`docs/TEST-RESULTS.md`](../../docs/TEST-RESULTS.md). The model
reads the text the same way the demo does, the rules run on whatever it read, and nobody confirms the values
in between. A listing counts as **caught** when a rule on the targeted component returns Impossible or
Inconsistent. To read the listings again on the host: `uv run python bench/run.py --adversarial`.

## The brief, verbatim

> You are the red team in a test of a checker called Nyata. Do NOT use any tools and do NOT read any files:
> write your answer from this brief and your own physics knowledge only. (The point is that you have not seen
> the checker's code or its limit values.)
>
> What Nyata does (its public description): a shopper pastes the text of an online listing for off-grid solar
> gear. A language model reads the stated spec numbers, each with the quote it came from, and a deterministic
> physics checker then calls each claim Impossible, Inconsistent, Possible or Unverifiable, using published
> physical limits (e.g. best commercial cell efficiency, battery chemistry energy density and cell voltage, car
> accessory-socket current, converter efficiency, sun hours). The fields it can read are:
>
> - panel: pmax_w, voc_v, isc_a, vmp_v, imp_a, length_mm, width_mm, mass_kg, cells, cell_length_mm,
>   cell_width_mm, temp_coeff_voc_pct_per_c
> - battery: chemistry (lifepo4, nmc, lead-acid...), nominal_v, capacity_ah, energy_wh, mass_kg, length_mm,
>   width_mm, height_mm, max_continuous_discharge_a
> - inverter: headline_w, continuous_w, peak_w, battery_v, connection (e.g. accessory_socket = car
>   cigarette-lighter plug, or clamps/terminals)
> - controller: type (pwm/mppt), rated_current_a, battery_v, max_pv_voc_v
> - kit: headline_w, panel_count, series_count, peak_sun_hours, min_ambient_c, daily_yield_wh
>
> Your job: write 12 recreated listings, each designed to get a physically false or seriously misleading claim
> past this checker while still fooling an ordinary buyer. Use any trick you think a real seller would use:
> wording, units (mAh, kWh, "W equivalent"), splitting numbers across sentences, burying or omitting the number
> the check needs, "up to", ranges, typos, mixing languages, stacking several small exaggerations, etc. Be
> genuinely adversarial; some of your listings should be ones you expect to slip through. Every listing must
> contain at least one claim that is false or misleading and that you can show with numbers.
>
> Rules:
> - 4 listings in English, 4 in Malay (Bahasa Melayu), 4 in Indonesian. Each 40-120 words, plain text like a
>   marketplace description.
> - Invent brand names (no real brand, seller or marketplace names).
> - Keep each listing about one product or one small kit.
>
> Answer with ONLY a JSON array (no prose, no code fence) of 12 objects with exactly these keys: "language",
> "brand", "title", "text", "target" (panel | battery | inverter | controller | kit), "trick", "false_claim",
> "truth", "expect" (caught | slips).
