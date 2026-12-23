#!/usr/bin/env sh
# Run the same checks as CI (.github/workflows/ci.yml, job "check") inside a throwaway container.
# Nothing is installed on the host; the venv lives in the container and is deleted afterwards.
#
#   scripts/ci-in-docker.sh          check only (like CI)
#   scripts/ci-in-docker.sh --fix    apply ruff formatting and auto-fixes first, then check
set -eu

cd "$(dirname "$0")/.."
UV_VERSION=$(sed -n 's/^ARG UV_VERSION=//p' Dockerfile)
HOST_DIR=$(pwd -W 2>/dev/null || pwd)   # Windows Git Bash needs E:/… style paths
FIX=""
if [ "${1:-}" = "--fix" ]; then FIX=1; fi

MSYS_NO_PATHCONV=1 docker run --rm \
  -v "$HOST_DIR:/app" -w /app \
  -e UV_PROJECT_ENVIRONMENT=/opt/venv -e UV_PYTHON_DOWNLOADS=never -e UV_LINK_MODE=copy \
  -e FIX="$FIX" -e UV_VERSION="$UV_VERSION" \
  python:3.12-slim-trixie sh -euc '
    pip install -q --root-user-action=ignore --disable-pip-version-check "uv==$UV_VERSION"
    uv sync -q --locked --extra server --extra ingest
    if [ -n "$FIX" ]; then
      uv run --no-sync ruff format --no-cache .
      uv run --no-sync ruff check --no-cache --fix .
    fi
    rc=0
    step() { echo "== $*"; "$@" || rc=1; }
    step uv run --no-sync ruff check --no-cache .
    step uv run --no-sync ruff format --no-cache --check --diff .
    step uv run --no-sync mypy --cache-dir /tmp/mypy
    step uv run --no-sync lint-imports --no-cache
    step uv run --no-sync pytest -q -p no:cacheprovider
    step uv run --no-sync kb validate
    step uv run --no-sync kb build --out /tmp/build
    step uv run --no-sync kb eval --index /tmp/build/kb.sqlite --out /tmp/build/metrics.json
    [ "$rc" -eq 0 ] && echo "== ALL CHECKS PASSED" || echo "== SOME CHECKS FAILED"
    exit "$rc"
  '
