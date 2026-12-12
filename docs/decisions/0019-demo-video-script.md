# 0019 · Demo video script and voice

Status: accepted (P9a)

## Context

PRD §9.1 sets the video order (problem listing on frame 0, the product on screen before 0:15, the honest set and seller
questions, how it works and the slider, the numbers, an agent calling the MCP tools, who it is for and the honest limits,
an end card), a length of 185 to 205 s, English captions burned in, and the house video engine
(`pakej video init|suara|bina|akhir`) with the owner's cloned voice. Every number on screen must be in
`docs/TEST-RESULTS.md`, and every listing must be labelled as recreated.

## Decision

- **The video shows the demo's own example listings, not a new one.** The PRD sketches the opening listing as
  "1000W, aircond 24 hours". The live demo's examples are the recreated kit listing `seed-005` ("2000 W", a 1 HP air
  conditioner for 8 hours a night), the 300 W panel `seed-001` and the 3000 W car-socket inverter `seed-003`. The video
  opens on `seed-005` so that every frame can be a capture of the real product state; the problem is the same
  (headline watts from another part, a load the kit cannot carry).
- **Numbers.** Set-level numbers come only from `docs/TEST-RESULTS.md` (H1 rules, H2 controls and false alarms, H3 caught,
  H4 field accuracy and end-to-end catches, H6 sun sources, H10 blind score). Per-listing numbers (200 W of panels, 60 %
  against 34.4 %, 139 A against 20 A, "less than half" of the air conditioner's need) are the engine's own output on those
  listings, so the captures will show them. Read cost is said as "under a tenth of a US cent" (H8 mean USD 0.0004), because
  "four hundredths of a cent" was heard as "four hundred" in the local transcription check.
- **Checked by a test.** `tests/test_video_script.py` gives each caption the exact list of numbers it must say, digits and
  count words alike ("Seventeen", "eight hours"), each read from its own labelled source: the bold value on a named
  `docs/TEST-RESULTS.md` line (H10 blind, not after fixes), the engine output on the example listing, the recorded MCP
  run in `docs/mcp-run.md`, or the README event name. Phrases that stand for a number ("less than half", "under a tenth
  of a US cent", "keeps the one") are checked against their source condition. A number found elsewhere in those files
  does not count, and a test changes nine caption numbers one at a time to prove each change fails.
- **Length.** 17 voice lines, 155.1 s of speech (sum of the voice file lengths); `video/filem.json` places them with a 1.2 s gap and holds after the read
  trace, the verdict cards, the slider and the MCP run, for a total of 191.3 s. The product is on screen from 8.8 s.
- **Wording.** Captions name the sun sources as "two public data sets, one from the European Commission and one from
  NASA" (the house style check rejects all-caps words in captions). The voice reads the product name as "Nyah-tah" so the
  English voice says the Malay word.
- **Voice files are not committed.** `video/work/`, `video/out/` and the rendered MP4 are ignored, as in the house
  convention; the final file goes to the upload folder and `video/JANA.json` records its sha256 and each voice line's hash.

## Consequences

- Changing a test number means editing `video/skrip.json`, running `pakej video suara` (only changed lines are voiced
  again) and recomputing the start times in `video/filem.json`.
- The scenes in `video/index.tmpl` and the captures from the public URL are the next step (P9b), with the full
  transcription check of the final file (V6).
