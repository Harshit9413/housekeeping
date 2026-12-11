# QA report — web app moved from React + Vite to Next.js (D-029)

Date: 2026-12-10. Worktree `housekeeping-nextjs`, branch `nextjs-web`, based on 73d1ced. **Not committed** (D-012).

## A. Task summary
The owner asked to convert the web app to Next.js on all pages ("you convert this on next.js", "and also change all pages", "go head"), and to write a rule that every page uses Next.js. The web app now runs on Next.js 16.5.1 (App Router, static export to `web/out/`). The screens are the same React screens: Login, PinLogin, RoleHome, UpdateBar and the App frame. The old offline package (vite-plugin-pwa, Workbox) is replaced by a small hand-written service worker (`web/sw.js`). The rule is in D-029, TECH_STACK §2, frontend skill rule 0 and CLAUDE.md.

## B. File change table
| File | Created / modified / removed | Why |
|---|---|---|
| web/src/app/layout.tsx, web/src/app/page.tsx | created | Next.js page frame and the single page that loads the App |
| web/next.config.mjs | created | Dev: `/api` passed on to the API (D-018). Build: static export |
| web/postcss.config.mjs | created | Tailwind 4 runs inside the Next.js build |
| web/public/manifest.webmanifest | created | Install-as-app details (was inside vite.config.ts) |
| web/sw.js, web/sw-build.mjs | created | Hand-written offline helper + the step that adds the file list and version |
| web/src/UpdateBar.tsx | modified | Uses the new offline helper instead of workbox-window; a11y and lead-review fixes |
| web/package.json, web/package-lock.json | modified | Vite/PWA packages out, next/postcss/@types/node in; scripts dev/build |
| web/tsconfig.json | modified | Next.js settings; vite types removed |
| web/Dockerfile, web/.dockerignore, .gitignore | modified | Telemetry off; ignore .next and out |
| web/index.html, web/vite.config.ts, web/src/main.tsx | **removed** (owner approved the swap) | Vite-only files; their job moved to layout.tsx, page.tsx, next.config.mjs and manifest |
| docs/DECISIONS.md (D-029), TECH_STACK.md, ARCHITECTURE.md, CLAUDE.md, .claude/skills/frontend/SKILL.md | modified | The decision and the rule "every page uses Next.js" |
| docs/ISSUES.md | modified | ISS-004 closed; ISS-039, ISS-040 added; one lesson |
| docs/PHASES.md, docs/phases/phase-3.md, docs/PROGRESS.md | modified | P3-T08 title: "Offline queue (service worker + Dexie)" |
| docs/research/nextjs-migration.md | created (copied from the main repo, written this session) | Research for a Major change |
| docs/evidence/phase-2/nextjs-migration-proof.md, this report | created | Proof |
| logs/phase-2/2026-12-10-session.md, docs/WORK_DIARY.md | modified | Log and diary |

Removed packages: vite, @vitejs/plugin-react, @tailwindcss/vite, vite-plugin-pwa, workbox-window, and the `preview` script (nothing else used it). The React `StrictMode` wrapper went with main.tsx; Next.js App Router turns it on by itself (lead review checked). Nothing else was removed.

## C. Functionality protection
- Login, PIN login, role home, log out, hotel link and the "no connection" message: 18 browser tests (desktop + phone) pass, same as before.
- `/api` still reaches FastAPI through the same address, so the login cookie still works (browser tests log in).
- App.tsx, Login.tsx, PinLogin.tsx, RoleHome.tsx, api.ts, i18n.ts, locales and index.css are unchanged (lead review).
- Offline: the built app opens with no network and never stores `/api` answers (offline check 4/4).
- Update: a new version shows the "New version" bar; Later hides it; Reload switches to the new version; only one cache is left (update check).
- Backend: 169 pytest pass (no Python file changed).

## D. QA Army table
| Team | Result | Evidence |
|---|---|---|
| 1 Functional (qa-verifier) | PASS | build PASS, sw.js 26 files, e2e 18 passed |
| 2 Regression (qa-verifier) | PASS | pytest 169→169, e2e 18→18, files 26→26 |
| 3 Exploratory / edge (senior-qa-tester) | PASS after fix | BUG-1 fixed (`cache: 'reload'`), BUG-2 accepted (ISS-039); GO |
| 4 Security (security-reviewer) | PASS after fixes | F1–F3 fixed; F4–F6, F11 fine; F7–F10 later (ISS-040) |
| 5 Database (database-reviewer) | N/A | no database, migration or SQL change |
| 6 Accessibility (ui-accessibility-reviewer) | PASS after fixes | axe 0 violations; bar wraps; focus after Later |
| 7 Code quality (lead-reviewer) | PASS after fixes | 4 should-fix done (research file, D-029 router line, TECH_STACK date, telemetry already off in npm scripts); nits: `once`, early-install listener, sw.js comment done |
| 8 Integration (qa-verifier) | PASS | e2e full Docker stack (db, migrate, api, web). `check.sh --build` BLOCKED: no .env in the worktree (setup gap; e2e rebuilt the images fine) |
| error-investigator | N/A | no check failed |

## E. Automated test table
| Command | Before (phase-2 at 73d1ced) | After |
|---|---|---|
| `make check` | 169 passed, web build PASS | ALL RUN CHECKS PASSED, 169 passed, web build PASS, "sw.js: 26 files" |
| `make e2e` | 18 passed | 18 passed (run 3 times: by me twice, by qa-verifier once) |
| `npm --prefix web audit` | 4 moderate (ISS-004) | 0 vulnerabilities |
| offline check (scratch script, built app on 127.0.0.1) | — | 4/4 ok |
| update check v1→v2, files 30 days old | — | bar shown, Later, Reload → new version, 1 cache, 0 missing files, 0 errors |
| `python3 scripts/check_phases.py` | OK | OK |
Skipped: 0. Lint, format, Python typecheck: NOT AVAILABLE (by design). TypeScript check runs inside `next build` (lead review proved it catches a planted error).

## F. Security findings
- Fixed: F1 Next.js usage data (telemetry) on outside Docker → off in the npm scripts; F2 dev server allowed other origins → `allowedDevOrigins: ['127.0.0.1']`; F3 old caches left on the phone → deleted on update; BUG-1 stale files in the offline store → `cache: 'reload'`.
- Later (ISS-040): F7 host check in the API, F8 security headers when `web/out/` is served, F9 Later can delay updates, F10 Docker image not pinned.
- The offline helper never stores `/api` answers, so no guest or room data stays on the phone. No secrets in the change. next is MIT licensed.

## G. Regression report
Same counts before and after: pytest 169, e2e 18, sw files 26. No test was skipped or loosened.

## H. Git change report (worktree, after)
`git status --short`: 21 modified/removed tracked files; new: docs/evidence/phase-2/nextjs-migration-proof.md, docs/research/nextjs-migration.md, web/next.config.mjs, web/postcss.config.mjs, web/public/manifest.webmanifest, web/src/app/, web/sw-build.mjs, web/sw.js.
`git diff --stat`: 18 files changed, 1782 insertions(+), 6391 deletions(-) (most of it package-lock.json).
`git diff --check`: no output, exit 0.

## I. Outstanding issues
- Nothing serves `web/out/` in production yet; Docker still runs the dev server. The browser tests run on the dev server, so the offline helper is tested only by the scratch scripts (proof file), not by `make e2e`.
- ISS-039 (2): every build gets a new version code. ISS-040: production serving notes.
- `next build` warns about two package-lock.json files (root + web/) and suggests `turbopack.root`. The build passes.
- Vite leftovers that do no harm: `.gitignore` `web/dist/`, `web/.dockerignore` `dist` (removing needs the owner's OK); MASTER_PROMPT still says Vite (D-029 overrides it).
- Merge: docs (DECISIONS, ISSUES, PROGRESS, log, diary) will clash with newer phase-2 commits and need a hand merge.
- Not tested on a real phone or Safari.

## J. Final recommendation
**READY FOR APPROVAL**

---
**WHAT:** web app moved from Vite to Next.js; rule "every page uses Next.js".
**WHY:** the owner asked for it.
**HOW:** same React screens inside a Next.js App Router page; static export; small hand-written offline helper.
**FILES:** see B.
**TESTING:** make check (169), make e2e (18), npm audit (0), offline and update checks.
**RESULT:** all pass; not committed.
