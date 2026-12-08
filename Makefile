# Thin targets only: each calls Docker Compose or one script.
.PHONY: up down test seed

up:
	test -f .env || cp .env.example .env
	docker compose up -d --build

down:
	docker compose down

test:
	@echo "No tests yet (added in sub-phase 1.2)."; exit 1

seed:
	@echo "No seed yet (added in P1-T07)."; exit 1
