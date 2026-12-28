# Thin targets only: each calls Docker Compose or one script.
.PHONY: up down test seed check e2e worker-live

up:
	test -f .env || { cp .env.example .env && sed -i "s/^SESSION_SECRET=.*/SESSION_SECRET=$$(python3 -c 'import secrets; print(secrets.token_hex(32))')/" .env; }
	docker compose up -d --build

down:
	docker compose down

test:
	uv run pytest -q

check:
	scripts/check.sh

# Browser tests: own throwaway stack on port 5174 (D-017). Needs `npm ci` and `npx playwright install chromium` once.
e2e:
	@# desktop and phone at the same time, each on its own throwaway stack; one run at a time
	flock /tmp/hk-e2e.lock sh -c 'HK_E2E_PORT=5174 npx playwright test --project=desktop & a=$$!; HK_E2E_PORT=5175 npx playwright test --project=phone & b=$$!; wait $$a; x=$$?; wait $$b; y=$$?; [ $$x = 0 ] && [ $$y = 0 ]'

seed:
	docker compose run --rm --build migrate sh -c "alembic upgrade head && python -m db.seed"

# AI photo check in live mode: the worker runs here, not in Docker, so it uses this machine's claude login.
# Needs docker-compose.override.yml (db on 127.0.0.1:55432, photos in ./photos-data). Each checked room costs money.
worker-live:
	. ./.env && PGHOST=127.0.0.1 PGPORT=55432 PGUSER=hk_app PGPASSWORD="$$HK_APP_PASSWORD" PGDATABASE="$$POSTGRES_DB" \
	HK_AI_MODE=live HK_PHOTO_DIR="$$PWD/photos-data" uv run python -m worker
