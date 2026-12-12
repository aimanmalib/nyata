#!/usr/bin/env bash
# Run demo/run.sh with stub docker, curl and nc on PATH, so CI can test it under bash 3.2 (the macOS bash)
# without Docker. Checks: start prints the URL, a busy port moves to the next one, a failed build exits non-zero,
# and stop works.   Usage: bash scripts/check-run-sh.sh   (from the repo root)
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STUB="$(mktemp -d)"
trap 'rm -rf "$STUB"' EXIT

cat > "$STUB/docker" <<'S'
#!/bin/sh
case "$1" in
  build) [ -n "${STUB_BUILD_FAIL:-}" ] && exit 1; exit 0 ;;
  *) exit 0 ;;
esac
S
cat > "$STUB/curl" <<'S'
#!/bin/sh
exit 0
S
cat > "$STUB/nc" <<'S'
#!/bin/sh
# nc -z 127.0.0.1 PORT: busy when PORT is listed in STUB_BUSY
for p in ${STUB_BUSY:-}; do [ "$p" = "$3" ] && exit 0; done
exit 1
S
chmod +x "$STUB/docker" "$STUB/curl" "$STUB/nc"

run() { PATH="$STUB:$PATH" bash "$ROOT/demo/run.sh" "$@" 2>&1; }
fail() { echo "FAIL: $*" >&2; exit 1; }

out="$(run)" || fail "start exited non-zero: $out"
echo "$out" | grep "running at http://127.0.0.1:8000 " >/dev/null || fail "no URL on 8000: $out"

out="$(STUB_BUSY="8000 8001" run)" || fail "busy start exited non-zero: $out"
echo "$out" | grep "127.0.0.1:8002 " >/dev/null || fail "busy ports not skipped: $out"

if out="$(STUB_BUILD_FAIL=1 run)"; then fail "failed build exited 0"; fi
echo "$out" | grep "image build failed" >/dev/null || fail "no build error: $out"

out="$(run stop)" || fail "stop exited non-zero: $out"
echo "demo/run.sh ok under bash ${BASH_VERSION}"
