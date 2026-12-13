# 0023 · Shopping agent with and without Nyata's tools (H11)

Status: accepted (JQ4)

## Context

The first judging pass found no measured evidence that Nyata's tools change what an AI agent does: the example agent
(`examples/agent.py`) is a scripted MCP client with no model. The plan asked for a bench that runs the same model with
and without the MCP tools on at least 24 shopping tasks in three sets, scored mechanically, and reported whatever the
result.

## Decision

- `bench/agent_tasks.py` builds 46 tasks from the committed sets (`config/agent_eval.json` sets the counts and the
  buyer requests): 8 honest (three real products), 8 mixed (one real product and two recreated listings that the rules
  flag for a label error or pass), 30 impossible (each of the 15 recreated listings with an impossible value, twice,
  beside two different real products). Real products are written as listings from their datasheet values, with no
  maker or model. Candidate order is a fixed shuffle; the impossible listing sits at A, B and C about equally.
- `bench/agent_eval.py` runs `claude-haiku-5-5` (effort medium) once per task per arm. Both arms get the same system
  prompt and a `recommend` tool; the "with" arm also gets the three tools listed from the public MCP server, and every
  call is forwarded there (client cap 20 calls a minute). The MCP server's own instructions are not passed to the model,
  so the prompts stay identical. The score is the letter passed to `recommend`. Spend goes to the K10 ledger under
  purpose `agent_eval`; the run stops before a call if less than USD 1 of the day's budget would remain.
- `make bench` renders H11 from `bench/agent_eval.json` and never calls the model. A test checks that the committed
  result is the score of the committed per-run records.

## Result (run 2026-12-13 01:45 UTC, USD 0.0912, 0 errors)

- Impossible set: the agent recommended the impossible listing 0/30 times with the tools and 0/30 without.
- Mixed set: it recommended a listing the rules flag 0/8 times with the tools and 2/8 without.

The headline number does not favour Nyata: on these tasks the model alone already avoided every impossible listing.
A likely reason is that the impossible listings are short marketing texts beside full datasheet listings, so a careful
model prefers the detailed one without testing the numbers. The tasks were not redesigned after the run; a harder set
(impossible listings written as fully as the real ones, or a request that favours the impossible claim) would be a new
measurement, labelled as such.

## Submission text

The planned "version B" of the long description (the impossible-set sentence in place of the cost sentence) is 2,015
characters, over the form's 2,000-character limit measured by the hand session. The long description therefore stays
version A, unchanged, and the same sentence, with the mixed-set result, closes the Additional information field
(1,625 characters).
