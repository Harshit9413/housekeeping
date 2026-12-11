# Per-tab dev sessions (Manager, Supervisor, Cleaner logged in at the same time) — research

Date: 2026-12-10
Status: research only. The plan at the end is **Proposal — owner to approve**. No code changed.

Labels: **[OD]** = an official doc or spec says it. **[OWN]** = my own view or my own test.
"fetched" = I opened the page. "snippet only" = I only saw a search summary.

## The question in easy words

The owner wants 3 browser tabs open at once: Manager, Supervisor, Cleaner. Each must stay logged in. Logging in on one tab must not log out the others. Development only. Production login must not change.

## What the code does today [OWN, read from the code]

- Login gives one cookie (a small login ticket the browser keeps) named `hk_session`, 12 hours (D-010, docs/API_SPEC.md).
- Set in api/auth.py:94: `httponly=True, secure=True, samesite="strict"`, **no Domain** attribute.
- Every protected route reads that cookie through `require(*roles)` (api/auth.py:110). Wrong role → 403.
- Live updates (SSE) also use the cookie, because EventSource cannot send headers (API_SPEC line 72).
- The web page calls `/api/v1/...` on its own address (web/src/api.ts, `credentials: 'same-origin'`). The Next.js dev server passes it on to the API (web/next.config.mjs rewrite).

**Why tabs clash today:** all tabs open `localhost:5173`. A browser keeps one cookie per name per host. The last login wins. On 2026-12-10 a PIN login replaced the manager cookie, and then "Guest checked out" (`POST /rooms/{id}/checkout`, `require("manager")`, api/tasks.py:168) returned 403. Not a code bug.

## Facts from sources

1. Cookies are separated by **host name**, not by port. "Cookies for a given host are shared across all the ports on that host." [OD]
   RFC 6265 §8.5, https://www.rfc-editor.org/rfc/rfc6265#section-8.5 — fetched.
2. If the Domain attribute is left out, the cookie goes "only to the origin server" (a host-only cookie). [OD]
   RFC 6265 §4.1.2.3, same RFC — fetched. MDN Set-Cookie also calls it a "host-only cookie": https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie — fetched.
3. Any name ending in `.localhost` always points to your own computer (loopback). [OD]
   RFC 6761 §6.3, https://www.rfc-editor.org/rfc/rfc6761#section-6.3 — fetched.
4. Browsers treat "a host value ending with `.localhost`" as a secure context. [OD]
   MDN Secure Contexts, https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts — fetched.
5. "The `https:` requirements are ignored when the `Secure` attribute is set by localhost", so our `secure=True` cookie still works over plain http there. [OD]
   MDN Set-Cookie (above) — fetched.

## My own test (2026-12-10) [OWN]

- A tiny test server set `hk_session=<host>; Secure; HttpOnly; SameSite=Strict`. Playwright Chromium, **one** browser, opened 5 hosts: manager.localhost, supervisor.localhost, cleaner.localhost, localhost, 127.0.0.1. Each host got back **only its own** cookie.
- The real app at http://manager.localhost:5173 loaded, its code ran and its login call reached the API (a fake login got the expected 401). No cross-site block.
- curl to manager/supervisor/cleaner.localhost:5173: page, JS file and `/api/v1/health` all returned 200.

## Options

| Option | What changes | Verdict |
|---|---|---|
| **A. One host name per role** (`manager.localhost`, `supervisor.localhost`, `cleaner.localhost`) | Nothing in login or API code. Just open different addresses. | **Chosen.** Zero risk to production. |
| B. Login ticket kept per tab (sessionStorage + a header) | Rewrite login, every API call and SSE (EventSource cannot send headers). | Rejected: big login change (Major), changes production. |
| C. One cookie name per role (`hk_session_manager` …) | Change login and `require()`. | Rejected: Major, and two cleaners in two tabs would still clash. |
| D. Browser profiles / incognito windows | Nothing. | Works, but clumsy: separate windows, not tabs. Kept as a backup tip. |

## Limits [OWN]

- Two tabs on the **same** host still share one login (e.g. two cleaners). Use a fourth name, e.g. `cleaner2.localhost`.
- Chrome and Firefox resolve `*.localhost` by themselves. Other tools (curl, some older browsers) may not; curl worked here.
- Production is untouched: it uses one real domain and the same cookie.
