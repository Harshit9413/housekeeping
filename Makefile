# Thin targets only: each calls Docker Compose or one script.
.PHONY: up down test seed check e2e

up:
	test -f .env || cp .env.example .env
	docker compose up -d --build

down:
	docker compose down

test:
	uv run pytest -q

check:
	scripts/check.sh

# Browser tests: own throwaway stack on port 5174 (D-017). Needs `npm ci` and `npx playwright install chromium` once.
e2e:
	flock /tmp/hk-e2e.lock npx playwright test # one run at a time: every run uses the same hk-e2e stack

seed:
	docker compose run --rm --build migrate sh -c "alembic upgrade head && python -m db.seed"
