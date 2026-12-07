# F. Frontend: phone app (PWA), offline, live updates, languages, accessibility

**Plain summary (5 lines)**
1. The planned tools (React, TypeScript, Vite, Tailwind, i18next, vite-plugin-pwa) are all free, open-source and actively released.
2. "Offline" must be built by us: store each action on the phone first, then send it. Automatic background sending does not work on iPhone or Firefox.
3. For live screens, use SSE (a one-way live feed from server to browser), not WebSockets. It is simpler and is enough for "update within 5 seconds".
4. Buttons should be at least 48×48 (Android advice). The web accessibility rule (WCAG 2.2) asks for at least 24×24. Use 48.
5. Tailwind 4 needs Chrome 111 or newer. We must check which cheap Android phones the hotel actually uses.

Labels: **[VP]** Verified production use · **[OD]** Officially documented capability · **[EXP]** Experimental · **[COM]** Community · **[OWN]** Own recommendation · **Not verified** = no evidence found.
Sources are numbered [S1]…; the list is at the end. All were accessed **2026-12-07**.
Nothing here changes plan v2. Every change is marked **Proposal — to decide**.

---

## 1. Current stable versions (checked 2026-12-07)

| Package | Version | Released | Licence | Label |
|---|---|---|---|---|
| react | 19.3.1 | 2026-10-14 | MIT | [OD] [S1] |
| typescript | 7.0.2 | 2026-07-08 | Apache-2.0 | [OD] [S1] |
| vite | 8.4.1 | 2026-12-02 | MIT | [OD] [S1] |
| tailwindcss | 4.3.5 | 2026-11-06 | MIT | [OD] [S1] |
| i18next | 27.2.11 | 2026-12-04 | MIT | [OD] [S1] |
| react-i18next | 18.0.3 | 2026-11-19 | MIT | [OD] [S1] |
| vite-plugin-pwa | 2.0.0 | 2026-10-03 | MIT | [OD] [S1][S2] |
| workbox-window | 7.4.1 | 2026-05-04 | MIT | [OD] [S1] |
| dexie (IndexedDB helper, the phone's built-in database) | 4.4.7 | 2026-10-19 | Apache-2.0 | [OD] [S1][S3] |

Notes:
- **TypeScript 7.0** is new. Whether every Vite/React plugin works with it is **Not verified**. **[OWN] Proposal — to decide:** pin TypeScript to the newest version the Vite React template ships with, and only move to 7.x once `npm run build` passes. [S1]
- The minimum Node.js version for Vite 8 was not checked in this pass (**Not verified**). Check the Vite release notes before setup.

## 2. PWA (installable web app) with vite-plugin-pwa

- vite-plugin-pwa creates the web app manifest, creates the service worker (a small script that runs in the background and can serve the app with no network), and creates the code that registers it. It uses Google's Workbox library. **[OD]** [S4]
- It supports an "auto update" mode (`registerType: 'autoUpdate'`) and a "prompt for update" mode. **[OD]** [S4]
- **[OWN] Proposal — to decide:** use "prompt for update" for the staff app. A cleaner in the middle of a checklist should not have the page reload under them.

## 3. Offline-first sync and the clash rule (PI-05)

What the browser gives us:
- **Background Sync** (sending queued actions after the signal returns, even with the app closed) is **not supported** on Safari/iOS or Firefox. Global support is about 79%. **[OD]** [S5]
- Workbox's queue replays stored requests when the service worker starts up again. **[OD]** [S6]
- Safari may delete stored website data under its storage rules. **[OD]** [S7]
- RxDB's IndexedDB storage is a paid feature. **[OD]** [S8]

**[OWN] Proposal — to decide** (matches report P10):
1. Every phone action (start room, tick checklist item, finish, photo) is first saved in a Dexie "outbox" table on the phone.
2. Each action gets an ID made on the phone (a UUID). The server ignores an ID it has already seen. This makes resending safe (idempotent: doing it twice has the same effect as once).
3. The app sends the outbox when it opens, when it regains focus, when the network comes back, and on a timer. It does not rely on Background Sync, because of [S5].
4. Each room record has a version number. The phone sends the version it last saw.
   - If the server's version is newer, that is a clash.
   - Then the PI-05 time rule decides the order: use the phone's action time only if it is within a small window of server time, otherwise use the server's receive time.
   - Every clash is shown to the supervisor (plan §7).
5. The phone screen shows a clear "Not sent yet (3)" badge, so staff know what is waiting.

- Sync engines (PowerSync, ElectricSQL) were skipped as too heavy for a POC. **[OWN]** [S1]
- Plan issue: PI-05 (phone time window) and report P10 (version numbers) are two parts of one rule. They should be decided together (see open questions).

## 4. Live updates: SSE vs WebSocket

| | SSE (Server-Sent Events) | WebSocket |
|---|---|---|
| Direction | Server → browser only | Both ways |
| Reconnects by itself | Yes, built into the browser's EventSource [S9] | No, we must write it |
| FastAPI support | Documented, including `Last-Event-ID` for resuming [S10] | Documented |
| Custom login header | Native EventSource cannot send custom headers; use a cookie session [S9] | Possible |
| Connection limit | Only 6 per browser per site on HTTP/1.1; much higher on HTTP/2 [S9] | Not limited the same way |

- The phone sends its actions with normal HTTP requests anyway, so a two-way channel is not needed. **[OWN]**
- Postgres NOTIFY (a "something changed" signal from the database) is sent only after a commit, must be under 8,000 bytes, and is lost if no one is listening. **[OD]** [S11]
- So NOTIFY should only wake the screen, and the screen then re-reads the data. **[OWN]**
- Free Cloudflare Quick Tunnels do not support SSE. A named tunnel is needed for the demo. **[OD]** [S12]
- **[OWN] Proposal — to decide:** SSE for all live screens. Use a cookie session so EventSource can log in. Serve over HTTP/2 (or keep one SSE stream per tab) because of the 6-connection limit.

## 5. Languages (i18next) and one Indian language

- i18next picks plural forms using the browser's `Intl.PluralRules`, with keys such as `item_one` and `item_other`. **[OD]** [S13]
- If `Intl.PluralRules` is missing, only `_one` and `_other` work. **[OD]** [S13]
- From v27.1.0, a missing plural form falls back to the same language's `_other` before trying another language. **[OD]** [S13]
- Plan §6 already says all screen text lives in translation files and times are shown in the hotel's time zone. [Plan §6]
- **[OWN] Proposal — to decide (plan §10 decision 6):** Hindi as the second language. Reasons:
  - Hindi speech models exist (Vosk Hindi, report P14).
  - Hindi uses Devanagari script, which tests font and line-height problems early.
  - **The owner must confirm the language the real staff read.** It may be another language (for example Marathi, Tamil or Bengali).
- Whether low-end Android phones show Devanagari correctly with the default system font is **Not verified**. Check it on a real phone.
- **[OWN]:** use icons with words (not words alone), and keep the text short, because staff may read the second language better than English.

## 6. Accessibility and big touch targets

| Rule | Size | Source | Label |
|---|---|---|---|
| WCAG 2.2 SC 2.5.8 Target Size (Minimum), level AA | at least 24×24 CSS pixels (with exceptions for spacing, inline text, etc.) | [S14] | [OD] |
| WCAG 2.5.5 Target Size (Enhanced) | 44×44 CSS pixels | [S14] | [OD] |
| Android accessibility guide | at least 48dp × 48dp touch target; "larger is even better" | [S15] | [OD] |
| Android text contrast | at least 4.5:1 for normal text, 3:1 for large text | [S15] | [OD] |

**[OWN] Proposal — to decide** (staff and maintenance apps):
- Main buttons at least 48×48 CSS px, and full width for main actions ("Start", "Done").
- One main action per screen.
- Text contrast at least 4.5:1.
- Every icon button has a text label for screen readers.
- Check every screen with `@axe-core/playwright` in the phone-size test project (see G-testing.md).

## 7. Tailwind CSS 4 and cheap Android phones

- Tailwind 4 is designed and tested for **Chrome 111+, Safari 16.4+, Firefox 128+** (all from 2023–2024). **[OD]** [S16]
- Some Tailwind features need even newer browsers (for example `field-sizing`, `@starting-style`). **[OD]** [S16]
- Plan §8 asks for "a low-end Android phone on a slow connection", but it does not name a phone or an Android/Chrome version. **Not verified** whether target staff phones run Chrome 111+.
- **[OWN] Proposal — to decide:**
  - Define one reference phone (for example the oldest phone hotel staff actually use).
  - If its Chrome is older than 111, use Tailwind 3.4 or plain CSS.
  - Test with Playwright's phone size plus network throttling.

## 8. Performance on slow connections

- **[OWN]:**
  - Keep the staff app bundle small: no chart libraries in the staff app.
  - Resize photos on the phone before upload (the server also resizes, per plan §6).
  - Cache the app shell with the service worker.
- A size budget (for example "first load under X KB") is not in the plan. It should be set in Phase 3. **Not verified** what number is right; measure on the reference phone.

---

## Open questions / plan issues found

1. **Reference phone not defined.** Plan §8 says "low-end Android phone" but gives no model or Chrome version. Tailwind 4 needs Chrome 111+. *(Proposal — to decide)*
2. **PI-05 and P10 overlap.** The phone-time window (PI-05) and version numbers (P10) should be one written rule in a single doc (e.g. OFFLINE_SYNC.md). How big is "a small window" (for example 2 minutes)? *(Proposal — to decide)*
3. **SSE login.** Native EventSource cannot send an Authorization header. That favours cookie sessions for both web and PIN phones. This touches the login design (I-security-privacy.md §2).
4. **Second language** (plan §10 decision 6) is still open. Hindi is suggested, not decided.
5. **TypeScript 7** compatibility with the tool chain is Not verified.
6. **iPhone users.** If any staff use iPhones, offline sending works only while the app is open (no Background Sync), and push notifications need the app added to the Home Screen [S17]. Does the POC need iPhone support?
7. **Photo upload when offline.** Photos are large. Plan §7 does not say whether a room can be "finished" offline while its photos are still waiting to upload. Proposal: allow it, and mark the room "photos pending" so inspection waits. *(Proposal — to decide)*

## Sources (all accessed 2026-12-07)

| # | Title | URL |
|---|---|---|
| S1 | Research note: backend stack and hosting (npm registry checks) | /home/harshit-jangid/research_notes/Housekeeping multi agent platform design/backend_stack_and_hosting.md |
| S2 | vite-pwa/vite-plugin-pwa (GitHub, MIT, v2.0.0 2026-10-03) | https://github.com/vite-pwa/vite-plugin-pwa |
| S3 | dexie/Dexie.js (GitHub, Apache-2.0, v4.4.7) | https://github.com/dexie/Dexie.js |
| S4 | Vite PWA guide | https://vite-pwa-org.netlify.app/guide/ |
| S5 | Can I use: Background Sync | https://caniuse.com/background-sync |
| S6 | Workbox background sync | https://developer.chrome.com/docs/workbox/modules/workbox-background-sync |
| S7 | WebKit: Updates to storage policy | https://webkit.org/blog/14403/updates-to-storage-policy/ |
| S8 | RxDB premium | https://rxdb.info/premium/ |
| S9 | MDN: EventSource | https://developer.mozilla.org/en-US/docs/Web/API/EventSource |
| S10 | FastAPI: Server-Sent Events | https://fastapi.tiangolo.com/tutorial/server-sent-events/ |
| S11 | PostgreSQL: NOTIFY | https://www.postgresql.org/docs/current/sql-notify.html |
| S12 | Cloudflare Quick Tunnels (trycloudflare) | https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/ |
| S13 | i18next: Plurals | https://www.i18next.com/translation-function/plurals |
| S14 | W3C: Understanding SC 2.5.8 Target Size (Minimum) | https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html |
| S15 | Android Developers: Make apps more accessible | https://developer.android.com/guide/topics/ui/accessibility/apps |
| S16 | Tailwind CSS: Compatibility | https://tailwindcss.com/docs/compatibility |
| S17 | WebKit: Web Push for web apps on iOS and iPadOS | https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/ |
