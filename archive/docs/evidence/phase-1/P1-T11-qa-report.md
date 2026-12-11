# P1-T11 QA report: CI, automatic checks on every push (2026-12-09)

## A. What changed

- New `.github/workflows/ci.yml`. On every push, and when started by hand, one job runs on a clean GitHub computer (ubuntu-24.04). It runs `npm ci --prefix web`, then `make check`: the same command you run here.
- New `docs/research/P1-T11-ci.md` (sources, choices, what is not verified).
- Safety settings in the workflow:
  - read-only token (`contents: read`)
  - no saved git login (`persist-credentials: false`)
  - actions pinned to full commit SHAs (fixed fingerprints of the code)
  - `UV_LOCKED=1`: CI fails if uv.lock is out of step
  - a 20-minute limit
  - an older run on the same branch is cancelled
- No secrets are needed.
- No app code changed.

## B. Risk level

Major (new CI integration). Research, then build, then independent QA. The owner gave the go ("You can proceed with P1-T11 (CI) … show me the results before committing").

## C. Teams

| Team | Verdict | Main evidence |
|---|---|---|
| qa-verifier (functional, regression, integration) | PASS locally; GitHub run NOT VERIFIED | Fresh copy from `git ls-files -co --exclude-standard` (no .env, no docs/agentic, no .venv, no node_modules): `npm ci` exit 0, `UV_LOCKED=1 make check` exit 0, 50 passed. A fake extra dependency made `UV_LOCKED=1 uv run` fail as intended, and uv.lock was not changed. All 3 SHAs match their tags (`git ls-remote`). |
| security-reviewer | Cleared for ci.yml | Token, pins, triggers, cache, public logs and .env all checked. The `make check` output was scanned for emails, passwords, PINs, tokens and DB URLs: none found. 15 hotel-wall and role tests passed. It found an older risk outside CI: ISS-021. |
| lead-reviewer | Pass with nits | It meets the task and the plan. It is simple. The research is honest about there being no GitHub run yet. 3 doc nits (fixed, see D). |
| senior-qa-tester, database-reviewer, ui-accessibility-reviewer, error-investigator | Not needed | No behaviour, schema, screen or failure to look at. |

## D. Review notes fixed

1. The research said "`uv sync --locked`". The workflow uses `UV_LOCKED=1` with `uv run`. Wording fixed.
2. Research fact 7 came from a local `uv help run`. It is now marked "local command output", not "fetched", and it names `[env: UV_LOCKED=]`.
3. The research pointed to this report before it existed. The report now exists.

Not changed, owner may choose:
- Running `--build` (Docker image build) in CI. YAGNI until the "`make up` from a clean clone" gate needs CI proof.
- `npm ci --ignore-scripts`. Only `fsevents` has an install script, and it is macOS-only.
- `enable-cache: false` for setup-uv. npm and uv both check every package's hash.
- Dependabot for action updates.
- zizmor (a workflow checker).

## E. Automated test table

| Check | Command | Result |
|---|---|---|
| Workflow lint | `docker run rhysd/actionlint:1.7.12 -no-color .github/workflows/ci.yml` | 0 errors (exit 0) |
| CI steps on a clean copy (my run) | `npm ci --prefix web` then `sg docker -c "UV_LOCKED=1 make check"` | phase files PASS, 50 passed, web build PASS, ALL RUN CHECKS PASSED |
| CI steps on a fresh copy (qa-verifier) | same | 50 passed in 15.50s, all PASS |
| Lock file guard | fake dependency + `UV_LOCKED=1 uv run` | fails with "needs to be updated", exit 1 (as intended) |
| Phase files | `python3 scripts/check_phases.py` | OK |
| Lint / format / typecheck / web tests | — | NOT AVAILABLE (not set up yet; Playwright is P1-T12) |

## F. Not tested

- **No run on GitHub yet.** That needs a push, and a push needs the owner's approval. The phase gate "CI is green" stays unticked until the first GitHub run passes.
- The GitHub computer was not tested directly. Its contents (Docker 28.0.4, Python 3.12.3) come from GitHub's published image list.

## G. Security findings

- ci.yml: cleared. Only people with write access can start it. No `pull_request_target`. `github.ref` is used only in `concurrency`, never in a `run:` step.
- The repo is **public**, so CI logs are public. Tests use fake data, and seed logins go to an in-memory buffer. Never add `--showlocals` to pytest in CI.
- **ISS-021** (older, outside CI): db/migrations/env.py puts the hk_app password inside the SQL text. A failed command could print it in the migrate or PostgreSQL logs. A fix is proposed and waits for the owner (security and database area).
- Note: the test image `pgvector/pgvector:0.8.7-pg18` is pinned by tag, not by digest.

## H. Accessibility

Not applicable (no screens changed).

## I. Outstanding issues

- ISS-021 (new, owner decision)
- ISS-004 (npm audit, 4 moderate, known)
- First GitHub run after push approval

## J. Git change report

- CI files, kept separate from ISS-016/018:
  - `.github/workflows/ci.yml` (new)
  - `docs/research/P1-T11-ci.md` (new)
  - this report (new)
- Shared tracking docs, which also hold ISS-016/018 lines:
  - docs/PROGRESS.md (P1-T11 row → review)
  - docs/phases/phase-1.md (P1-T11 → review)
  - docs/ISSUES.md (ISS-021)
  - logs/phase-1/2026-12-09-session.md
  - docs/WORK_DIARY.md
- Nothing committed or pushed (D-012).
