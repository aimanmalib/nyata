# 0020 · Demo video film: scenes, captures and checks

Status: accepted (P9b)

## Context

ADR 0019 fixed the script, the voice lines and their start times. The film itself (`video/index.tmpl`, rendered by
the house video engine with Hyperframes) still had only the engine's opening and end card. PRD §9.1 asks for real
product states captured from the public URL, every listing labelled as recreated, the product on screen before
0:15, and every number on screen traceable to `docs/TEST-RESULTS.md` or the engine.

## Decision

- **Captures come from the live site, pressed like a buyer.** `scripts/video_shots.py` opens the public URL in
  Chromium (1440 × 900, device scale 2) and WebKit iPhone 13 (light and dark), picks each example listing, reads
  it, confirms the values, checks, opens the math and drags the panel card's slider in nine even steps. It records
  the stamps it saw in `shots.json`. The PNGs are work files under `video/work/ui/` and are not committed; running
  the script again refreshes them from whatever version is deployed.
- **One scene per voice line, back to back.** Seventeen scenes, each starting just before its voice line, so a
  retimed `filem.json` means moving scene boundaries in one place. Inside a scene, the moments (a stamp landing, a
  number appearing) are placed at the word the voice says, read from the voice files' character timings.
- **Look.** The product's own tokens (paper, ink, amber accent, red only for Impossible, Figtree and Geist Mono),
  taken from the deck theme by the engine. Product captures sit in a plain browser frame or an iPhone frame;
  the left column carries one short line in large type; the test-result scenes show one number at a time, full
  frame, at the moment it is spoken. The verdict stamp is drawn the way the product draws it. No blur, no glass.
- **Frame 0 is the problem.** The opening shows the recreated listing `seed-005` as a shop post in a phone, with its
  "recreated listing" label, next to the two claims that matter (2000 W, an air conditioner for 8 hours a night).
- **The agent scene is the recorded run.** The terminal lines are copied from `docs/mcp-run.md`, not retyped.
- **Checked by a test.** `tests/test_video_film.py`: numbers inside a block marked `data-line` must be numbers that
  voice line's caption is required to carry (same labelled sources as ADR 0019), and five changed numbers are shown
  to fail; every terminal line must be a line of the recorded run; the frame-0 listing must be the example's own
  title, text and label; scenes must run back to back to the film length.
- **The generated `video/index.html` is not committed**; it is rebuilt by `pakej video bina` from the template.

## Consequences

- After a deploy that changes the result cards, run `scripts/video_shots.py` again and rebuild the film (PL-36).
- Changing a spoken number means editing `video/skrip.json`, the matching on-screen block, and the voice line.
