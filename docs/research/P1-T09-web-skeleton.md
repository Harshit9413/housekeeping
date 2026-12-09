# P1-T09 Web app skeleton — research

Date: 2026-12-09. All sources accessed 2026-12-09.
Labels: **[OD]** the official docs or registry say it · **[OWN]** our own view · **Not verified** = could not confirm.
"fetched" = I opened the page. "snippet only" = I saw only a search result line.
Builds on docs/research/F-frontend.md (2026-12-07). Nothing here is decided. Changes are marked **Proposal — to decide**.

Method note: I had no command line in this session, so I did not run `npm view`.
Instead I opened the same data from the npm registry website (`https://registry.npmjs.org/<package>/latest`). That is the data `npm view` reads.

## 1. Versions today (npm registry, fetched 2026-12-09)

| Package | Latest | Licence | Needs (engines / peerDependencies [the other packages it expects]) |
|---|---|---|---|
| react | 19.3.1 | MIT | node >=0.10 |
| react-dom | 19.3.1 | MIT | react ^19.3.1 |
| @types/react | 19.3.3 | MIT | none |
| @types/react-dom | 19.3.0 | MIT | @types/react ^19.3.0 |
| typescript | 7.0.2 | Apache-2.0 | node >=16.20.0 |
| vite | **8.4.2** (F-frontend saw 8.4.1) | MIT | node ^20.19.0 or >=22.12.0 |
| @vitejs/plugin-react | 6.3.1 | MIT | vite ^8.0.0; node ^20.19.0 or >=22.12.0; Babel/compiler peers are optional |
| tailwindcss | 4.3.5 | MIT | none listed |
| @tailwindcss/vite | 4.3.5 | MIT | vite ^5.2.0, 6, 7 or 8 |
| i18next | 27.2.11 | MIT | node >=22; typescript ^5, 6 or 7 |
| react-i18next | 18.0.3 | MIT | node >=22; react >=18; i18next >=27.0.1; typescript optional |
| vite-plugin-pwa | 2.0.0 | MIT | node >=20.19.0; vite 3 to 8; workbox-build ^7.4.1; workbox-window ^7.4.1 |
| workbox-window | 7.4.1 | MIT | none listed |
| workbox-build | 7.4.1 | MIT | node >=20.0.0 (needed by vite-plugin-pwa) |
| react-router | 8.5.3 | MIT | **node >=22.22.0**; react and react-dom >=19.2.7 |

Sources: npm registry `https://registry.npmjs.org/<name>/latest` for each name above (fetched).

**TypeScript in the official template.** The create-vite `react-ts` template on the main branch pins `"typescript": "~7.0.2"`. It also lists vite ^8.4.1, @vitejs/plugin-react ^6.3.1, react ^19.3.1, @types/react ^19.3.3, @types/react-dom ^19.3.0, @types/node ^26.6.11 and oxlint ^1.96.0. Its build script is `tsc -b && vite build`. [OD] Source: vitejs/vite `packages/create-vite/template-react-ts/package.json`, https://raw.githubusercontent.com/vitejs/vite/main/packages/create-vite/template-react-ts/package.json (fetched).
- So F-frontend's open point "is TypeScript 7 OK?" is partly answered: the Vite team ships it in its own React template. [OD]
- `~7.0.2` means "7.0.x only" (patch updates, no 7.1). [OWN]

## 2. Node.js for Vite 8 — is Node 22 fine?

- Vite needs **Node.js 20.19+ or 22.12+**. [OD] Source: Vite "Getting Started", https://vite.dev/guide/ (fetched; page shows no update date). The vite 8.4.2 registry entry says the same (`^20.19.0 || >=22.12.0`) (fetched).
- i18next 27 and react-i18next 18 need Node 22 or newer. [OD] (registry, fetched)
- React Router 8.5.3 needs **Node 22.22.0 or newer**. [OD] (registry, fetched)
- **Answer:** yes. Host Node v22.23.4 passes every rule above. [OWN, from the numbers above]
- The `node:22-alpine` Docker image follows the newest 22.x. Its exact version today is **Not verified**. It must be 22.22.0 or newer if we add React Router. Check with `docker run --rm node:22-alpine node -v`. [OWN]

## 3. vite-plugin-pwa 2.x and Vite 8

- **Supported.** vite-plugin-pwa 2.0.0 lists vite `^8.0.0` in its peerDependencies. [OD] (registry, fetched)
- workbox-build and workbox-window 7.4.1 are needed peers. workbox-window must be added as a dev dependency for the React hook. [OD] Source: Vite PWA "React", https://vite-pwa-org.netlify.app/frameworks/react.html (fetched)
- Install: `npm install -D vite-plugin-pwa`. Add `VitePWA({...})` to `plugins` in vite.config. It makes the manifest, the service worker (background script that can serve the app offline) and the code that registers it. [OD] Source: Vite PWA "Getting Started", https://vite-pwa-org.netlify.app/guide/ (fetched)
- **"prompt" is the default `registerType`**, so it does not need to be set. Keep `cleanupOutdatedCaches` on (default). [OD] Source: "Prompt for new content refreshing", https://vite-pwa-org.netlify.app/guide/prompt-for-update.html (fetched)
- React: `import { useRegisterSW } from 'virtual:pwa-register/react'`. It gives `needRefresh`, `offlineReady` and `updateServiceWorker()`. Show a "New version — Reload / Later" bar when `needRefresh` is true. [OD] (React page above)
- TypeScript: add `vite-plugin-pwa/react` (or `vite-plugin-pwa/client`) to `compilerOptions.types` in tsconfig. [OD] (React page above)
- The service worker is made at build time. To test it in `vite` dev, set `devOptions: { enabled: true }`. [OD] (Getting Started page above)
- Minimum manifest: name, description, `theme_color`, icons 192×192 and 512×512. The app must be served over HTTPS. [OD] Source: "PWA Minimal Requirements", https://vite-pwa-org.netlify.app/guide/pwa-minimal-requirements.html (fetched)
- **[OWN]** The skeleton only needs the manifest + "prompt" service worker. Offline queue (Dexie) waits for the phone tasks.

## 4. Tailwind 4 with Vite (official steps)

1. `npm install tailwindcss @tailwindcss/vite`
2. In vite.config: `import tailwindcss from '@tailwindcss/vite'` and add `tailwindcss()` to `plugins`.
3. In the main CSS file: `@import "tailwindcss";`
[OD] Source: Tailwind "Installing with Vite", https://tailwindcss.com/docs/installation/using-vite (fetched)
- No `tailwind.config.js` and no PostCSS file are needed in these steps. [OD, same page]
- Reminder from F-frontend: Tailwind 4 needs Chrome 111+. [OD, see F-frontend §7]

## 5. Secure cookie on http://localhost, and the dev proxy

**Will a `Secure` cookie work on plain http in dev?**
- MDN: Secure cookies are sent only over https "(except on localhost)". "The https: requirements are ignored when the Secure attribute is set by localhost." [OD] Source: MDN "Set-Cookie", https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie (fetched; last modified 2026-09-01)
- MDN Secure Contexts: `http://localhost` is a secure context. Hosts in `127.0.0.0/8` (so `127.0.0.1`) and `::1` count as trustworthy too. [OD] Source: MDN "Secure contexts", https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts (fetched; last modified 2026-09-14)
- Firefox: accepts Secure cookies from localhost since Firefox 75. The bug talks only about "localhost", not 127.0.0.1. [OD] Source: Mozilla Bug 1618113, https://bugzilla.mozilla.org/show_bug.cgi?id=1618113 (fetched)
- Chrome and Firefox set and send Secure cookies on `http://localhost`; **Safari rejects them**. [Community report, 2023] Source: httpwg/http-extensions issue 2605, https://github.com/httpwg/http-extensions/issues/2605 (fetched)
- **Answer:** works in Chrome and Firefox on `http://localhost:5173`. For `http://127.0.0.1:5173` the rules say yes, but a browser test is **Not verified**. Safari on plain http: **no**. [OWN summary]
- **Phones on the hotel Wi-Fi** (e.g. `http://192.168.x.x:5173`) are **not** a secure context by the MDN rules. So the Secure cookie and the service worker will not work there without HTTPS. [OWN, inferred from MDN rules]

**One origin through the Vite proxy**
- `server.proxy` forwards any request whose path starts with a key (e.g. `/api`) to a `target`. Dev server only. It is built on `http-proxy-3`. [OD] Source: Vite "Server Options", https://vite.dev/config/server-options#server-proxy (fetched)
- In our compose setup the target would be `http://api:8000` (service name). We keep `/api` (no `rewrite`), because the API paths already start with `/api/v1`. [OWN]
- Does Set-Cookie pass through unchanged? The Vite page does not say. http-proxy-3 has `cookieDomainRewrite` and `cookiePathRewrite`; both default to `false` ("disable cookie rewriting"). [OD] Source: sagemathinc/http-proxy-3 README, https://github.com/sagemathinc/http-proxy-3 (fetched; MIT). So it is passed through as-is — that is an inference, **Not verified** by test.
- Our cookie has no Domain, so it is "host-only": it goes back only to the host the browser sees (localhost). [OD, MDN Set-Cookie]
- Path: Starlette's `set_cookie` default is `path="/"`, so the cookie is sent to every `/api/...` call. [OD] Source: encode/starlette `responses.py`, https://raw.githubusercontent.com/encode/starlette/master/starlette/responses.py (fetched). (Our code: api/auth.py line 94 does not override it.)
- SameSite: port does not count for "site", so `localhost:5173` and `localhost:8000` are the same site but different origins. [OD] Source: MDN "Site", https://developer.mozilla.org/en-US/docs/Glossary/Site (fetched). With the proxy the browser sees one origin, so no CORS setup is needed and SameSite=Strict is no issue. [OWN]

## 6. react-i18next minimal setup (v18 / i18next 27)

- Install `npm install react-i18next i18next`. [OD]
- `i18n.ts`: `i18n.use(initReactI18next).init({ resources: { en: { translation: {...} } }, lng: 'en', interpolation: { escapeValue: false } })`. [OD]
- Import `./i18n` once in `main.tsx` before rendering. In a component: `const { t } = useTranslation();` then `t('key')`. [OD]
- `escapeValue: false` is used because React already escapes text. `Suspense` is only needed when translations load from files over the network. [OD]
- Source: i18next "React — Getting started", https://www.i18next.com/react/getting-started (fetched; redirected from react.i18next.com; no date shown). The page does not mention v18 or i18next 27 changes; a "Migrating v17 to v18" guide exists but I did **not** open it (**Not verified**).
- **[OWN]** Bundle the English (and later Hindi or other) JSON in the app. No http backend, so no Suspense.

## 7. React Router — needed now?

- React Router 8.5.3 (MIT). Three modes: Declarative (`<BrowserRouter>`, `<Routes>`, `<Route>`, `<Link>`), Data (`createBrowserRouter`, loaders), Framework (Vite plugin). [OD] Source: React Router "Picking a Mode", https://reactrouter.com/start/modes (fetched)
- Setup size: declarative mode is one wrapper plus one route list. Two small dependencies (`cookie-es`, `@remix-run/route-pattern`). [OD registry] Bundle size in KB: **Not verified**.
- **[OWN] view:**
  - Without a router: after `/auth/me`, show the screen for the role (manager, supervisor, front desk, admin, staff, maintenance). Fewer packages, nothing to learn. But: no web address per screen, the browser Back button leaves the app, and no bookmark or link to one room.
  - With a router: each screen gets its own address (e.g. `/rooms/412`). Back button and refresh work. Cost: one package, and Node >=22.22.0 in Docker.
  - Skeleton (P1-T09) has one login page and one "who am I" page per role. No router is needed yet. Add declarative React Router when the second screen per role arrives (Phase 2/3).

## What we copy / What we avoid / Still unknown

- **Copy:** the create-vite `react-ts` template versions (incl. TypeScript ~7.0.2); Tailwind's 3 official steps; vite-plugin-pwa default "prompt" mode with `useRegisterSW`; Vite `server.proxy` for `/api` so the browser sees one origin. All MIT/Apache-2.0.
- **Avoid:** CORS setup in dev (the proxy makes it needless); opening dev on a LAN IP or Safari and expecting login to work; adding a router before there is more than one screen per role.
- **Still unknown:** exact Node version inside `node:22-alpine`; a real browser test of the Secure cookie on `127.0.0.1` and through the proxy; React Router bundle size; react-i18next v17→v18 changes.

## Open questions

1. Should the owner open dev at `http://localhost:5173` (best supported) instead of `http://127.0.0.1:5173`? Compose can still bind to 127.0.0.1.
2. How will phones be tested? A LAN IP is not secure, so login and the service worker fail without HTTPS (tunnel or a local certificate).
3. Do any staff use iPhones/Safari? Safari refuses Secure cookies on plain http, even on localhost.

## Proposal — to decide

- P-T09-1: Pin the template versions in section 1 (vite 8.4.2, TypeScript ~7.0.2, plugin-react 6.3.1).
- P-T09-2: Dev uses Vite `server.proxy` `/api` → `http://api:8000`; open the app at `http://localhost:5173`.
- P-T09-3: Show one screen per role from `/auth/me` without a router in P1-T09; add React Router (declarative) later.
- P-T09-4: PWA in the skeleton = manifest + service worker with default "prompt" update bar; no offline queue yet.
- P-T09-5: Check `node:22-alpine` gives Node >=22.22.0 (or pin a `node:22.x-alpine` tag) before adding React Router.

## Checked after the research (2026-12-09)

- Node inside `node:22-alpine`: ran `docker run --rm node:22-alpine node --version` → **v22.23.5**. This meets Vite (22.12+), i18next (22+) and React Router (22.22.0+). [OWN, run locally]
