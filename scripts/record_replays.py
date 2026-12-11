"""Record real model runs for playback (PRD K10): the home page example listings, read and explained.

Run on the host with the model key configured: `uv run python scripts/record_replays.py`. Each run costs a
fraction of a cent and goes through the same spend ledger and caps as the live site. Writes JSON files under
config/llm.json `replay_dir`; commit them. Images are never recorded, only their hashes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nyata import config, engine, llm  # noqa: E402


def main() -> int:
    site = config.site()["examples"]
    folder = config.ROOT / site["dir"]
    spent = 0.0
    for sid in site["ids"]:
        listing = json.loads((folder / f"{sid}.json").read_text(encoding="utf-8"))
        reading = llm.read_listing(listing["text"], record=True)
        spent += reading.usd
        gold = {(c.component, c.field): c.value for c in map(llm.Claim.model_validate, listing["claims"])}
        got = {(c.component, c.field): c.value for c in reading.claims}
        same = sum(1 for k, v in gold.items() if got.get(k) == v)
        print(
            f"{sid}: {reading.mode} {reading.reason or ''} claims={len(got)} gold={len(gold)} "
            f"matching={same} dropped={reading.dropped}"
        )
        findings = engine.check_claims(reading.claims)
        for loc in config.site()["locales"]:
            exp = llm.explain(findings, loc, record=True)
            print(f"  explain[{loc}]: {exp.source} {exp.rejected or ''}")
    print(f"USD spent: {spent:.6f} (reads only; see the ledger for the total)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
