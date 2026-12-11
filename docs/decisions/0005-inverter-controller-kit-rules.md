# 0005: How the inverter, controller and kit rules read a listing

- Status: accepted
- Date: 2026-12-11

## Context

The inverter rules (IN-01, IN-02), charge controller rules (CC-01, CC-02) and kit rules (KT-01 to KT-05)
complete the engine. They combine parts of a listing, so they need choices the product plan leaves open:
what to assume when a listing is silent, and which number to use when there are several. ADR 0004 still
holds for every rule here (no number, no finding; missing input or limit gives Unverifiable; a value on a
limit passes).

## Decision

1. **Every assumption is the one kindest to the seller.** A shortfall or a crossed limit on a card is then
   a floor, not a guess. In practice:
   - Panel count not stated: one panel. Series count not stated: all panels in parallel (lower voltage).
   - Load power: the lowest running input among the sourced units in `config/loads.json` (a 1 HP air
     conditioner is checked at 320 W, the minimum of an inverter unit rated 745 W).
   - Battery chemistry not stated: the deepest usable depth of discharge of any listed chemistry.
   - Use time not stated: the set may spend a full battery and a full day of sun (yield + battery).
     "Night" use is capped by the battery and by what the panels can refill (min of the two). "Day" use
     is capped by the daily yield.
2. **IN-01** flags a headline above the continuous rating. When the headline equals the stated peak the
   reason is `peak-as-rated`.
3. **IN-02** works out the battery current at the continuous rating. Only a car accessory socket has a
   hard limit (`accessory_socket_max_a`), so Impossible is reserved for that plug. Any other connection
   gets a Possible finding with the current and a cable-and-fuse note. When the inverter gives no battery
   voltage, the battery's nominal voltage is used.
4. **CC-01** for MPPT caps harvest at rated current x battery voltage x `mppt_charge_v_factor`. The factor
   comes from a real controller's nominal PV power (Victron 100/30: 440 W at 30 A into 12 V), rounded up,
   and a test checks that every real controller in the control set passes its own nominal PV power.
   Controller type not stated: Unverifiable `unknown-type`, because PWM and MPPT limits differ in kind.
5. **CC-02** first checks open-circuit voltage at 25 C. Above the maximum is Inconsistent whatever the
   weather. Below it, the cold-morning check needs the site's lowest temperature as an input
   (`kit.min_ambient_c`, supplied by the location lookup), and uses the panel's own Voc coefficient when
   stated, else `voc_temp_coeff_default`.
6. **KT-01 and KT-02 are estimates.** They feed KT-03 and give a finding of their own only when they can
   test something: KT-01 when the listing states a daily output, or when sun hours are missing for a
   usage promise; KT-02 when the appliance has no sourced power figure (`unknown-load`). KT-01 uses the
   smallest of the stated array power, the PV-01 record cap for the panel size and the CC-01 MPPT cap.
   Peak sun hours are an input; until the location lookup exists they arrive as a labelled assumption
   claim.
7. **KT-04** needs a sourced surge factor per load. Air-conditioner compressors on inverter units
   soft-start and no surge factor is sourced yet, so that load gets Unverifiable `no-sourced-limit`.
8. **KT-05** compares the headline with panel watts x count within `pv_power_tolerance`. When the headline
   matches the inverter's continuous or peak rating or the battery's Wh instead, it is Inconsistent
   `headline-ambiguity` and the card names that reading. A headline that matches nothing is Unverifiable.
9. Connection words live in `config/connections.json`; appliance words in `config/loads.json` `aliases`.
10. `nyata.engine.check_claims` runs panel, battery, inverter, controller and kit rules in that order.
    `nyata.rules.check_claims` calls it.

## Consequences

- The five seeded answer keys and all ten control products run through all rules in the test suite.
  Real products must never come out Impossible or Inconsistent.
- KT-04 and the cold-morning half of CC-02 return Unverifiable until a surge source and the location
  lookup land.
