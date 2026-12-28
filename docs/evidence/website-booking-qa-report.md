# QA Army report: hotel website prices, cancel rule, my booking, extras

Date: 2026-12-28. Branch: phase-3-main. Base: 4e60fe9. Scope: commit d1110bc (free-room search) plus the uncommitted work for docs/WEBSITE_BOOKING_PLAN.md.

## A. Task summary
Guests see free room types and prices, the cancel rule and extras before booking, and can see or cancel the booking with a private link. The admin sets the prices. The front desk sees and can cancel bookings.

## B. File changes
| File | Created / modified | Why |
|---|---|---|
| api/website.py | modified | Free rooms with prices, booking total, private link, cancel, front desk cancel |
| api/admin.py | modified | Admin reads and saves prices |
| db/models.py, db/migrations/versions/0024_website_my_booking.py | modified, created | Price, extras, cancel day, hashed code, cancelled time |
| web/src/Hotel.tsx, HotelShell.tsx, HotelPages.tsx, Hotel.module.css, app/hotel/booking/page.tsx | modified, last one created | Guest screens |
| web/src/WebsiteRequests.tsx, Admin.tsx, api.ts, locales/en.json | modified | Staff screens and words |
| docker-compose.yml, .env.example | modified | HK_SITE_URL for the link in the email |
| tests/test_website_api.py, tests/test_auth.py, tests/e2e/hotel, admin, nologin .spec.ts | modified | Tests |

No existing files or functionality were removed. Changed on purpose: Search shows results instead of opening the form.

## C. Functionality protection
428 backend tests passed on the base commit (own worktree) and all still pass. Bookings made before migration 0024 still hold their rooms (tested with old rows).

## D. QA Army table (six independent read-only reviewers, then fixes)
| # | Team | First result | After the fixes |
|---|---|---|---|
| 1 | Functional | FAIL: price could change unseen | Fixed and tested. Email link address still needs the owner |
| 2 | Regression | PASS, 428 → 441 | 447 passed |
| 3 | Security | PASS with fixes | New findings fixed, except those in I |
| 4 | API | FAIL (minor): damaged prices gave 500 | Fixed and tested |
| 5 | Database | FAIL: hidden cancellation, rollback | Fixed and tested |
| 6 | Performance | PASS: search 86-91 ms median (300 rooms, 10,000 bookings, before the fixes) | Not measured again |
| 7 | Code quality | FAIL | Listed bugs fixed; open notes in I |
| 8 | Integration | PASS | Build passes, live app updated |
| + | Screens | FAIL: cut prices and names on small phones, focus, announcements | Fixed; browser test at 320 px added |

The reviewers did not review the fixed code again; the fixes are covered by the tests in E.

## E. Automated tests
| Command | Before (4e60fe9) | After the fixes |
|---|---|---|
| pytest, all files, in 3 parts | 428 passed | 447 passed |
| web production build, tsc | not run on the base | pass |
| Browser: admin, hotel, nologin, frontdesk | not run on the base | 14 passed on desktop, 14 on phone |
| Browser: all other files | not run on the base | 25 passed on desktop, 25 on phone |
| Migration 0024 down and up with a cancelled booking | - | pass (scratch test, not in the repo) |

## F. Security findings
Fixed: hidden cancellation, damaged settings closing the site, lost trace of who pressed Done, link now stops 30 days after check-out.
Held up: private code (128 random bits, only a hash saved, not in logs), hotel walls, admin-only prices, no price from the client, CSRF, link address never taken from the request.

## G. Regression report
No old backend test lost. One old browser test (nologin) pressed "the second Admin button"; the new Website prices button took that place, so it now presses Users by name.

## H. Git
`git diff --check`: clean. Committed after this report on phase-3-main.

## I. Outstanding
| Severity | Item |
|---|---|
| High before other devices use it | Email link points to localhost until HK_SITE_URL is set in .env (owner) |
| High before real guest data (older) | No-login demo mode is open to the whole network |
| Medium before public use (older) | One visitor can book all free rooms with made-up emails; no limit per visitor |
| Medium before public use (older) | Guest names and emails are never deleted |
| Low | No per-visitor limit on the public read routes |
| Low | Nothing checks how many guests fit in a room |
| Low | "Today" in the date boxes is the guest's own day, not the hotel's |
| Low | A booking made at a sample price does not say so on the booking page |
| Low (older) | Doubled text size breaks the search bar and form layout; small number boxes in the search bar |
| Low (older) | The free-room query reads the whole bookings table; add an index when there are many |

## J. Recommendation
READY FOR APPROVAL as a demo with fake data. Before real guests: the "High" and "Medium" rows in I.

## Added after the review: My Booking page
A guest who lost the link types their email and gets new links (api/website.py `find_booking`, migration 0025, page /hotel/booking). The six reviewers did not see this part. It is covered by three backend tests and one browser test: same answer for every address, only the booker's address gets the email, 15 minutes between emails, the first link keeps working, broken mail, older bookings.

Final runs: 450 backend tests passed; web build passes; browser tests admin + hotel 12 passed on desktop and 12 on phone. The other browser files passed just before this addition and were not run again.
