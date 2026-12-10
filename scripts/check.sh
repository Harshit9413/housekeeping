#!/usr/bin/env bash
# All real checks of this project, in the QA Army order. Exits non-zero if any check fails.
# Run: make check, or scripts/check.sh --build to also build the Docker images (slow; needs HK_APP_PASSWORD in .env)
# This terminal may need: sg docker -c "make check"   (tests start a throwaway PostgreSQL in Docker)
# Lint, format and typecheck tools are not in pyproject.toml yet: shown as NOT AVAILABLE, never as PASS.
cd "$(dirname "$0")/.." || exit 1
failed=0

run() {
  local name=$1; shift
  echo "== $name: $*"
  if "$@"; then echo "-- $name: PASS"; else echo "-- $name: FAIL"; failed=1; fi
}

run "phase files" python3 scripts/check_phases.py
# Unit + integration + migrations up/down/up (tests/test_migrations.py), all on real PostgreSQL.
run "tests" uv run pytest -q
# Web app: TypeScript check + production build (P1-T09). Needs `npm ci` in web/ once. Browser tests: `make e2e` (P1-T12).
run "web build" npm --prefix web run build
echo "-- browser tests: NOT IN make check (run make e2e; not in CI yet)"
echo "-- lint: NOT AVAILABLE (no ruff in pyproject.toml)"
echo "-- format check: NOT AVAILABLE (no ruff format in pyproject.toml)"
echo "-- typecheck: NOT AVAILABLE (no pyright or mypy in pyproject.toml)"
if [ "$1" = "--build" ]; then
  run "build" docker compose build
else
  echo "-- build: SKIPPED (run with --build)"
fi

[ "$failed" = 0 ] && echo "ALL RUN CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit "$failed"
