# QA report: P1-T09 web app skeleton with login (branch phase-1, not committed)

Date: 2026-12-09. Risk level: **Major** (login screens, new dependencies, new important screens). Checked by 6 QA teams (read-only) plus live proof runs. No secrets in this report: test logins lived in memory only (D-017) and are never printed here ([REDACTED]).

## A. Task summary

The first website (React + TypeScript + Vite + Tailwind + i18next + PWA):

- **L-01 email login** for manager, admin, supervisor and front desk.
- **L-02 phone login:** a list of names, then a PIN pad, then a clear lock message after too many wrong PINs.
- **Phone setup link** `/?hotel=…`: the phone remembers its hotel and a device id (localStorage). `make seed` prints one link per hotel.
- **6 empty role screens** (one per role) with Log out.
- Every word on screen is in `web/src/locales/en.json` (ready for a second language).
- Update bar ("new version, Reload"), app icons, a web Dockerfile, and `make check` now builds the website.
- No backend or database changes.

## B. File change table

| File | Created / modified | Why |
|---|---|---|
| web/src/ (App.tsx, Login.tsx, PinLogin.tsx, RoleHome.tsx, UpdateBar.tsx, api.ts, i18n.ts, main.tsx, index.css, locales/en.json) | created | The screens, the API calls and the text file |
| web/vite.config.ts, web/tsconfig.json, web/public/icons/ | created | Build setup, PWA setup, icons |
| web/package.json, web/package-lock.json | modified | New packages (versions in docs/TECH_STACK.md) |
| web/index.html, web/Dockerfile, web/.dockerignore | modified | Page shell; container runs as a normal user; `.env` kept out of the image (ISS-007) |
| scripts/check.sh | modified | `make check` builds the website |
| .gitignore | modified | Ignore web build output |
| db/seed.py | modified (new in P1-T07) | Prints the phone setup link per hotel |
| .claude/skills/frontend/SKILL.md | modified | TypeScript version line, rule 10 |
| docs/TECH_STACK.md, docs/DECISIONS.md (D-018), docs/research/P1-T09-web-skeleton.md | modified / created | Versions, decision, research |
| docs/ISSUES.md | modified | ISS-001 to ISS-017 |
| docs/PROGRESS.md, docs/phases/phase-1.md, docs/WORK_DIARY.md, logs/phase-1/2026-12-09-session.md | modified | Tracking |
| docs/evidence/phase-1/P1-T09-*.png (23), P1-T09-screen-checks.json | created | Proof, retaken after all fixes |
| docs/evidence/phase-1/P1-T09-qa-report.md | created | This report (D-014) |

Nothing was removed. The old placeholder web page was replaced by the real app.

## C. Functionality protection

- All 50 backend tests still pass (login, PIN lock, hotel walls, logs, health, migrations, seed).
- No API route, table or migration was changed.
- The website uses only the existing routes: login, pin-users, pin-login, logout, me.

## D. QA Army table

| Team | Agent | Result | Evidence |
|---|---|---|---|
| 1 Functional | qa-verifier | PASS | `make check` green; build PASS |
| 2 Regression | qa-verifier | PASS | 50 → 50 tests, none lost |
| 3 Security | security-reviewer | PASS (cleared with fixes) | ISS-007 fixed; ISS-009, ISS-010 open (backend / HTTPS) |
| 4 Database | database-reviewer | PASS | No schema change; ISS-013 index note |
| 5 Exploratory | senior-qa-tester | GO (after B1 fix) | ISS-005 (log out on a shared phone) and ISS-006 fixed |
| 6 UI / accessibility | ui-accessibility-reviewer | PASS with findings | ISS-015 fixed; ISS-016 needs your choice; ISS-017 notes |
| 7 Code quality | lead-reviewer | GO with fixes (done) | ISS-011, ISS-014 open (later tasks) |
| 8 Integration | live proof run | PASS | Throwaway stack: 40/40 checks, 23 screens |

error-investigator: not needed (no failing check left).

## E. Automated test table

| Command | Before | After |
|---|---|---|
| `sg docker -c "make check"` | phase PASS, 50 passed, build SKIPPED | phase PASS, 50 passed, web build PASS |
| `python3 scripts/check_phases.py` | OK | OK |
| Live screen run (throwaway compose project, real API) | — | 40/40 checks pass, axe 0 serious/critical, no side scroll, 23 screenshots |
| Focus check (fake API) | — | 13/13 pass |
| axe on 15 screen states (fake API) | — | 0 serious/critical, no small buttons |

The screen scripts are scratch files for now (ISS-014). Real Playwright tests come in P1-T12.

## F. Security findings

- **Fixed:** `.env` files could slip into the web image (ISS-007). Log out now only shows the login screen when the server confirms it (ISS-005).
- **Open:** PIN guess limits can be dodged by changing the device id (ISS-009, backend). Real phones need HTTPS to log in (ISS-010). Other-script digits are accepted as a PIN (ISS-008).
- No passwords or PINs in code, files, logs or screenshots.

## G. Regression report

50 backend tests before, 50 after. Nothing lost. The website build is now part of `make check`.

## H. Git change report

`git diff --check`: clean. `git diff --stat` (tracked files, whole branch, includes P1-T07 and other sessions): 23 files changed, 6940 insertions(+), 550 deletions(-). Most of it is `web/package-lock.json`. New untracked files are listed in B. `docs/agentic/` belongs to another session and was not touched.

## I. Outstanding issues

- **ISS-016:** fixed after owner approval (2026-12-09). See docs/evidence/phase-1/ISS-016-qa-report.md. Follow-up ISS-018 (password saving on shared phones): owner approved, fixed (autocomplete off, PIN cleared after login and log out), not committed.
- **ISS-008, ISS-009:** PIN checks in the backend (fix with a small backend task).
- **ISS-010:** HTTPS for real phones.
- **ISS-011:** no signal at start shows the login screen.
- **ISS-012, ISS-014:** update bar and screen proof get real tests in P1-T12.
- **ISS-013:** index for the per-phone PIN count, later.
- **ISS-017:** small notes (page title, language, border contrast).
- **Your old web container:** the next `make up` rebuilds it.

## J. Final recommendation

**READY FOR APPROVAL** (with ISS-016 to decide)

---

- **WHAT:** the first website: email login, phone PIN login, 6 empty role screens.
- **WHY:** so every role can log in, and later screens have a home.
- **HOW:** React app with all text in one file, using the existing login API.
- **FILES:** see B.
- **TESTING:** `make check`, live screen run on a throwaway stack, focus and axe checks.
- **RESULT:** works on desktop and phone size; not committed (D-012).
