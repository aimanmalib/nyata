<p align="center"><img src="assets/logo.svg" width="112" height="112" alt="Nyata logo"></p>

<h1 align="center">Nyata</h1>

<p align="center"><a href="https://github.com/aimanmalib/nyata/actions/workflows/ci.yml"><img src="https://github.com/aimanmalib/nyata/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <img src="https://img.shields.io/badge/licence-MIT-181818" alt="Licence: MIT"> <img src="https://img.shields.io/badge/MCP-3%20tools-ff2f00" alt="MCP: 3 tools"> <img src="https://img.shields.io/badge/Agent%20Stack%2048-Tracks%2001%20%2B%2002%20%C2%B7%20Human%2BTech%20Week-181818" alt="Agent Stack 48, Tracks 01 + 02 · Human+Tech Week"></p>

<p align="center"><b>Real watts only: a physics check for solar kit listings.</b> · <i>Hanya watt yang nyata: semakan fizik untuk iklan set solar.</i><br>
<a href="https://nyata.sasateguh.com"><b>live demo</b></a> · <a href="https://youtu.be/1hT4I4uyTtA">▶︎ demo video, 191 s</a> · <a href="docs/deck.pdf">slides (PDF, 12)</a> · <a href="#judges-in-2-minutes">judges in 2 minutes</a> · <a href="#run-it">run it</a> · <a href="#for-agents-mcp-and-http">MCP tools</a> · <a href="docs/TEST-RESULTS.md">test results</a> · <a href="#documentation">documentation</a> · <a href="CHANGELOG.md">changelog</a> · <a href="#bahasa-melayu">Bahasa Melayu</a><br>
Built in Malaysia by <a href="https://aimanmalib.com">Aiman Malib</a> · <a href="https://sasateguh.com">Sasa Teguh</a></p>

On 30 real products from maker datasheets, Nyata raised 0 false alarms. On 41 recreated listings, it caught 41 of 41 planted false claims ([test results](docs/TEST-RESULTS.md)).

With Nyata's tools, the agent recommended a kit from the impossible set 0/30 times; without them, 0/30. The model alone already avoided those listings; the tools made the difference on the mixed set, where a listing with a flagged label was recommended 0/8 times with them and 2/8 without ([H11](docs/TEST-RESULTS.md#h11--shopping-agent-with-and-without-nyatas-tools)).

<p align="center"><img src="docs/images/slider.gif" width="660" alt="A finding card for a 300 W panel that measures 1000 by 500 mm. Sliding the power down, the verdict changes from Impossible to Unverifiable at 172 W and to Possible at 125 W."></p>

Off-grid solar kits are sold online with numbers the physics does not allow. A 300 W panel is the size of a door mat.
A battery holds more energy per kilogram than any cell on record. A "3000 W" kit gets its 3000 W from the inverter, and
it "runs a fridge 24 hours". A buyer has no quick way to check, and a shopping agent that reads the
listing believes it. One public write-up: [Solar DIYer says some bargain panels may hit advertised wattage only on
paper](https://www.thecooldown.com/green-tech/solar-panel-wattage-claims-bargain-market/).

Nyata reads the listing (pasted text or screenshots), shows where each number came from, and lets the buyer confirm or
fix it. Then plain code decides. Seventeen physics rules test the values against limits that each carry a source and an
access date, and against the sunlight where the buyer lives. Every verdict shows the formula, the numbers put into it
and the source of the limit. A model reads and explains; it never decides. The same checks are open to other agents as
three MCP tools and an HTTP API.

Built during **Agent Stack 48: AI Agents & Tools Hackathon** (lablab.build, 11 to 13 December 2026) for Tracks 01 + 02 · Human+Tech Week (Specialized AI Agents; Tools & Toolkits for AI Agents; Human+Tech Week). Every
commit is inside the official build window.

## Judges in 2 minutes

1. Open <https://nyata.sasateguh.com>. No sign-up.
2. On the first recreated listing, press **Read this listing**. Watch the read, look at the values it found (each one is
   marked in the listing text), then press **Check these values**.
3. On the **Impossible** card for rule PV-01, drag the slider. The verdict changes exactly at the sourced limits (125 W
   and 172 W for that panel), with no model call and no new request.
4. Open **Show the math**: formula, numbers, limit and a link to its source.
5. Optional: call the same check from an agent with `uv run python examples/agent.py` (see [For agents](#for-agents-mcp-and-http)).

## Human+Tech Week

- **Need:** 655 million people still live without electricity ([IEA, Tracking SDG 7 2026](https://www.iea.org/news/655-million-people-still-living-without-electricity-underscore-urgent-need-to-deliver-on-universal-energy-access-target)), and the off-grid solar trade body's affiliates alone sold more than 10 million solar kits in 2025 ([Global Off-Grid Lighting Association](https://gogla.org/reports/semi-annual-solar-market-report/2025-global-off-grid-solar-market-report/); both accessed 13 Dec 2026). A buyer cannot test a kit's numbers before paying, and a shopping agent believes the listing it reads.
- **Functional agent:** a model reads the listing into claims with their evidence; code checks them; three MCP tools serve other agents.
- **Human agency:** the buyer confirms every value read, sees the formula behind each verdict, and sends any question to the seller themselves.
- **Improvement:** calculators assume a listing's numbers are true; Nyata tests them: 41 of 41 planted false claims caught, 0 false alarms on 30 real products.
- **Adoption:** a shop calls one HTTP endpoint before a listing goes live; an agent adds one MCP URL. One read costs about USD 0.0004.

## Screenshots

<p align="center"><img src="docs/images/verdict-desktop-light.png" width="620" alt="Desktop, light theme: the recreated listing with the values Nyata read marked, the judge's path, the sun chart for the buyer's place and the Impossible verdict for rule PV-01 with its slider"> <img src="docs/images/verdict-iphone13-dark.png" width="200" alt="iPhone 13, dark theme: the sun sources and the Impossible verdict card with its slider"></p>

## Features

- **Reads a listing with evidence.** Paste text or add up to six screenshots. The reader returns each value with where
  it came from: a quote from the text, a box on the image, a value you typed, or an assumption it labels as such.
- **You confirm before anything is judged.** Every value is editable. Nothing is checked until you press the button.
- **Seventeen physics rules** for panels, batteries, inverters, charge controllers and whole kits (table below).
- **Five plain verdicts.** Possible, Impossible, Inconsistent (the listing contradicts itself), Unsupported (the use it
  promises does not add up) and Unverifiable (no sourced limit, or a value is missing). Missing data is never a pass.
- **The limit slider.** Each card has a slider on the claimed value. It reruns the same rules in the page and shows
  where the verdict changes.
- **Your sunlight.** Pick a place and Nyata uses tilted-plane sun hours from `PVGIS`, cross-checked against
  `NASA POWER`. If both fail, the usage claim is Unverifiable instead of guessed.
- **Usage claims.** "Runs a fridge 24 hours" is checked against panel energy, usable battery energy and the load's
  watts from maker datasheets (fan, fridge, TV, LED bulb, water pump, rice cooker, laptop, small air conditioner).
- **Questions for the seller** in English, Malay and Indonesian, for every value the rules needed and did not get. You
  send them; Nyata never contacts anyone.
- **Share links** keep the values only. Uploaded images are read in memory and not stored.
- **English and Malay** on the page, switchable at any time.
- **MCP server and HTTP API** with the same answers as the page.

## Run it

**Hosted:** <https://nyata.sasateguh.com> (the reader uses a live model within a daily spending limit; when the limit is
reached the page says so and plays recorded reads).

**Live preview on BoxLite Cloud:** <https://8000-d-5064374c786735624d384a57.proxy.boxlite.ai> (the same app in a BoxLite box, replay mode: recorded reads, no model calls; MCP and the HTTP API are on nyata.sasateguh.com).

**One command, Docker only, no key:**

```sh
git clone https://github.com/aimanmalib/nyata && cd nyata
./demo/run.sh            # builds, starts, prints http://127.0.0.1:8000 (next free port if taken)
./demo/run.sh stop
```

Without a model key the page runs in replay mode: the manual form, the slider, the sun lookup and the recorded reads of
the example listings all work.

**From source** (Python 3.12 and [uv](https://docs.astral.sh/uv/)):

```sh
uv sync --frozen
uv run --frozen uvicorn nyata.app:app --port 8000
```

To read your own listings, put `ANTHROPIC_API_KEY=...` in the environment. The spending limits live in
`config/llm.json`.

## For agents: MCP and HTTP

The MCP server speaks Streamable HTTP at **`https://nyata.sasateguh.com/mcp`** with three read-only tools:
`check_panel`, `check_battery` and `check_kit`. They return the same findings as the page. The example agent is a plain
MCP client with no model: it checks three recreated listings and recommends only the one whose numbers hold.

```sh
uv run python examples/agent.py                                   # against the public server
uv run python examples/agent.py --url http://127.0.0.1:8000/mcp   # against demo/run.sh
```

A recorded run is in [`docs/mcp-run.md`](docs/mcp-run.md). The HTTP API takes the same values:

```sh
curl -s -X POST https://nyata.sasateguh.com/api/check/panel \
  -H 'content-type: application/json' \
  -d '{"panel":{"pmax_w":300,"length_mm":1000,"width_mm":500}}'
```

The answer has `summary` (count per verdict) and `findings`, each with `rule_id`, `status`, `formula`, `substitution`,
the limit used (`bound`, with its `source_url`), and a message. Both the API and `/mcp` allow 30 calls a minute per visitor.

For discovery, an agent card in the A2A 1.0.0 format is at
[`/.well-known/agent-card.json`](https://nyata.sasateguh.com/.well-known/agent-card.json). It lists the three tools as skills
and names the MCP server as the only interface. Nyata serves no A2A endpoint.

## Rules and limits

Every limit is in [`config/bounds.json`](config/bounds.json) with a value, a unit, a source link, an access date and a
note. There are no physics numbers in the code. A rule whose limit has no source returns Unverifiable.

| Rule | Checks | Main limits and sources |
|---|---|---|
| PV-01 | Rated power for the panel's size (efficiency at 1000 W/m²) | Best commercial module 25% ([TaiyangNews, November 2026](https://taiyangnews.info/topmodules/monthly-top-modules-update/top-solar-modules-listing-november-2026)); certified record 34.4% ([Green et al., Joule](https://doi.org/10.1016/j.joule.2026.102494)); single-junction limit 33.7% ([Rühle, Solar Energy](https://doi.org/10.1016/j.solener.2016.02.015)) |
| PV-02 | Label values agree: Pmax against Vmp × Imp and Voc × Isc | Highest silicon module fill factor 0.86 ([Green et al.](https://doi.org/10.1016/j.joule.2026.102494)); fill factor range ([PVEducation](https://www.pveducation.org/pvcdrom/modules-and-arrays/module-measurement)) |
| PV-03 | The stated cells fit in the panel | Listing's own values: cell count × cell size against panel area |
| PV-04 | Panel weight for its size | Unverifiable until a sourced range is added |
| BT-01 | Stated energy matches voltage × capacity | Capacity tolerance 5% ([Victron datasheet](https://www.victronenergy.com/media/pg/Lithium_Battery_Smart/en/technical-data.html)) |
| BT-02 | Energy for the battery's weight, by chemistry | Lead-acid 170 Wh/kg ([Wiley-VCH](https://application.wiley-vch.de/books/sample/3527326952_c01.pdf)); LiFePO4 240 Wh/kg ([Farasis](https://www.farasis-energy.com/en/innovative-development-of-high-energy-density-pouch-batteries-farasis-energy-material-breakthroughs-powering-diverse-applications/)); NMC 360 Wh/kg ([ProLogium](https://prologium.com/wp-content/uploads/2026/01/2026-CES-ProLogiums-Advanced-Cell-Solutions-Powering-Diverse-Applications-1.pdf)) |
| BT-03 | Energy for the battery's case size | Unverifiable until a sourced energy-per-litre limit is added |
| BT-04 | The battery can feed the inverter | Continuous discharge rate and DC efficiency 0.9 ([PVWatts](https://pvwatts.nlr.gov/docs/help_system_sysloss.php)) |
| IN-01 | Headline watts are the continuous rating, not the peak | Listing's own values |
| IN-02 | Battery current at full continuous load, including a lighter socket | Socket rating 20 A ([vehicle manual](https://www.fordservicecontent.com/Ford_Content/vdirsnet/OwnerManual/Home/Content?ProcUid=G558258&Uid=G913976&buildtype=web&countryCode=USA&div=f&languageCode=en&userMarket=USA&vFilteringEnabled=False&variantid=1112)) |
| CC-01 | The controller can take the panel current | Isc × 1.25 ([University of Maryland Extension](https://www.extension.umd.edu/resource/working-solar-wiring-and-fusing-eb-2023-0676)) |
| CC-02 | Panel voltage stays under the controller maximum on a cold morning | Voc temperature coefficient ([Victron white paper](https://www.victronenergy.com/upload/documents/Technical-Information-Which-solar-charge-controller-PWM-or-MPPT.pdf)) and the coldest month from `PVGIS` |
| KT-01 | Daily energy from the panels, and any stated daily energy | Local sun hours; performance ratio ([PVWatts losses](https://pvwatts.nlr.gov/docs/help_system_sysloss.php)) |
| KT-02 | Energy the promised use needs | Load watts from maker datasheets ([`config/loads.json`](config/loads.json)) |
| KT-03 | The kit runs the promised load for the promised hours | Panel energy, usable battery energy |
| KT-04 | The inverter can start the promised load | Unverifiable until a sourced surge factor is added |
| KT-05 | Headline watts are the panel watts | Power tolerance 5% ([PVEducation](https://www.pveducation.org/pvcdrom/modules-and-arrays/module-measurement)) |

The inverter, controller and kit rules take the reading kindest to the seller: when a value could mean two things, or
an assumption is needed, the one that favours the listing is used, so a failing verdict holds under every reading. Decisions and edge cases are recorded in
[`docs/decisions/`](docs/decisions/).

## What already exists

Calculators help a buyer size a system from known numbers: wattage from panel size
([EZ Solar Calc](https://ezsolarcalc.com/solar-panel-wattage-calculator/)), panel and controller matching
([WattBuild](https://www.wattbuild.com/calculators/solar-panel-matcher)) and off-grid sizing tools. They assume the
numbers are true. I did not find an agent or tool that reads a listing and audits its claims, and none that gives a
shopping agent a tool to do it. Nyata starts from the listing and asks whether its numbers can be true together.

## Test results

All numbers here come from [`docs/TEST-RESULTS.md`](docs/TEST-RESULTS.md), which `make bench` writes. Run it yourself;
it needs no key and does not call the model.

| What | Result |
|---|---|
| Physics rules with tests | **17** rules; **813** tests (`pytest --collect-only -m 'not browser'`) |
| Real products from maker datasheets | **30** (15 panels, 8 batteries, 4 inverters, 3 controllers): **0** false alarms over 74 findings |
| Recreated listings with planted false claims (English, Malay, Indonesian) | **41 / 41** planted claims caught from the answer-key values; 6 / 6 honest values left alone; 0 extra alarms |
| Model reading accuracy on the same listings | **95.7%** of fields (202 / 211); text 95.9%, image only 95.3% |
| Planted claims caught end to end (model read, then rules, no edits) | **36 / 41** (87.8%) |
| Adversarial round, blind | **2 / 12** caught |
| Sun hours, two sources compared | 24 places; median difference **3.4%**, largest 9.7% |
| Public demo (WebKit iPhone 13 and Chromium) | manual form to verdict 0.10–0.38 s; screenshot read to verdict median **6.85 s** |
| Model cost | mean **USD 0.0004** per listing read |
| MCP tools | 3, called by a plain MCP client against the public server ([recorded run](docs/mcp-run.md)) |
| Shopping agent (`claude-haiku-5-5`) with and without the MCP tools, 46 tasks | impossible set: **0 / 30** with, **0 / 30** without; mixed set, flagged listing picked: **0 / 8** with, **2 / 8** without |

The adversarial round is the honest number. A second agent saw only the public description and the list of fields the
reader fills, and wrote 12 listings to get past the checker. Blind, Nyata caught 2. After reading notes were added to
the reader prompt it caught 4, one of them for the wrong reason; that second score is **not blind**, because the notes
were written from the misses. Both are in [`docs/TEST-RESULTS.md`](docs/TEST-RESULTS.md) with a line per listing.

The fields the reader missed or misread are listed there too. Most misses are a value left empty, which the
confirmation step shows as a blank field.

## Limits

- **Nyata judges what the listing says,** not the hardware. A listing can be possible on paper and still ship a weak
  panel.
- **The adversarial score is low.** Listings written to slip past it mostly do: tricks like unit conversions, a kit
  wattage that adds the inverter in, or a claim with no matching field. The confirmation step is where a person catches
  these; without it, a misread value stays misread.
- **Seventeen rules, not more.** The plan aimed at 20; the rule list it counted has 17, and no rules were invented to
  reach the target. PV-04 (weight per area), BT-03 (energy per litre) and KT-04 (starting surge) return Unverifiable until a
  sourced limit exists.
- **No real listings in the test sets.** All listings are recreated with invented brands. No marketplace is scraped,
  and no real seller is named.
- **Sun hours are yearly and monthly averages.** A cloudy week will fall short of them.
- **The live reader has a spending limit** (per day and in total) and six reads an hour per visitor. Past the limit the
  page plays recorded reads and says so.
- **Panel temperature losses** are inside a single performance ratio, not modelled hour by hour.

## How the model is used

One module, [`nyata/llm.py`](nyata/llm.py), calls `claude-haiku-5-5` through the official Anthropic SDK, with the model
name and budget in [`config/llm.json`](config/llm.json). It does two jobs:

1. **Read.** It turns listing text and screenshots into values through a strict tool schema, with the evidence for each
   value. Reading notes for known traps (cell grids written as "4 x 9", a lighter socket, a bare "lithium") are in the
   same config file.
2. **Explain.** It words the findings in plain language. Every number in that text must appear in the rule output, or
   Nyata replaces the text with a fixed template.

The verdict never comes from the model. Tests run on recorded replies and never call it.

## Documentation

| Document | What it covers |
|---|---|
| [`docs/TEST-RESULTS.md`](docs/TEST-RESULTS.md) | Every measured number, written by `make bench` |
| [`docs/decisions/`](docs/decisions/) | Architecture decision records: limits, verdicts, each rule family, reader, slider, MCP, adversarial round |
| [`docs/mcp-run.md`](docs/mcp-run.md) | A recorded run of the example agent against the public server |
| [`bench/adversarial/BRIEF.md`](bench/adversarial/BRIEF.md) | The brief the adversarial agent worked from |
| [`config/`](config/) | Limits, loads, places, fields, model budget and all page text in English and Malay |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) · [`SECURITY.md`](SECURITY.md) · [`THIRD_PARTY.md`](THIRD_PARTY.md) | How to help, how to report a problem, fonts and other third-party material |

**Stack:** Python 3.12, FastAPI, Jinja2, plain JavaScript modules and CSS (no build step), SQLite for share links and the
spend ledger, the official `mcp` SDK, Playwright for browser tests, Docker for deploy.

## Bahasa Melayu

**Nyata** menyemak iklan set solar off-grid dengan fizik. Tampal teks iklan atau muat naik tangkapan skrin. Model membaca
nilai dan menunjukkan dari mana setiap nilai datang; anda sahkan atau betulkan. Kemudian kod biasa memutuskan: tujuh belas
peraturan fizik menguji nilai itu dengan had yang setiap satunya ada sumber dan tarikh akses, serta cahaya matahari di
tempat anda (`PVGIS`, disemak silang dengan `NASA POWER`). Setiap keputusan menunjukkan formula, nombor yang dimasukkan dan
sumber hadnya. Model tidak pernah memutuskan lulus atau gagal.

- **Cuba:** <https://nyata.sasateguh.com> (tanpa daftar; tukar bahasa ke BM di atas halaman). Tekan **Baca iklan ini** pada
  iklan contoh pertama, kemudian geser gelangsar pada kad **Mustahil**.
- **Pratonton BoxLite Cloud:** <https://8000-d-5064374c786735624d384a57.proxy.boxlite.ai> (aplikasi sama dalam kotak BoxLite, bacaan rakaman sahaja, tiada panggilan model; MCP dan API HTTP di nyata.sasateguh.com).
- **Jalankan sendiri:** `./demo/run.sh` (Docker sahaja, tanpa kunci).
- **Untuk ejen:** alat MCP di `https://nyata.sasateguh.com/mcp` (`check_panel`, `check_battery`, `check_kit`). Kad ejen format A2A di `/.well-known/agent-card.json` menamakan pelayan MCP sebagai satu-satunya antara muka; tiada titik hujung A2A.
- **Angka:** 0 amaran palsu atas 30 produk sebenar; 41 daripada 41 dakwaan palsu yang ditanam ditangkap; pusingan lawan
  buta 2 daripada 12; ejen membeli dengan alat Nyata memilih iklan mustahil 0/30 kali, tanpa alat 0/30, dan iklan bercanggah
  0/8 lawan 2/8 ([keputusan ujian](docs/TEST-RESULTS.md)).
- **Trek:** Tracks 01 + 02 · Human+Tech Week. Pembeli kekal membuat keputusan: dia mengesahkan setiap nilai, melihat formula, dan
  menghantar sendiri soalan kepada penjual.
- **Had:** Nyata menilai apa yang iklan kata, bukan perkakasan. Iklan contoh semuanya rekaan dengan jenama rekaan.

## Licence

MIT, see [`LICENSE`](LICENSE). Fonts are under the SIL Open Font License; see [`THIRD_PARTY.md`](THIRD_PARTY.md).
