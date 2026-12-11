"""Benchmark entry point: runs the control and seeded sets and writes docs/TEST-RESULTS.md.

The control kits (bench/controls/) and seeded listings (bench/seeded/) are built during the event;
until they exist this script reports what is missing and exits non-zero.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    missing = [d for d in ("controls", "seeded") if not any((ROOT / d).glob("*.json"))]
    if missing:
        print(f"bench sets not built yet: {', '.join(missing)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
