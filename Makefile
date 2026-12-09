# Thin targets only: each calls Docker Compose or one script.
.PHONY: up down test seed check

up:
	test -f .env || cp .env.example .env
	docker compose up -d --build

down:
	docker compose down

test:
	uv run pytest -q

check:
	scripts/check.sh

seed:
	@echo "No seed yet (added in P1-T07)."; exit 1
