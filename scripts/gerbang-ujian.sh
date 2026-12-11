#!/usr/bin/env bash
# Project test gate: lint + unit/property tests (+ browser tests once they exist).
set -euo pipefail
cd "$(dirname "$0")/.."
unset GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE
UV="${UV:-uv}"
command -v "$UV" >/dev/null 2>&1 || UV="$HOME/.local/bin/uv"
"$UV" run --frozen ruff check .
"$UV" run --frozen pytest -q
