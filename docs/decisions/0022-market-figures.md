# 0022 · Market figures and an example price for the business case

Status: accepted (JQ2)

## Context

The default lablab.build rubric asks a presentation for market analysis, a revenue model, future plans and a
comparison with existing approaches. The deck's practical-utility slide named who Nyata helps but gave no size for
the problem, no price and no plan. Every public number in this entry must come from `docs/TEST-RESULTS.md` or from a
primary source that was read, with a link and an access date.

## Sources read (accessed 13 December 2026)

1. IEA news release for *Tracking SDG 7: The Energy Progress Report 2026* (IEA, International Renewable Energy Agency, UNSD, World Bank, WHO),
   24 June 2026: <https://www.iea.org/news/655-million-people-still-living-without-electricity-underscore-urgent-need-to-deliver-on-universal-energy-access-target>.
   Quote: "655 million people globally still lack access to electricity". The same release says off-grid solar and
   mini-grids are "a cost-effective solution for electricity access, already serving hundreds of millions of people".
2. Global Off-Grid Lighting Association, *The 2025 Global Off-Grid Solar Market Report*, published 1 June 2026:
   <https://gogla.org/reports/semi-annual-solar-market-report/2025-global-off-grid-solar-market-report/>.
   Quote, with the association's short name spelled out: "[Global Off-Grid Lighting Association] affiliates sold more than 10 million solar energy kits in 2025, the highest annual total ever
   recorded." The figure covers the association's affiliates only (companies that report to it or sell quality-verified
   products); it is not the whole market, and the slide says "affiliates alone". Public text spells out the association's full name.

No source was found that counts false claims in solar kit listings, so the entry states no such number.

## Example price (labelled "example price", not a quote to any customer)

- Model cost per listing read: USD 0.0004 (`docs/TEST-RESULTS.md`, H8).
- Example price for a shop or marketplace that checks a listing before it goes live: USD 0.01 a check.
- At that price the model cost is 4% of the price (0.0004 / 0.01). The physics checks themselves need no model call.
- Buyers and shopping agents keep the web page and the MCP tools at no cost.

There are no customers or revenue. The price is an example to show the margin, not a measured result.

## Decision

- Slide 9 ("Who it helps and how it pays", criterion Practical utility) carries the two sourced figures with their
  links and access date, the example price, existing way against Nyata, and three next steps.
- README carries the same sourced sentence in the Human+Tech Week "Need" line.
- The deck lists this file as a number source so the deck check can match every figure on the slide.

## Rollback

Revert the slide 9 and README lines; the rest of the deck is unchanged.
