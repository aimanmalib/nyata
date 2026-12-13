# 0027 · Demo video: a "who pays" scene in place of "who it is for"

Status: accepted (JQ8)

## Context

From 2:31 to 2:39 the film showed who Nyata is for next to an iPhone frame whose lower half was blank: the capture
was shorter than the frame. A review of the entry also found that the video gave no size for the problem, no
payer and no measured result for agents, all of which now exist in the repo: the need figure read from the IEA
(ADR 0022), the shopping-agent run (H11, ADR 0023) and the cost of one read (H8).

## Decision

- **One scene replaced, nothing else changed.** Scene 14 (`s-siapa`, 8.7 s) becomes `s-bayar`, 21.42 s, with one
  new voice line (`bayar`) in the owner's cloned voice. The scenes after it move by 12.72 s; the film runs
  204.01 s, inside the 185 to 205 s window the script test keeps.
- **Three beats, at the words that name them.** (1) "Who pays?": 655 million people still lack electricity
  (README Need line, IEA source and access date on screen) and shops and marketplaces would pay per check.
  (2) A shopping agent with Nyata's tools against the same agent alone: impossible claims picked 0/30 either way;
  a listing the rules flag in the subtler set picked 0/8 with the tools and 2/8 without. (3) USD 0.0004 a read,
  one HTTP call or one MCP URL, with the `claude mcp add` command.
- **The unfavourable number is said, not hidden.** On the impossible set the agent alone already avoided every
  listing, so the scene says "with the tools or without" and shows one merged cell. The test only allows that
  phrase while both arms of H11 are equal.
- **Colour.** Red stays for Impossible stamps only (ADR 0020); the comparison is in ink.
- **Checked by the existing tests.** `tests/test_video_script.py` now requires the `bayar` caption to carry the
  README Need figure, both H11 rows and the H8 mean cost, and three changed numbers are shown to fail;
  `tests/test_video_film.py` keeps scenes back to back and on-screen numbers tied to the caption.

## Consequences

- The video in the repo (`video/demo.mp4`, `video/JANA.json`) is newer than the one on YouTube until the house
  re-uploads it; the README and the submission text keep the YouTube link and its 191 s length until then.

## Rollback

Revert this commit and render again; the old voice files are still in the cache.
