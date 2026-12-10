# ISS-018 QA report: PIN autocomplete off (2026-12-09)

## A. What changed

- web/src/PinLogin.tsx: the PIN field now has `autoComplete="off"` (it was `current-password`). The PIN is cleared after a good login. When you log out, the app builds a fresh PIN screen with an empty field (App.tsx:23-24).
- Docs: the ISS-018 row is now fixed. New row ISS-020, the same question for email login. Tracking files updated.
- Not committed. The owner approves commits (D-012).

## B. Risk level

Small fix in a Major area (login), so the full QA Army ran.

## C. Teams

| Team | Agent | Verdict |
|---|---|---|
| 1 Functional, 2 Regression, 8 Integration | qa-verifier | PASS. `sg docker -c "make check"`: phase files PASS, 50 passed, web build PASS. PIN field script 22/22. |
| Functional / exploratory | senior-qa-tester | GO. Its own script: 23 checks. 2 failed at first because of mistakes in the test itself, then passed on a re-check (details in E). |
| Security | security-reviewer | Cleared with fixes. The PIN is not left in storage, the URL, the logs or the service worker cache. Should fix: the hotel phone setting (G) and ISS-020. |
| Code quality | lead-reviewer | Pass with nits. 3 nits, all fixed (D). |
| Accessibility | ui-accessibility-reviewer | PASS, with one trade-off (H). |
| Database | database-reviewer | Not needed. No database change. |
| Errors | error-investigator | Not needed. No check failed. |

## D. Review notes fixed

- The comment at PinLogin.tsx:67 claimed too much. It now says "clear the PIN on success; log out builds a new, empty PIN screen".
- The ISS-018 row pointed to line 119. It now points to line 122.
- The ISS-016 report had old diff numbers. Section H now gives the numbers at the time, plus a link here.

## E. Automated test table

| Check | Result |
|---|---|
| Scratch PIN field script (fake API) | 22/22 PASS: autocomplete off; no PIN field after login; field empty and no error after log out |
| senior-qa-tester script (fake API, fake names) | 23 checks. 21 passed at first. The other 2 failed because of mistakes in the test itself: the fake hotel id contains "1111", and Chrome counts its starting blank page in the history. A re-check with PIN 7395 passed: the PIN is not in browser storage, and the history length stayed at 2. |
| Two people one after the other, wrong PIN then right PIN, log out failing (500 or no network), log out answering 401, Back, email login and back, reload | all PASS (senior-qa-tester) |
| Scratch focus script | 13/13 PASS |
| axe | 0 violations on 13 screens |
| make check | phase files PASS, 50 passed, web build PASS |

## F. Not tested

- The browser's "Save password?" prompt. A headless browser (one with no screen) cannot show it. Chrome may ignore `off` on password fields. This needs a test on a real hotel phone.
- Real API with `make up`. Only a fake API was used; the server code did not change.

## G. Security findings

- Limit: `autocomplete="off"` lowers the risk but may not remove it. The real fix is a phone setting. On each hotel phone, turn off Chrome "Offer to save passwords" and the Android autofill service. Managed phones can use the Chrome policy `PasswordManagerEnabled=false`.
- ISS-020 (new, medium, open): the email login still says `current-password`, so a manager's password could be saved on a shared phone. This waits for the owner's decision.

## H. Accessibility note

WCAG 1.3.5 (Identify Input Purpose) lists `current-password` as an input purpose. Using `off` removes that, so a strict auditor could call it a fail. We chose this on purpose: on a shared phone, safety comes first (owner approved ISS-018). This should go into docs/DECISIONS.md as an accepted trade-off once the owner agrees. Pasting still works, so 3.3.8 (Accessible Authentication) still passes.

## I. Outstanding issues

ISS-020 (new). ISS-019 (low). ISS-014: the 22/22 script is a scratch script, so turn it into a Playwright test in P1-T12.

## J. Git change report

The ISS-016 and ISS-018 changes together come to 9 files changed, plus 2 new QA reports. `git diff --check` is clean. `docs/agentic/` is untracked and was not touched. Nothing is committed.
