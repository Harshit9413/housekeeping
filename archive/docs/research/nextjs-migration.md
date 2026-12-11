# Moving the web app (web/) from Vite to Next.js — research

Date: 2026-12-10. All sources accessed 2026-12-10.
Labels: **[OD]** the official docs, registry or source code say it · **[OWN]** our own view · **Not verified** = could not confirm.
"fetched" = I opened the page. "snippet only" = I saw only a search result line.
The owner has decided to move to Next.js. This file does not argue for or against that. It gives facts for a safe plan.
Nothing here changes the plan by itself. Changes are marked **Proposal — to decide**.

Method note: I had no command line, so I did not run `npm view`. I opened the same data from the npm registry website (`https://registry.npmjs.org/<package>/latest`).

What we have today (read from the repo): React 19.3.1, TypeScript 7.0.2, Vite 8.4.2, Tailwind 4.3.5 via `@tailwindcss/vite`, i18next 27.2.11 and react-i18next 18.0.3, vite-plugin-pwa 2.0.0 and workbox-window 7.4.1. The Vite dev server listens on 0.0.0.0:5173. It forwards `/api` to FastAPI (D-018), so the browser sees one address (one "origin") and the HttpOnly login cookie works. There is one screen, with no router.

## 1. Versions and minimums

| Package | Latest (2026-12-10) | Licence | Needs |
|---|---|---|---|
| next | **16.5.1** | MIT | node >=20.9.0; react and react-dom ^18.2.0 or ^19.0.0 |
| @serwist/next | 9.6.0 | MIT | node >=18; next >=14; react >=18; typescript >=5 (optional) |
| next-pwa | 5.6.0 | MIT | next >=9.0.0 (webpack based) |
| @tailwindcss/turbopack | 4.3.5 | MIT | — |
| @tailwindcss/postcss | 4.3.5 | MIT | postcss ^8.5.25 |
| postcss | 8.5.34 | MIT | — |

Source: npm registry `/latest` for each name (fetched).

- Next.js 16.5 was announced on 2026-12-02. It brings faster Turbopack builds and `next build --analyze`. Its new experimental Go route handlers and Go proxy do not work with static export. [OD] (Next.js 16.5 blog, fetched)
- Minimum Node.js is 20.9. Our Docker image `node:22-alpine` (v22.23.5, D-018) is fine. [OD] (Installation docs, fetched)
- Supported browsers: Chrome, Edge and Firefox 111+, Safari 16.4+. [OD] (Installation docs). [OWN] Very old cheap Android phones with an old Chrome may fail. Check the hotel's phones.
- The App Router (the newer `app/` folder system) uses its own built-in copy of React (a "canary", meaning a pre-release build). The older Pages Router uses the React in package.json. [OD] (Installation docs)
- TypeScript: the minimum is 5.1. The docs have a section "Using TypeScript 7". TypeScript 7 has no JavaScript compiler API (the code interface other tools call), so Next.js runs the project's own `tsc` command instead. You install `typescript@^7`. No extra setting is needed. [OD] (TypeScript config docs, lastUpdated 2026-12-01, fetched)
  - Side effects: errors appear in raw `tsc` format, and the check covers the whole tsconfig project. [OD]
  - The `useTypeScriptCli` option is experimental and on by default. Turning it off with TypeScript 7 makes `next build` stop. [OD] (useTypeScriptCli docs, lastUpdated 2026-08-03, fetched). The 16.4.0 docs called it opt-in (snippet only), so this changed recently.
- `next dev` and `next build` use Turbopack (Next's own fast bundler, the tool that packs code for the browser) by default. `--webpack` switches back to the older bundler. [OD] (CLI docs, lastUpdated 2026-12-04, fetched)
- `create-next-app` turns on **Cache Components** by default. Static export does not support it, so it must be off. [OD] (Installation docs + Static Exports guide)
- Since Next 16, `next build` no longer runs the linter. [OD] (Installation docs)

## 2. Static export (`output: 'export'`) — a pure client app with no Node server

Source: "Static Exports" guide, lastUpdated 2026-12-02 (fetched).

- With `output: 'export'`, `next build` writes plain HTML, CSS and JS files to an `out/` folder. Any static web server can serve them. No Node.js server is needed in production. [OD]
- It can work as a single-page app (SPA: one page that changes on screen without full reloads). [OD]
- Supported: Server Components (they run once at build time), Client Components that fetch data in the browser, GET route handlers marked `force-static`, and `next/image` with a custom loader only. [OD]
- Client Components are also pre-rendered at build time. So browser-only things (`window`, `localStorage`, `navigator`, IndexedDB/Dexie) must only be used inside `useEffect` (code that runs after the page shows in the browser). [OD]
- **Not supported:** rewrites, redirects, headers, Proxy (the new name for "middleware"), Server Actions, cookies() on the server, route handlers that read the request, ISR (re-building pages on the server), default image optimisation, Draft Mode, intercepting routes, and dynamic routes without `generateStaticParams`. The guide says using these in `next dev` "will result in an error". [OD]
- Next's own built-in `i18n` setting (its routing for languages) throws an error with `output: 'export'`. [OD] (Next.js source `packages/next/src/server/config.ts`, canary branch, fetched). This is not the same thing as i18next.
- The guide shows an nginx example that serves `about.html` for `/about`. [OD] Options: `trailingSlash`, `skipTrailingSlashRedirect`, `distDir`. [OD]
- **App Router vs Pages Router:** both can export. The App Router is the default in create-next-app and in current docs. [OD] [OWN] App Router fits better, because all new docs (PWA, manifest, Tailwind) assume it.

## 3. Dev proxy to FastAPI (keeping one origin for the cookie)

- `rewrites` (forwarding one path to another address) can point to an outside address such as `http://api:8000/api/:path*`. [OD] (rewrites docs, lastUpdated 2026-12-04, fetched)
- With `output: 'export'`, Next prints a **warning**: rewrites "will not automatically work" with export. Same for redirects and headers. In the source code this is a warning, not an error. [OD] (config.ts, fetched; error page "export-no-custom-routes", fetched)
- But the Static Exports guide says these features cause an error in `next dev`. The two sources disagree. **Not verified** which is true in 16.5.1. Must be tested.
- A 2024 GitHub discussion (#62972, Next 14.1) reports that rewrites still worked in `next dev` with export on, with the warning. The common workaround is to set `output: 'export'` only for the build, not in dev. No maintainer replied. (fetched)
- Options:

| Option | What it is | Cost | Fit |
|---|---|---|---|
| A. `output: 'export'` only when building; rewrites only in dev | Dev works like today's Vite proxy | ₹0 | Good. [OWN] Smallest change. Needs a test that dev and build both work. |
| B. FastAPI serves the `out/` folder in production | FastAPI `StaticFiles` with `html=True` serves `index.html` for folders and `404.html` when missing [OD] (FastAPI StaticFiles reference, fetched) | ₹0 | Good. Same origin, so the cookie works. [OWN] Use `trailingSlash: true` so pages become `folder/index.html`, which `html=True` finds. Not verified together. |
| C. A reverse proxy (Caddy or nginx) in front of both | One address for app and API | ₹0 (open source) | Fine, but one more container. [OWN] |
| D. Browser calls FastAPI directly (CORS) | Two origins | ₹0 | Weak. Cross-site cookies are harder, worst on Safari. [OWN] |

## 4. PWA, service worker and offline

- **Official guide** (Progressive Web Apps, lastUpdated 2026-11-23, fetched): manifest via `app/manifest.ts`; a hand-written service worker (a small script the browser runs in the background, it can cache files for offline use); HTTPS is needed to install; `next dev --experimental-https` for local tests. Its push example uses Server Actions (not allowed in static export). It sets `sw.js` headers via `headers()` (also not applied in static export; set them on the server instead). [OD]
- For offline the guide points to Serwist and to the experimental `useOffline` hook. [OD]
- `useOffline` only tells you "online or not" and retries Next's own navigation. It is not a cache and not an outbox (a queue of actions to send later). [OD] (useOffline docs, lastUpdated 2026-07-28, fetched)
- **Manifest:** can be a static `app/manifest.json` / `.webmanifest` file, or `app/manifest.ts`, which is "cached by default" unless it uses request-time APIs. [OD] (manifest docs, lastUpdated 2026-03-03, fetched). [OWN] A static file is safest with export. That it works with export is likely but **Not verified**.
- **Serwist** (`@serwist/next` 9.6.0, MIT): repo serwist/serwist, 1,513 stars, last push 2026-11-24, not archived, 5 open issues (fetched). Three ways:
  - webpack mode (`withSerwist`): needs `--webpack`. [OD]
  - configurator mode (`@serwist/cli`): runs `serwist build` after `next build`, so it can see the built pages; docs say it "works with Turbopack as well". [OD] (Serwist docs, fetched)
  - `@serwist/turbopack`: serves the worker from a route handler. [OD] [OWN] Probably fine with export because it uses `generateStaticParams`, but Not verified.
  - **Serwist with `output: 'export'` is Not verified.** No Serwist page mentions it. One non-official page advises a hand-written worker for export (snippet only).
- **next-pwa** 5.6.0 (MIT): repo shadowwalker/next-pwa, last push 2024-07-27, 139 open issues (fetched). Webpack only. [OWN] Not maintained; avoid.
- [OWN] Dexie (the IndexedDB library for the Phase 3 outbox) does not depend on the framework. It must run only in the browser (inside `useEffect` or a client-only module).
- [OWN] Keep today's rule: the service worker must never answer `/api/` requests from its cache (today's `navigateFallbackDenylist: [/^\/api\//]`).

## 5. Tailwind CSS 4

- Tailwind's own guide: install `tailwindcss @tailwindcss/postcss postcss`, add `postcss.config.mjs` with the `@tailwindcss/postcss` plugin, put `@import "tailwindcss";` in `app/globals.css`. [OD] (Tailwind "Install with Next.js", fetched)
- Next.js's newer CSS docs recommend `tailwindcss @tailwindcss/turbopack` with a `turbopack.rules` entry for `*.css`. Use `@tailwindcss/postcss` only with webpack. create-next-app makes the Turbopack setup. [OD] (Next.js CSS docs, lastUpdated 2026-11-23, fetched)
- Import `globals.css` once in `app/layout.tsx`. [OD]
- `@tailwindcss/vite` is no longer needed. [OWN]

## 6. i18next / react-i18next in a client-only Next app

- The i18next SSR page says "With Next.js, use next-i18next". It does not cover the App Router or client-only apps. [OD] (i18next SSR page, fetched)
- A post by the next-i18next author says that for the App Router, the advice moved to using i18next and react-i18next directly (snippet only).
- Next's own `i18n` config cannot be used with export (see §2). [OD]
- [OWN] Our setup is simple: English only, texts bundled, `lng: 'en'`, no language detector. So the build-time HTML and the browser HTML say the same thing. A "hydration mismatch" (React warning when server HTML and browser HTML differ) should not happen. Put the i18n set-up in a `'use client'` file imported by the root layout. **Not verified** until tested.
- [OWN] If a detector is added later (reads the phone's language), it must run only in the browser, after first render, or a mismatch will appear.

## 7. `next dev` in Docker (node:22-alpine)

- `next dev -H <host> -p <port>`. The default host is **0.0.0.0** (all network cards), so phones on the LAN can reach it. Default port 3000; `-p 5173` keeps today's port. [OD] (CLI docs, fetched)
- With `npm run dev`, put `--` before flags so npm passes them on. `PORT` cannot be set in `.env`. [OD]
- Dev output goes to `.next/dev`. [OD] [OWN] The non-root `node` user must be able to write `.next` in `/app` (today's Dockerfile already gives `/app` to `node`).
- **Phones on the LAN:** Next blocks cross-origin requests to dev-only files by default. It allows `localhost` and the start hostname. A phone opening `http://192.168.x.x:5173` needs that address in `allowedDevOrigins` (hostname only, no port). [OD] (allowedDevOrigins docs, lastUpdated 2026-08-26, fetched)
- **File watching (auto-reload when a file changes):** `WATCHPACK_POLLING=true` is the known fix for webpack in Docker. Docker's Next.js guide uses it (snippet only; page returned 404 when opened). Turbopack does not use watchpack. The Turbopack config page lists no watch or polling option. [OD] (turbopack config docs, lastUpdated 2026-12-04, fetched). One blog says polling does not work with Turbopack and suggests `--webpack` (snippet only). **Not verified.** [OWN] On Linux with a bind mount, normal file events usually work, so test first.
- Telemetry (anonymous usage data sent to Vercel) can be turned off with `next telemetry --disable`. [OD] (CLI docs)

## 8. Security advisories that matter

Source: GitHub "vercel/next.js security advisories" page 1 (fetched) and single advisories (fetched).

| Advisory | Severity | Affected | Fixed in | Hurts a static export? |
|---|---|---|---|---|
| GHSA-2464-fhr4-w9xw (CVE-2026-96889) RCE in Image Optimization with SVG | Critical | up to 15.5.27; 16.0 to 16.4.0 | 15.5.28, 16.4.1 | [OWN] No: export has no image optimiser at runtime. |
| GHSA-vcvr-r3jv-pc5j (CVE-2026-94545) RCE in `next/og` ImageResponse | Critical | 16.2.0 to <16.3.6 | 16.3.6 | [OWN] No: needs a running server. |
| GHSA-pc58-hwjq-p385 (CVE-2026-119348) response injection, self-hosted | Moderate | 16.0.0 to 16.4.4 | 16.4.5 | [OWN] No: needs route handlers at runtime. |
| Six more Moderate (Nov 3, 2026): `use cache`, Cache Components, Edge HttpOnly cookie leak, SVG bypass | Moderate | see each advisory | — | [OWN] No: these features are off or absent in export. Not checked one by one. |
| GHSA-f82v-jwr5-mffw (CVE-2025-29927) middleware auth bypass | Critical | 12.x to <15.2.3 | 15.2.3 (and older lines) | [OWN] No: export has no middleware; 16.5.1 is outside the range. |

- 16.5.1 is newer than every "Fixed in" version above. [OWN] By the ranges, it is not affected. The advisories do not name 16.5.1, so that is **Not verified** for each one.
- The October 14, 2026 release also listed React fixes up to 19.3.1 for apps that manage React Server Components packages directly (Netlify and Pantheon notes, snippet only).
- [OWN] Static export removes most of the risk, because nothing from Next runs on a server in production. The dev server still runs Next, so keep dev on the LAN only.
- [OWN] The owner runs `npm audit` after install, and Next's `next upgrade` can check for patches. The repo has 8 pages of advisories; only page 1 was read.

## Proposals — to decide

1. **Proposal — to decide:** App Router + `output: 'export'` for the build only; rewrites to FastAPI in dev only. Test that dev still proxies `/api` in 16.5.1.
2. **Proposal — to decide:** In production, FastAPI serves `out/` with `StaticFiles(html=True)` (one origin, cookie works), with `trailingSlash: true`.
3. **Proposal — to decide:** Turn off Cache Components (create-next-app turns it on).
4. **Proposal — to decide:** Keep TypeScript 7 with the default `tsc` check (`useTypeScriptCli` stays on).
5. **Proposal — to decide:** Tailwind through `@tailwindcss/turbopack` (Next's own recommendation).
6. **Proposal — to decide:** Service worker: try Serwist configurator mode (`next build && serwist build`) over `out/`; if it does not fit export, write a small hand-written worker. Do not use next-pwa.
7. **Proposal — to decide:** Static manifest file (`app/manifest.webmanifest`) with today's values.
8. **Proposal — to decide:** Add the LAN address to `allowedDevOrigins`; keep `-p 5173`.

Install commands for the owner (do not run until approved; inside `web/`):
- `npm install next@16.5.1`
- `npm install -D @tailwindcss/turbopack@4.3.5`
- `npm install -D @serwist/next@9.6.0 @serwist/cli@9.6.0 serwist@9.6.0` (only if Proposal 6 is approved; versions of @serwist/cli and serwist Not verified)
- `npm audit`

## Not verified

- Whether rewrites work in `next dev` 16.5.1 with `output: 'export'` set (warning vs error).
- Serwist (any mode) together with `output: 'export'`.
- `app/manifest.ts` output in a static export.
- Turbopack file watching inside Docker; whether `WATCHPACK_POLLING` matters.
- i18next client-only set-up without a hydration warning.
- FastAPI `StaticFiles` + Next `trailingSlash: true` together.
- Exact versions of `@serwist/cli` and `serwist` (only `@serwist/next` was checked).

## Open questions

- Which Chrome version do the hotel's cheapest phones run? (Next needs Chrome 111+.)
- Production: FastAPI serves `out/`, or a separate proxy?
- Should dev keep port 5173 so D-018 and docs stay true?

## What we copy / What we avoid / Still unknown

- **What we copy:** static export to `out/`; App Router; Next's Turbopack Tailwind setup; TypeScript 7 via the `tsc` CLI; one-origin `/api` (dev rewrite + same-origin production); `allowedDevOrigins` for phones; the `/api` deny rule in the service worker.
- **What we avoid:** Next's `i18n` config, Server Actions, middleware/proxy, image optimisation, Cache Components, `headers()` for the worker, next-pwa, and cross-origin cookie calls.
- **Still unknown:** the items in "Not verified" above. Each needs a small test in Phase planning.

## Sources

| Title | URL | Date / version shown | Status |
|---|---|---|---|
| npm registry: next | https://registry.npmjs.org/next/latest | 16.5.1, MIT | fetched |
| npm registry: @serwist/next | https://registry.npmjs.org/@serwist/next/latest | 9.6.0, MIT | fetched |
| npm registry: next-pwa | https://registry.npmjs.org/next-pwa/latest | 5.6.0, MIT | fetched |
| npm registry: @tailwindcss/turbopack, @tailwindcss/postcss, postcss | https://registry.npmjs.org/@tailwindcss/postcss/latest (and the others) | 4.3.5, 4.3.5, 8.5.34; MIT | fetched |
| Next.js 16.5 blog | https://nextjs.org/blog/next-16-5 | 2026-12-02 | fetched |
| Next.js Installation | https://nextjs.org/docs/app/getting-started/installation | lastUpdated 2026-12-04 | fetched |
| Next.js TypeScript config | https://nextjs.org/docs/app/api-reference/config/typescript | lastUpdated 2026-12-01 | fetched |
| Next.js useTypeScriptCli | https://nextjs.org/docs/app/api-reference/config/next-config-js/useTypeScriptCli | lastUpdated 2026-08-03 | fetched |
| Next.js Static Exports | https://nextjs.org/docs/app/guides/static-exports | lastUpdated 2026-12-02 | fetched |
| Next.js source config.ts (canary) | https://github.com/vercel/next.js/blob/canary/packages/next/src/server/config.ts | canary, 2026-12-10 | fetched |
| Next.js error: export-no-custom-routes | https://nextjs.org/docs/messages/export-no-custom-routes | not shown | fetched |
| Next.js rewrites | https://nextjs.org/docs/app/api-reference/config/next-config-js/rewrites | lastUpdated 2026-12-04 | fetched |
| GitHub discussion #62972 | https://github.com/vercel/next.js/discussions/62972 | 2024-03-07 | fetched |
| Next.js PWA guide | https://nextjs.org/docs/app/guides/progressive-web-apps | lastUpdated 2026-11-23 | fetched |
| Next.js useOffline | https://nextjs.org/docs/app/api-reference/functions/use-offline | lastUpdated 2026-07-28 | fetched |
| Next.js manifest | https://nextjs.org/docs/app/api-reference/file-conventions/metadata/manifest | lastUpdated 2026-03-03 | fetched |
| Serwist docs (getting started, configurator, turbo) | https://serwist.pages.dev/docs/next/getting-started | not shown | fetched |
| serwist/serwist repo | https://github.com/serwist/serwist | MIT, pushed 2026-11-24 | fetched |
| shadowwalker/next-pwa repo | https://github.com/shadowwalker/next-pwa | MIT, pushed 2024-07-27 | fetched |
| Non-official "nextjs-pwa" skill page | https://skills.cat/skills/jakerains/agentskills/nextjs-pwa | not shown | snippet only |
| Tailwind: Install with Next.js | https://tailwindcss.com/docs/installation/framework-guides/nextjs | Tailwind v4 | fetched |
| Next.js CSS | https://nextjs.org/docs/app/getting-started/css | lastUpdated 2026-11-23 | fetched |
| i18next SSR | https://www.i18next.com/react/latest/ssr | not shown | fetched |
| next-i18next v16 post (author, DEV) | https://dev.to/adrai/next-i18next-v16-app-router-pages-router-and-everything-in-between-4l5a | not shown | snippet only |
| Next.js CLI | https://nextjs.org/docs/app/api-reference/cli/next | lastUpdated 2026-12-04 | fetched |
| Next.js allowedDevOrigins | https://nextjs.org/docs/app/api-reference/config/next-config-js/allowedDevOrigins | lastUpdated 2026-08-26 | fetched |
| Next.js turbopack config | https://nextjs.org/docs/app/api-reference/config/next-config-js/turbopack | lastUpdated 2026-12-04 | fetched |
| Docker guide: Next.js development | https://docs.docker.com/guides/nextjs/develop | not shown | snippet only (404 when opened) |
| Qiita post on Turbopack polling | https://qiita.com/tksugimoto/items/7a3a1821022cb28cbadc | not shown | snippet only |
| vercel/next.js security advisories | https://github.com/vercel/next.js/security/advisories | page 1 of 8 | fetched |
| GHSA-2464-fhr4-w9xw | https://github.com/vercel/next.js/security/advisories/GHSA-2464-fhr4-w9xw | 2026-10-14 | fetched |
| GHSA-vcvr-r3jv-pc5j | https://github.com/vercel/next.js/security/advisories/GHSA-vcvr-r3jv-pc5j | 2026-09-22 | fetched |
| GHSA-pc58-hwjq-p385 | https://github.com/vercel/next.js/security/advisories/GHSA-pc58-hwjq-p385 | 2026-11-03 | fetched |
| GHSA-f82v-jwr5-mffw (CVE-2025-29927) | https://github.com/advisories/GHSA-f82v-jwr5-mffw | 2025-03-21 | fetched |
| Netlify changelog, Oct 2026 Next.js/React | https://netlify.com/changelog/2026-10-14-nextjs-react-security-vulnerabilities | 2026-10-14 | snippet only |
| Pantheon Next.js security release note | https://docs.pantheon.io/release-notes/2026/10/nextjs-security-release | 2026-10 | snippet only |
| FastAPI StaticFiles reference | https://fastapi.tiangolo.com/reference/staticfiles/ | not shown | fetched |
