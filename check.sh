#!/usr/bin/env bash
# Exits 0 only when everything passes. Do not edit after approval.
set -uo pipefail
cd "$(dirname "$0")"
fail=0
step() { echo "== $1"; shift; "$@" || { echo "FAILED"; fail=1; }; }

protected() {
  git rev-parse -q --verify refs/tags/spec-approved >/dev/null || { echo "no spec-approved tag"; return 1; }
  git diff --exit-code --stat spec-approved -- check.sh tests SPEC.md || return 1
  [ -z "$(git ls-files --others -- tests ':!*.pyc')" ] || { echo "new files in tests/"; return 1; }
  [ -z "$(git diff --name-only --diff-filter=MDR spec-approved -- raw)" ] || { echo "raw/ changed"; return 1; }
}

step "spec, tests and raw/ unchanged since approval" protected
step "ruff" uv run ruff check scripts tests
step "tests" uv run pytest -c /dev/null --rootdir . -p no:cacheprovider -q tests
step "lint the wiki" uv run scripts/lint.py --root .
exit $fail
