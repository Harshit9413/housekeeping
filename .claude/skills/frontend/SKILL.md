---
name: frontend
description: Frontend rules for this housekeeping project — React + Next.js PWA (every page in Next.js), Tailwind 4, i18n for every string, 48dp touch targets, offline outbox with Dexie, SSE live board, role-based screens, phone and desktop. Use this whenever you build or change a screen, component, string, offline action or live update in this repo, even a button label, because cleaners use cheap phones with weak signal.
---

# Frontend

Full detail: **docs/UI_SPEC.md** (screens per role), docs/PERMISSIONS.md, docs/TECH_STACK.md. Research: docs/research/F-frontend.md.

## Versions (checked 2026-12-07)

Tailwind 4.3.5 (needs Chrome 111 or newer) · i18next 27.2.11 · react-i18next 18.0.3 · dexie 4.4.7 · next 16.5.1 · @axe-core/playwright 4.14.1.
**TypeScript:** 7.0.2; verified with the Next.js build (D-029). Exact versions of everything: docs/TECH_STACK.md.

Check official docs and npm before adding a package; write version + date in docs/TECH_STACK.md (D-002).

## Rules

0. **Every page uses Next.js** (owner rule, D-029). Build each new screen inside `web/src/app/` (App Router). No Vite, no second frontend tool, no plain HTML pages. The build is a static export (`output: 'export'`): no server-only features (no API routes, no server actions, no middleware); the API stays in FastAPI.
1. **Every string in the i18n files.** No text in components. Why: a second language is planned (M10, plan §10 decision 6).
2. **Touch targets at least 48 dp** on phone screens. Why: gloves, wet hands, quick taps (WCAG 2.5.8, Android guidance).
3. **Role-based screens.** Each role sees only its screens (docs/UI_SPEC.md). The server still checks every action; hiding a button is not security.
4. **Front Desk can view and send a rush request only.** No status change.
5. **Never show "Ready" unless the server said so.** The client never calculates readiness. Why: only agent #4 sets it.
6. **Live updates with SSE** using the login cookie. Screens update within 5 s.
7. **No hidden scores, no GPS, no tracking.** Staff see only their own task list and times (PI-09 proposal). The performance formula is always shown.
8. **Camera screen** shows "rooms only, never people". No ID photos anywhere.
9. **No browser SpeechRecognition** (it sends audio to Google/Apple).
10. **Never put translated text or server text into HTML.** No `dangerouslySetInnerHTML`, no `<Trans>` with HTML on. Why: a bad string would run as code in the page (security review, P1-T09).

## Offline (cleaner phones)

- Save every action first in a **Dexie outbox** with a client UUID and the room version the phone saw.
- Send when online. The server dedupes on the UUID.
- If the room version changed meanwhile, it is a **clash**. Follow the one merged rule in docs/ROOM_STATES.md (D-006 O5); the clock detail is open (PI-05). Every clash is shown to the supervisor.
- Show the user clearly: "saved on phone", "sent", "needs supervisor".
- PWA via the hand-written service worker `web/sw.js` (D-029) so the app opens without signal. It never stores `/api` answers.

## Accessibility

- Run axe in Playwright; **serious or critical = fail**.
- Labels on every input; colour is never the only signal (add text or an icon to status colours).

## Tests you must have

Every screen you touch gets a Playwright test at **desktop and phone** size, with an evidence screenshot (see `testing-playwright`). Offline flows use `context.setOffline(true)`.

Use superpowers `brainstorming` before a new screen design, and `verification-before-completion` with a screenshot before saying a screen works.
