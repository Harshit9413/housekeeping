# QA Army report: one admin, delete users, log out in Profile, hotel guest limit and dates

Date: 2026-12-30. Branch: phase-3-main. Base: 756ef22. Scope: all uncommitted work, tested on a frozen copy equal to the live app.

## A. Task summary
One admin per hotel with a fixed role; the admin can delete managers, supervisors and front desk users; management logs out only in Profile; at most 2 guests per room; check-out moves when check-in passes it. Also in scope: sign-up with approval, own password change, page addresses, login per tab.

## B. File changes
See `git status` and `git diff --stat`. Main files: api/admin.py, api/auth.py, api/website.py, web/src/Admin.tsx, Profile.tsx, RoleHome.tsx, Hotel.tsx, HotelShell.tsx, tests.
Removed on purpose: login without a password (/auth/pick), the "Switch to staff PIN login" button, the top Log out for management.

## C. Functionality protection
Delete is a soft delete: email, password and PIN are erased, the row and name stay, so lost and found and reports keep names (tested for lost and found).

## D. QA Army table
| Team | Result |
|---|---|
| Functional, API | FAIL: login length (I1). New rules held, also in parallel requests |
| Regression | 1 backend test fails (I1); see E |
| Security | FAIL with fixes: no login bypass, no other-hotel access, no return after delete |
| Database | PASS, two low findings |
| Performance | No slow path found by reading. Nothing measured |
| Code quality | FAIL: I1, stale docs |
| Integration | PASS: build and live update worked |
| Screens | FAIL: I2, I3, I4 |

## E. Automated tests
| Command | Result |
|---|---|
| pytest, all files in 3 parts | 459 passed, 1 failed (I1) |
| Playwright, desktop and phone, 96 tests | 94 passed, 2 timeouts; both passed in the rerun |
| Playwright hotel and guest specs on the live code | 29 of 30. "long prices ... small phone" failed once on desktop, then passed 12 of 12; cause not found |

The check-out date change (another session) was made during the full run; it is covered by the hotel and guest rerun only.

## F. and I. Open findings
| # | Level | Finding |
|---|---|---|
| I1 | High | api/auth.py:36 logins last 24 h, D-010 and the test say 12 h. Owner decides |
| I2 | Medium | Admin.tsx: a failed Delete shows its error far off screen |
| I3 | Medium | Hotel.tsx: the guest-limit error of the search is below a 1280x720 screen; it also stays after the numbers are fixed |
| I4 | Medium | Long names or emails make the Users page scroll sideways |
| I5 | Medium, older | Wrong passwords can keep a known account locked (only one admin) |
| I6 | Medium, older | The public link runs `next dev`; next.config.mjs trusts every ngrok subdomain |
| I7 | Medium | With HK_NO_LOGIN on, deleting that user turns the names screen off (off on the live app) |
| I8 | Medium, by reading | A cleaner whose login ended sees the email page after a refresh until the staff link is opened again |
| I9 | Low | A declined person cannot sign up again; 20 fake sign-ups fill the list |
| I10 | Low | "New password" and "Turn off" on the admin's own card can never work |
| I11 | Low | Sign-up page still says "admins"; port 8000 in docs is now 8003; api.zip must not be committed |
| I12 | Low | Two old admins can turn each other off at once (live has one admin); approve and delete at once can answer 404 |
| I13 | Low | No manager left: a front desk return request waits until a manager exists |
| I14 | Low, older | Website limit of 30 requests an hour is shared by all visitors; 5-try limit can be beaten by parallel guesses |

## J. Final recommendation
BLOCKED — ACTION REQUIRED (I1 needs the owner; I2 to I4 should be fixed first)
