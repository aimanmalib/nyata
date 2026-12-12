# 0017 · Judge README, `demo/run.sh` and community files

Status: accepted (P7)

## Context

Judges read the repository before or instead of the live demo. PRD §9.3 fixes the README order, asks for community files,
a tagged release from a clean clone and a one-command local demo (M3: Docker only, no key). The README is also checked by
the house README gate, which wants a centred logo, a tagline in English and Malay, quick links, a line of numbers, real
screenshots and sections named for running, tests and limits.

## Decision

- **README order follows PRD §9.3**, with the Malay section at the end of the same file. Every number is copied from
  `docs/TEST-RESULTS.md`; the adversarial round is quoted as the blind score (2 of 12), and the second score is only
  shown with the words "not blind". The rules table names each rule's main limit and links its source from
  `config/bounds.json`; rules whose limit has no source say "Unverifiable until a sourced limit is added".
- **Deck and video links are not in the header yet.** They are added by the slices that make them, so no link points at
  a file that does not exist.
- **No "Work with Sasa Teguh" card.** The event terms do not allow promoting a business through the service; the README
  keeps a one-line maker credit only.
- **README images are captured, not drawn.** `scripts/readme_media.py` presses the judge's path on the running site and
  writes `docs/images/verdict-desktop-light.png` (Chromium), `docs/images/verdict-iphone13-dark.png` (WebKit iPhone 13)
  and `docs/images/slider.gif` (the PV-01 slider from 300 W down past both change points and back). The GIF clips to the
  card on every frame, because the plain-words text above the card changes height while the verdict changes.
- **`demo/run.sh`** builds `deploy/Dockerfile` (the same file the live site uses), runs it on `127.0.0.1` with the state
  folder on `tmpfs`, waits for `/healthz`, and prints the URL, a sample API call and the MCP URL. A taken port moves to
  the next free one. `NYATA_BUILD` swaps the build command and `NYATA_RUN_ARGS` adds `docker run` arguments, so other
  build hosts can use it unchanged. No key means replay mode.
- **bash 3.2.** macOS still ships bash 3.2, so CI runs `scripts/check-run-sh.sh` (stub `docker`, `curl`, `nc`) inside
  the official `bash:3.2` image as well as the runner's bash.
- **Community files**: changelog (Keep a Changelog, from the release tags), contributing guide, code of conduct
  (Contributor Covenant 2.1 by reference), security policy (GitHub private reporting), issue forms and a pull request
  template. No Dependabot file: it opens pull requests at once, and none should be merged while judging runs.
- **Version 1.0.0** in `nyata/__init__.py`, `pyproject.toml` and `uv.lock`, tagged from a clean clone. The live site
  moves to 1.0.0 with its next deploy.

## Rollback

Each piece is a separate file; reverting the commit restores the earlier README. `demo/run.sh` and its CI job can be
removed together without touching the app.
