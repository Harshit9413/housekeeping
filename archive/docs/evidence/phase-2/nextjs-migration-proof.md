# Next.js move (D-029): raw proof, 2026-12-10

## make e2e (Playwright, desktop + phone)
```
  ✓   2 [desktop] › tests/e2e/seed.spec.ts:54:3 › manager logs in, sees only their own screen, and logs out (3.8s)
  ✓   1 [phone] › tests/e2e/seed.spec.ts:54:3 › manager logs in, sees only their own screen, and logs out (3.8s)
  ✓   3 [desktop] › tests/e2e/seed.spec.ts:54:3 › supervisor logs in, sees only their own screen, and logs out (1.5s)
  ✓   4 [phone] › tests/e2e/seed.spec.ts:54:3 › supervisor logs in, sees only their own screen, and logs out (1.5s)
  ✓   5 [desktop] › tests/e2e/seed.spec.ts:54:3 › front_desk logs in, sees only their own screen, and logs out (1.5s)
  ✓   6 [phone] › tests/e2e/seed.spec.ts:54:3 › front_desk logs in, sees only their own screen, and logs out (1.5s)
  ✓   7 [desktop] › tests/e2e/seed.spec.ts:54:3 › admin logs in, sees only their own screen, and logs out (1.6s)
  ✓   8 [phone] › tests/e2e/seed.spec.ts:54:3 › admin logs in, sees only their own screen, and logs out (1.8s)
  ✓   9 [desktop] › tests/e2e/seed.spec.ts:54:3 › staff logs in, sees only their own screen, and logs out (2.6s)
  ✓  10 [phone] › tests/e2e/seed.spec.ts:54:3 › staff logs in, sees only their own screen, and logs out (2.5s)
  ✓  11 [desktop] › tests/e2e/seed.spec.ts:54:3 › maintenance logs in, sees only their own screen, and logs out (2.2s)
  ✓  12 [phone] › tests/e2e/seed.spec.ts:54:3 › maintenance logs in, sees only their own screen, and logs out (2.3s)
  ✓  13 [desktop] › tests/e2e/seed.spec.ts:80:1 › a phone set to hotel A shows only hotel A names, hotel B only hotel B names (1.8s)
  ✓  14 [phone] › tests/e2e/seed.spec.ts:80:1 › a phone set to hotel A shows only hotel A names, hotel B only hotel B names (1.6s)
  ✓  16 [phone] › tests/e2e/seed.spec.ts:92:1 › a hotel B manager cannot reset a hotel A PIN (2.5s)
  ✓  15 [desktop] › tests/e2e/seed.spec.ts:92:1 › a hotel B manager cannot reset a hotel A PIN (2.5s)
  ✓  18 [desktop] › tests/e2e/seed.spec.ts:105:1 › a wrong password and a wrong PIN do not log in (1.9s)
  ✓  17 [phone] › tests/e2e/seed.spec.ts:105:1 › a wrong password and a wrong PIN do not log in (1.9s)
  18 passed (1.5m)
EXIT 0
```

## make check
```
-- phase files: PASS
169 passed in 14.55s
-- tests: PASS
Route (app)
┌ ○ /
└ ○ /_not-found
sw.js: 26 files
-- web build: PASS
-- browser tests: NOT IN make check (run make e2e; not in CI yet)
-- lint: NOT AVAILABLE (no ruff in pyproject.toml)
-- format check: NOT AVAILABLE (no ruff format in pyproject.toml)
-- typecheck: NOT AVAILABLE (no pyright or mypy in pyproject.toml)
-- build: SKIPPED (run with --build)
ALL RUN CHECKS PASSED
EXIT 0
```

## Offline check (web/out served on 127.0.0.1:5199, Playwright Chromium)
```
ok service worker controls the page
ok page opens offline (from the cache)
ok start page cached (26 files)
ok no /api answers cached
```

## Update check after the QA fixes (v1 -> v2 deploy, files 30 days old; BUG-1 fixed with cache: 'reload')
```
v1 controlled: true | title: Log in | bar visible: false
bar appeared after deploy
title while old version runs: Log in
after Later, bar visible: false
after page reload, bar shows again
after Reload: title: Log in V2 | bar visible: false
caches: ["hk-f124c0546746b8c2"]
cached / references css: _next/static/chunks/02s0xwbs6sblx.css
non-api errors seen: []
files the cached / needs but the SW cache lacks: []
online after HTTP cache cleared: heading count 1 | errors []
offline deep link title: Log in V2
offline /404/ -> 200 app-html
offline /nope/ -> 200 app-html
offline /_not-found/ -> 200 app-html
```

## Lead-review fix round (UpdateBar once + early-install listener, sw.js comment, docs)
Offline check (rebuild, served on 127.0.0.1:5199):
```
ok service worker controls the page
ok page opens offline (from the cache)
ok start page cached (26 files)
ok no /api answers cached
```
Update check (v1 -> v2, files 30 days old):
```
v1 controlled: true | title: Log in | bar visible: false
bar appeared after deploy
title while old version runs: Log in
after Later, bar visible: false
after page reload, bar shows again
after Reload: title: Log in V2 | bar visible: false
caches: ["hk-7b79d18f30de8522"]
cached / references css: _next/static/chunks/02s0xwbs6sblx.css
non-api errors seen: []
files the cached / needs but the SW cache lacks: []
online after HTTP cache cleared: heading count 1 | errors []
offline deep link title: Log in V2
offline /404/ -> 200 app-html
offline /nope/ -> 200 app-html
offline /_not-found/ -> 200 app-html
```
