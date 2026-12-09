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
	docker compose run --rm --build migrate sh -c "alembic upgrade head && python -m db.seed"
