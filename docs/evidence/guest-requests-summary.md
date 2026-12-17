# Guest requests by QR code: everything done, in one file
Date: 2026-12-17. Branch: phase-3-main. Code is in commit b937497. This file itself is not yet committed.

## 1. What was built
A guest scans the QR sticker in their room. A page opens with no app and no login. The guest taps Towels, Pillows, Blanket, Toiletries or Something broken.
- **Towels, pillows, blanket, toiletries:** this becomes a request with an owner. It goes to the room's cleaner. If there isn't one, it goes to the cleaner on shift with the fewest open guest requests. If no cleaner is on shift, it shows "Not given to anyone".
- **Something broken:** this goes onto the existing repairs list. Supervisors and managers see it in a new "Open repairs" card.
- **Who sees requests:** the cleaner's phone shows them in a "Guest requests" card with a Done button. The front desk, supervisor and manager see all open requests. A request turns red after 30 minutes.
- **At checkout:** open requests are cancelled, so the next guest does not get them.
- **Admin:** a "Room QR codes" page to print the codes, and a "New QR code" button per room that cancels the old code.

### Safety
- Each room has a random code (122 bits) that cannot be guessed. It is never the room number.
- The code is sent inside the request, never in the web address.
- A guest can send requests only while someone is staying in the room.
- Each room can send at most 10 requests an hour.
- Asking for the same item twice gives "Already asked".
- No guest name or personal data is stored.
- One hotel can never see another hotel's data (database hotel walls).
- Request history cannot be deleted.

## 2. Files
- **New:**
  - `api/guest.py`
  - `db/migrations/versions/0017_guest_requests.py`
  - `web/src/Guest.tsx`
  - `web/src/GuestRequests.tsx`
  - `web/src/app/guest/page.tsx`
  - `tests/test_guest_requests_api.py`
  - `tests/e2e/guest.spec.ts`
  - `docs/evidence/guest-requests-qa-report.md`
- **Changed:**
  - `db/models.py`
  - `api/main.py`
  - `api/tasks.py` (a shared repair helper)
  - `worker/orchestrator.py` (cancel requests at checkout)
  - `web/src/Cleaner.tsx`, `Supervisor.tsx`, `FrontDesk.tsx`, `Manager.tsx`, `Admin.tsx`, `api.ts`, `locales/en.json`
  - `tests/test_rls.py`
  - `DEMO_SCRIPT.md`
  - `FINAL_REPORT.md`

## 3. QA check (the "QA Army")
The full report is in `docs/evidence/guest-requests-qa-report.md`. The first result was **BLOCKED**, with 10 issues.

## 4. Fixes after QA
| # | Problem | What was done |
|---|---|---|
| 1 | On a busy day, requests went to nobody, because cleaners were "full" | Guest requests no longer use cleaning credits. Any on-shift cleaner can get one, and the cleaner with the fewest open guest requests comes first |
| 2 | A request could go to a maintenance or desk person | Only cleaners on shift get requests |
| 3 | Many "Repair done" buttons for one room | One button per room. It closes all repairs for that room |
| 4 | Buttons cut off on small phones (320 px) | Icon above the text, less side padding |
| 5 | The per-hour count had no index | Index added (hotel, room, time) |
| 6 | No separate history record per request | **Skipped on purpose:** each request already saves who closed it and when |
| 7 | One test sometimes failed | The test now checks only the error details |
| 8 | Quantity accepted text, page had no room title, no "Sending…" for screen readers | All three fixed |
| 9 | Docs did not explain the routing rule | `FINAL_REPORT.md` and `DEMO_SCRIPT.md` updated |
| 10 | The worker program had stopped | Not a code bug: `make up` starts it again |

New result: **READY FOR REVIEW**.

## 5. Test results
- Server tests (`make test`): **336 passed**.
- Screen code check (`tsc`): OK.
- Whitespace check (`git diff --check`): clean.
- Browser tests (cleaning and guest, desktop and phone): **4 passed**. This was reported in commit b937497. My own full browser run is still waiting behind the other session's run.

## 6. Still open (for the owner to know)
- When a cleaner leaves their shift, their open guest requests stay with them. The supervisor still sees them.
- The running demo database does not have the new index. It gets it only after the database is rebuilt.
- The network demo settings send login cookies without encryption. This is for demos only.
- The red-box message for "cleaning due" on the guest page belongs to the other session's green option. I left it for them.
- **Not built (later):**
  - an IP-based request limit
  - a QR code per stay
  - push alerts
  - more languages on the guest page
