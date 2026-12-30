# Routing, login and API address check (2026-12-30)

## Staff addresses
"Current" is what happened before the fix when logged out. "Result" is after the fix.

| Route | Page | Login | Current | Expected | Result |
|---|---|---|---|---|---|
| `/` | Staff login | No | Opened `/hotel` | Always the login | Pass |
| `/login` | Login | No | Login; own start page when logged in | Always the login | Pass |
| `/signup` | Sign up | No | Sign up | Same; own start page when logged in | Pass |
| `/manager` | Manager: start page | Manager | Login shown at this address | `/login`, then back here | Pass |
| `/manager/dashboard` | Manager: dashboard | Manager | Login shown at this address | `/login`, then back here | Pass |
| `/manager/rooms` | Manager: rooms | Manager | Login shown at this address | `/login`, then back here | Pass |
| `/manager/guest-requests` | Manager: guest requests | Manager | Login shown at this address | `/login`, then back here | Pass |
| `/manager/repairs` | Manager: repairs | Manager | Login shown at this address | `/login`, then back here | Pass |
| `/manager/linen` | Manager: linen | Manager | Login shown at this address | `/login`, then back here | Pass |
| `/manager/lost-and-found` | Manager: lost and found | Manager | Login shown at this address | `/login`, then back here | Pass |
| `/manager/daily-report` | Manager: daily report | Manager | Login shown at this address | `/login`, then back here | Pass |
| `/manager/profile` | Manager: profile | Manager | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor` | Supervisor: start page | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/board` | Supervisor: board | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/assign` | Supervisor: assign | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/inspections` | Supervisor: inspections | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/room-changes` | Supervisor: room changes | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/guest-requests` | Supervisor: guest requests | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/repairs` | Supervisor: repairs | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/linen` | Supervisor: linen | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/lost-and-found` | Supervisor: lost and found | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/daily-report` | Supervisor: daily report | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/supervisor/profile` | Supervisor: profile | Supervisor | Login shown at this address | `/login`, then back here | Pass |
| `/front-desk` | Front desk: start page | Front desk | Login shown at this address | `/login`, then back here | Pass |
| `/front-desk/rooms` | Front desk: rooms | Front desk | Login shown at this address | `/login`, then back here | Pass |
| `/front-desk/guest-requests` | Front desk: guest requests | Front desk | Login shown at this address | `/login`, then back here | Pass |
| `/front-desk/website` | Front desk: website | Front desk | Login shown at this address | `/login`, then back here | Pass |
| `/front-desk/minibar` | Front desk: minibar | Front desk | Login shown at this address | `/login`, then back here | Pass |
| `/front-desk/lost-and-found` | Front desk: lost and found | Front desk | Login shown at this address | `/login`, then back here | Pass |
| `/front-desk/profile` | Front desk: profile | Front desk | Login shown at this address | `/login`, then back here | Pass |
| `/admin` | Admin: start page | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/admin/hotel` | Admin: hotel | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/admin/website` | Admin: website | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/admin/users` | Admin: users | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/admin/rooms` | Admin: rooms | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/admin/rules` | Admin: rules | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/admin/checklist` | Admin: checklist | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/admin/lost-and-found` | Admin: lost and found | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/admin/qr-codes` | Admin: qr codes | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/admin/profile` | Admin: profile | Admin | Login shown at this address | `/login`, then back here | Pass |
| `/cleaner` | Room attendant: start page | Room attendant | Login shown at this address | `/login`, then back here | Pass |
| `/maintenance` | Maintenance: start page | Maintenance | Login shown at this address | `/login`, then back here | Pass |
| any other address | - | - | 404 | 404 | Pass |

## Guest addresses (no login, not changed)
`/hotel`, `/hotel/rooms`, `/hotel/amenities`, `/hotel/restaurant`, `/hotel/gallery`, `/hotel/contact`, `/hotel/booking`, `/guest`: all open on the public link.

## Causes
1. `web/src/app/page.tsx` always sent `/` to `/hotel`.
2. `App.tsx` showed the login without changing the address.
3. `RoleHome.tsx` moved a person from another role's page to their own start page without a message.
4. Nothing reacted when the server answered 401 on an open page.
5. `HK_SITE_URL` was `http://localhost:5173`, so links in booking emails did not work for guests.

`/login` opening `/admin` happened only when Admin was already logged in. Changed later the same day, see below.

## Files changed
- `web/src/app/page.tsx`, `App.tsx`, `RoleHome.tsx`, `api.ts`, `pages.ts`, `locales/en.json`: the fixes above. `next` accepts only a page of the person's own role.
- `tests/e2e/urls.spec.ts`: address tests. `tests/e2e/nologin.spec.ts`: its pretend login now also answers `/auth/me`.
- `docker-compose.override.yml` (not in git): `HK_SITE_URL` is the public link.
- `CLAUDE.md`, `DEMO_SCRIPT.md`: port 8003, main address.

## API
94 routes: 78 need a login, 16 are public on purpose. Every API address used by the web app was compared with the backend; none is missing. All calls are relative (`/api/v1`), so there is no fixed host, port or CORS setting in the app.

## Tests
- Backend: 481 passed. After that only web and browser-test files changed.
- Browser: first full run 103 passed, 7 failed. Cause: my change delayed the start screen (cleaner heading lost focus), and one test's pretend login was incomplete. After the fix every spec was run again: 110 passed (55 desktop, 55 phone).
- Production build and type check: passed.
- Public link: 39 staff addresses logged out, 8 guest addresses, 14 protected API addresses answered 401. Logged-in moves were checked there with a pretend admin login in the test browser only.

## Not checked
- A real login on the live site. Real logins were tested on throwaway copies.
- A login reaching its real 24-hour end. Expiry in the browser was tested by logging out elsewhere.
- A real booking email with the new link.

## Update, 14:35: `/` and `/login` always show the login
**Reported:** `/` and `/login` opened Front Desk.
**Seen in the browser:** the server answers 200 with no redirect. `RoleHome.tsx` then changed the address in the browser to the start page of the logged-in person. No last visited page is stored; there is no middleware, catch-all redirect or service worker on the live site.
**Now:** both addresses always show the login. (A box "You are logged in as ... / Open my page" was there until 14:41; removed at the user's request.) Another role's page has "Log in as someone else", which returns to that page after the login. The staff phone link (`?hotel=`) still opens the page of a cleaner who is logged in.
**Files:** `App.tsx`, `RoleHome.tsx`, `Login.tsx`, `app/page.tsx`, `locales/en.json`, `tests/e2e/urls.spec.ts`.
**Tests:** 124 of 126 browser tests passed. The other 2 (one test, desktop and phone) check a new "page not found" page that was not in this build. Public link: all 6 roles checked with a pretend login in the test browser only.
**Limit:** a new tab starts with the browser's latest login. A tab that never logged in itself follows that login too, so after someone else logs in, it can show "You cannot open this page" on refresh.
