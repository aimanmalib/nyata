#!/usr/bin/env bash
# Build and start Nyata in Docker from a fresh clone, with no model key.
#   ./demo/run.sh          build, start, wait for /healthz, print the URL
#   ./demo/run.sh stop     stop and remove the demo container
# Env: NYATA_PORT (default 8000; the next free port is used if it is taken),
#      NYATA_BUILD (default "docker build"; any command that takes docker build arguments),
#      NYATA_RUN_ARGS (extra docker run arguments, for example "--cpus 1").
# Works with bash 3.2 (macOS) and later.
set -eu

IMAGE="nyata-demo:local"
NAME="nyata-demo"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

say() { printf 'nyata: %s\n' "$*"; }
die() { printf 'nyata: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || die "Docker is needed: https://docs.docker.com/get-docker/"
docker info >/dev/null 2>&1 || die "Docker is installed but not running. Start Docker and try again."

if [ "${1:-}" = "stop" ]; then
  docker rm -f "$NAME" >/dev/null 2>&1 && say "stopped" || say "nothing to stop"
  exit 0
fi

port_busy() {
  if command -v nc >/dev/null 2>&1; then nc -z 127.0.0.1 "$1" >/dev/null 2>&1; return $?; fi
  (exec 3<>"/dev/tcp/127.0.0.1/$1") >/dev/null 2>&1
}

docker rm -f "$NAME" >/dev/null 2>&1 || true

PORT="${NYATA_PORT:-8000}"
tries=0
while port_busy "$PORT"; do
  tries=$((tries + 1))
  [ "$tries" -le 20 ] || die "no free port between ${NYATA_PORT:-8000} and $PORT; set NYATA_PORT"
  PORT=$((PORT + 1))
done

say "building the image (first run takes a minute or two)"
# shellcheck disable=SC2086
${NYATA_BUILD:-docker build} -q -f "$ROOT/deploy/Dockerfile" -t "$IMAGE" "$ROOT" >/dev/null \
  || die "image build failed"

cleanup_on_fail() { docker logs --tail 30 "$NAME" >&2 2>&1 || true; docker rm -f "$NAME" >/dev/null 2>&1 || true; }

# --tmpfs keeps the spend ledger and share links inside the container; nothing is written to your disk.
# shellcheck disable=SC2086
docker run -d --name "$NAME" ${NYATA_RUN_ARGS:-} -p "127.0.0.1:$PORT:8000" --tmpfs /app/state:uid=10001 "$IMAGE" >/dev/null \
  || die "could not start the container"

i=0
until curl -fsS "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -ge 60 ]; then cleanup_on_fail; die "the app did not answer /healthz within 60 s"; fi
  sleep 1
done

say "running at http://127.0.0.1:$PORT  (no model key: replay mode)"
say "try: click the first recreated listing, then drag a slider on a finding card"
say "API: curl -s -X POST http://127.0.0.1:$PORT/api/check/panel -H 'content-type: application/json' -d '{\"panel\":{\"pmax_w\":300,\"length_mm\":1000,\"width_mm\":500}}'"
say "MCP: http://127.0.0.1:$PORT/mcp"
say "stop: ./demo/run.sh stop"
