# 0001: Build plan mechanics

- Status: accepted
- Date: 2026-12-11

## Context

Nyata is built inside the 48-hour window of Agent Stack 48 (lablab.build), starting from an empty repository.
The product plan fixes the product decisions (what the engine checks, who decides, what the demo shows). This record
covers the mechanics around the build so later changes can refer to them.

## Decisions

1. **Planning notes stay out of the repository.** Planning documents and working notes live in an ignored folder.
   The repository will be public, and only code, configuration, tests and public documentation belong in its history.
2. **No starter template.** The app is plain Python 3.12 with FastAPI, Jinja2 templates, plain JavaScript modules
   and CSS, with no Node build step. A JavaScript starter kit would add a build chain the product does not need.
   No code is copied from other repositories; external projects are used as dependencies or as references only.
3. **Repository visibility.** The repository stays private while it is being built and is opened shortly before
   the deadline, together with the submission.
4. **Submission checklist.** The judge package (video, slide deck, README, hosted demo, web metadata) follows a
   fixed checklist that is checked by script before submission.
5. **Tests.** `scripts/gerbang-ujian.sh` runs ruff and pytest (with Hypothesis property tests). The same script
   runs in CI. Browser checks (WebKit on an iPhone 13 profile, and Chromium) run against the live demo.
6. **DNS.** The demo lives on one hostname behind Cloudflare. The TLS certificate is issued per name, so the
   hostname must resolve before the router for it is installed.
7. **Deployment.** One `python:3.12-slim` container, limited to one CPU, behind Traefik. Files that name host
   paths stay out of the repository; `deploy/Dockerfile` and `demo/run.sh` are public. Every deploy can be undone
   with a rollback to the previous image.
8. **Model key and spend guard.** The model is used only to read listings. Model id, prices and spend caps live in
   `config/llm.json` (USD 5 a day, USD 15 in total, 6 listing reads per hour per visitor). Every call is written to a
   SQLite ledger under `state/`. When a cap is reached or no key is present, the app switches to replay mode
   (recorded runs) and the manual form, and says so on screen.
9. **Owner notes.** Owner answers arrive through the house note channel; without an answer, the plan defaults apply.
10. **Time budget.** The internal time estimate is advisory; the 48-hour plan approved for this build governs.

## Consequences

- Every limit, price, model id and user-facing string lives in `config/`; code reads it and never stores it.
- Undo path: `git revert` of the commits in a slice, plus a deploy rollback to the previous image.
