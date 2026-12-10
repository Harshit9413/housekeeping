# QA report: ISS-016 PIN typing field (branch phase-1, not committed)

Date: 2026-12-09. Risk level: Major (login screen). Owner approval: "ISS-016 is approved. Please implement the hidden PIN input field while keeping the existing on-screen PIN pad working."

## A. Task summary

The PIN screen had only a tap pad. A keyboard user could not type, paste or press Enter, and a password manager could not fill it (WCAG 3.3.8). Now:

- A masked PIN field (`type="password"`) sits above the pad, inside a form.
- `inputMode="none"` keeps the phone keyboard closed, so the big pad stays the main way to type.
- Pad keys type into the same field. Enter or Log in sends the PIN.
- Typing and paste keep digits 0-9 only, cut to 6.
- A wrong PIN clears the field and puts focus back in it. The error is linked to the field.
- A hidden live line tells a screen reader how many digits are in.

## B. File change table

| File | Change |
|---|---|
| web/src/PinLogin.tsx | PIN field + form (in commit 5a29298, made outside this session); accessibility follow-up uncommitted: `id="pin-error"` on the error, `aria-invalid` + `aria-describedby` on the field, border `slate-400` → `slate-500` |
| docs/ISSUES.md | ISS-016 fixed; ISS-018, ISS-019 new; lesson |
| docs/UI_SPEC.md | L-02 lists the masked PIN field |
| docs/PROGRESS.md, docs/phases/phase-1.md, docs/WORK_DIARY.md, logs/phase-1/2026-12-09-session.md | Tracking |
| docs/evidence/phase-1/P1-T09-qa-report.md | Section I: ISS-016 fixed, ISS-018 follow-up |

## C. Functionality protection

Nothing removed. The tap pad, names list, lock message, Back and email login all still work (focus script 13/13, PIN field script 19/19 include pad use and keyboard-only login). API unchanged.

## D. QA Army table

| Team | Verdict | Notes |
|---|---|---|
| qa-verifier | PASS | make check: phase PASS, 50 passed; web build PASS; scripts and axe clean; diff --check clean |
| security-reviewer | Cleared with fixes | `autoComplete="current-password"` on shared phones → ISS-018 (owner decision). Non-English digits → existing ISS-008 |
| lead-reviewer | Changes needed, no blockers | Traceability and UI_SPEC done; autocomplete → ISS-018; "retake screenshots" was already done (checked committed L02 images) |
| senior-qa-tester | GO | Double-send guard uses state only; Enter with < 4 digits gives no message → ISS-019 (low) |
| ui-accessibility-reviewer | PASS | 2 minor items fixed now (error linked to field; border contrast 3:1). Real-phone password-manager bar with `inputMode="none"` not tested (needs a device) |
| database-reviewer | Not needed | No database change |
| error-investigator | Not needed | No failing check left (2 false fails in a scratch script were a missing wait, fixed) |

## E. Automated test table

| Check | Result |
|---|---|
| Scratch PIN field script (fake API) | 19/19 PASS (adds aria-invalid and aria-describedby checks) |
| Scratch focus script | 13/13 PASS |
| axe at 390 and 320 px | 0 violations on 13 screens, no side scroll, no small targets |
| Throwaway `hkt09` stack, real API + seed | 23 screenshots, 40/40 checks, axe 0 (before the border/aria follow-up) |
| make check | phase files PASS, 50 passed |
| npm run build | PASS (after the follow-up) |

## F. Security findings

- ISS-018 (medium): a browser may save one person's PIN on a shared phone. Owner approved; fixed with `autoComplete="off"` and clearing the PIN after login and log out (PIN field script 22/22). Also switch off password saving on hotel phones.
- No secrets, PINs or guest data in files or logs. Test logins kept in memory only (D-017).

## G. Regression report

Same checks as before the change, plus new ones. No check got worse.

## H. Git change report

`git diff --stat` at the time of this report: 9 files, 23 insertions, 9 deletions, plus this new report (with ISS-018 added it is 36/12; see ISS-018-qa-report.md). `git diff --check` clean. `docs/evidence/phase-1/P1-T09-L01-login-desktop.png` changed by 1 byte (a retake that looks the same); left as is. `docs/agentic/` untracked, not touched. Nothing committed.

## I. Outstanding issues

- ISS-018 fixed after this report; its QA is in docs/evidence/phase-1/ISS-018-qa-report.md. Not committed.
- ISS-019 small notes (low).
- ISS-017 pad key borders are still `slate-400` (older note).
- Screenshots show the field border at `slate-400`; the new `slate-500` is a little darker. Retake at the next screenshot run (P1-T12).

## J. Final recommendation

GO for ISS-016. ISS-018 approved and fixed.
