# ISS-020 Shared-device login (manager password on shared phones and desks) — research

Date: 2026-12-09
Author: researcher agent
Status: research only. Every recommendation here is **Proposal — to decide** (owner decides ISS-020).

## The question in easy words

Managers log in with email + password on **shared** hotel phones and front-desk computers. Our app is a React PWA (a website that can be installed like an app) with a FastAPI server and an httponly session cookie (a login ticket the page's scripts cannot read). We want:
1. the browser NOT to save or auto-fill the manager's password on those devices, and
2. log out to be safe, so the next person cannot see or reuse the manager's session.

Labels: **[OD]** = an official doc or spec says it. **[OWN]** = my own view. **Not verified** = I could not confirm it.
"fetched" = I opened the page. "snippet only" = I only saw a search-result summary.

---

## 1. `autocomplete="off"` / `"new-password"` on password fields

Findings:
- MDN says many modern browsers do not support `autocomplete="off"` for login fields. If a site sets it on the form or on the username/password inputs, "the browser will still offer to remember this login" and will autofill next time. [OD]
  Source: MDN, "How to turn off form autocompletion", https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Turning_off_form_autocompletion, last modified 2025-06-24, checked 2026-12-09, fetched.
- The same MDN page says `autocomplete="new-password"` can be used to stop autofill of a password field (its example is an admin page that sets someone else's password), but "This attribute is a hint to browsers; some may not comply with it." [OD] Same source.
- **Chrome:** Chromium announced in Feb 2014 that Chrome ignores `autocomplete='off'` on password fields by default; the security team called this "very important for user security". It said it does not affect non-password fields. [OD]
  Source: Joel Weinberger, "PSA: Ignoring autocomplete='off' by default for password fields", chromium-dev group, 2014-02-12, https://groups.google.com/a/chromium.org/g/chromium-dev/c/zhhj7hCip5c/m/PxbtDtGbkV0J, checked 2026-12-09, fetched.
- Chromium's form guide says: use `current-password` on sign-in forms and `new-password` on sign-up and change-password forms. It does not mention `off`. [OD]
  Source: "Password Form Styles that Chromium Understands", https://www.chromium.org/developers/design-documents/form-styles-that-chromium-understands/, checked 2026-12-09, fetched.
- **Firefox:** Mozilla bug 956906 made Firefox ignore `autocomplete="off"` for the password manager (fixed in Firefox 30, 2014). [OD]
  Source: Bugzilla 956906, https://bugzilla.mozilla.org/show_bug.cgi?id=956906, checked 2026-12-09, fetched (first part of the page only).
- **Safari:** a search summary says Apple's developer docs state Safari ignores `autocomplete="off"` and lets users control AutoFill in Safari Settings. I opened the Apple page but the body did not load, so this is **snippet only / Not verified**.
  Source: Apple, "Improving AutoFill experiences for your forms", https://developer.apple.com/documentation/safari-developer-tools/autofill, checked 2026-12-09, snippet only.
- Does `new-password` on a login field stop Chrome/Firefox/Safari from *offering to save*? **Not verified.** No official doc says so; MDN only calls it a hint.
- OWASP's Authentication Cheat Sheet says sites "should not make the job of password managers more difficult than necessary" (it is written for personal devices, not shared ones). [OD]
  Source: OWASP Authentication Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html, checked 2026-12-09, fetched.

Meaning [OWN]: page attributes are a weak control. All three big browsers treat `off` on password fields as a hint they ignore. We cannot stop saving from the page alone.

## 2. `Clear-Site-Data` header

What each type clears (MDN, fetched; W3C Editor's Draft 2023-11-10, fetched):

| Type | What it clears [OD] | Notes |
|---|---|---|
| `"cache"` | The browser HTTP (network) cache for the origin (origin = scheme + host + port); per browser maybe also bfcache (back/forward page snapshots), prerendered pages, script caches | Neither MDN nor the spec lists the **Cache API** (service-worker cache) here |
| `"cookies"` | All cookies for the **registered domain including subdomains**, plus HTTP-auth credentials | MDN: clearing "affects the entire registered domain, including subdomains". Chromium Intent to Ship: "cookies are deleted for the entire eTLD+1" (eTLD+1 = registrable domain, e.g. example.com) |
| `"storage"` | localStorage, sessionStorage, IndexedDB, WebSQL, FileSystem data, and **service worker registrations** (unregister) | Spec list ends with "etc". Cache API is **not named** in MDN or the spec |
| `"executionContexts"` | Reloads open tabs of the origin | Not in Chrome; removed from Firefox (68) and Safari (18.3) |
| `"*"` | All types | Includes future types |

- Cache API (service-worker precache): a W3C mailing-list comment (Ben Kelly, 2018) says "storage" was always meant to clear Cache API and IndexedDB together. That is not normative text. **Not verified** per browser. [snippet only] Source: https://lists.w3.org/Archives/Public/public-webapps-github/2018Oct/1088.html, checked 2026-12-09.
- Secure context: MDN says the feature works only in secure contexts (HTTPS). The spec says the response URL must be an "a priori authenticated URL" and the header must come over a secure connection. [OD] Whether `http://127.0.0.1` counts: I believe yes (loopback is treated as trustworthy), but **Not verified** for this header. A plain `http://192.168.x.x` LAN address would **not** be secure. [OWN]
- Works on a fetch() response? The spec says the header is processed on "an HTTP response received from the network" when the request carries credentials; it does not name fetch(). It must not be honoured on responses made by a service worker. [OD] Chromium's Intent to Ship (Martin Šrámek, 2017-06-20) says "The header is supported for subresource requests as well (not just for navigations)." [OD, Chrome only]
  Source: https://groups.google.com/a/chromium.org/d/msg/blink-dev/rXxzsXLuZEc/HM17-B75BQAJ, checked 2026-12-09, fetched.
  Firefox and Safari on fetch() responses: **Not verified.** MDN's example puts the header on the logout confirmation page (a navigation).
- Browser support (MDN browser-compat-data, raw JSON, fetched 2026-12-09, https://raw.githubusercontent.com/mdn/browser-compat-data/main/http/headers/Clear-Site-Data.json): [OD]
  - Base header, `cookies`, `storage`, `*`: Chrome 61, Firefox 63, Safari 17 (desktop and mobile the same).
  - `cache`: Chrome 61+ but marked partial ("may cause seconds-long hangs"; from 127 "Some requests may still be taken from the cache unless the tab is reloaded"). Firefox: 63–93, removed in 94, back in 138. Safari 17.
  - MDN page: "Baseline Widely available" since September 2023.
  Sources: MDN "Clear-Site-Data", https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data, last modified 2025-11-21, checked 2026-12-09, fetched. W3C "Clear Site Data" Editor's Draft, https://w3c.github.io/webappsec-clear-site-data/, dated 2023-11-10, checked 2026-12-09, fetched. Firefox data-sanitization doc (older note that Firefox stopped `cache` via the header, bug 1671182), https://source.firefox.dev/docs/toolkit/components/antitracking/anti-tracking/data-sanitization/index.html, checked 2026-12-09, fetched.

Meaning [OWN]: `"cookies"` and `"storage"` are solid in all three browsers. `"cache"` is shaky. Clear-Site-Data does **not** touch saved passwords. Watch the subdomain effect: if the app shares a registrable domain with other hotel apps, `"cookies"` logs those out too.

## 3. `Cache-Control: no-store`

- MDN: `no-store` means "any caches of any kind (private or shared) should not store this response". `no-cache` does **not** mean "don't cache". `private` is for personalised responses after login. [OD]
  Source: MDN "Cache-Control", https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control, last modified 2026-09-17, checked 2026-12-09, fetched.
- MDN: the back/forward cache can restore a page snapshot without revalidating (said for `no-cache`). Whether `no-store` always blocks bfcache in current browsers: **Not verified**. Same source.
- OWASP: "Use `Cache-Control: no-store` on responses containing session identifiers or sensitive session data." It is "not a privacy guarantee". Do not rely on `<meta http-equiv>`. [OD]
  Source: OWASP Session Management Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html, checked 2026-12-09, fetched.

Meaning [OWN]: put `Cache-Control: no-store` on every `/api/v1/*` response with personal or manager data. Also make sure the PWA service worker never caches `/api/` responses.

## 4. `navigator.credentials.preventSilentAccess()`

- MDN: it "sets a flag that specifies whether automatic log in is allowed for future visits", usually called after sign-out. Secure contexts only. Baseline since September 2023. Old name `requireUserMediation()`. [OD]
  Source: MDN "CredentialsContainer: preventSilentAccess() method", https://developer.mozilla.org/en-US/docs/Web/API/CredentialsContainer/preventSilentAccess, last modified 2025-05-28, checked 2026-12-09, fetched.
- W3C Credential Management spec: the flag means credentials "will not be automagically handed back to the page next time". It affects `navigator.credentials.get()` (silent/optional mediation). The spec says normal password managers work by "heuristics" and the `autocomplete` attribute, outside this API. [OD]
  Source: W3C Credential Management Level 1, Editor's Draft 2026-11-22, https://w3c.github.io/webappsec-credential-management/, checked 2026-12-09, fetched (first half).
- web.dev: call it at sign-out after ending the session, so auto sign-in won't happen. [OD]
  Source: web.dev "Sign in users" (Credential Management), https://web.dev/articles/security-credential-management-retrieve-credentials, date not shown, checked 2026-12-09, fetched.
- Effect on normal form autofill / save prompt: **none documented**. [OWN] It only matters if the app uses `navigator.credentials.get()`. We do not, so it adds almost nothing.

## 5. Device-level controls (the strong ones)

- **Chrome `PasswordManagerEnabled`** (caption "Enable saving passwords to the password manager"). Set to Disabled: users can't save new passwords, but "previously saved passwords will still work". When set, users can't change it. Supported: Chrome 8+, ChromeOS 11+, **Android 30+**, iOS 88+. "No effect on Android apps". Dynamic refresh, per profile. [OD]
  Source: Chromium policy definition PasswordManagerEnabled.yaml, https://raw.githubusercontent.com/chromium/chromium/main/components/policy/resources/templates/policy_definitions/PasswordManager/PasswordManagerEnabled.yaml, checked 2026-12-09, fetched. (The page https://chromeenterprise.google/policies/password-manager-enabled/ only showed its title, fetched.)
- Android managed devices: Chrome on Android reads this policy (Android 30+ above). How to push it through an MDM (mobile device management) tool, and how to turn off the Android **system** autofill service (e.g. Google Password Manager at OS level): **Not verified**. On an unmanaged phone the manual step is Chrome Settings → Password Manager → turn off "Offer to save passwords", plus Android Settings → Autofill service → None. [OWN, menu names Not verified]
- **Firefox `PasswordManagerEnabled`**: `false` removes password manager access from settings, blocks `about:logins` and stops Firefox saving logins (pref `signon.rememberSignons`). Firefox 70 / ESR 68.2. Whether it also stops filling old saved logins: **Not verified**. [OD]
  Source: Firefox Admin Docs, https://firefox-admin-docs.mozilla.org/reference/policies/passwordmanagerenabled/, checked 2026-12-09, fetched.
- **Firefox `OfferToSaveLogins`**: "Control whether or not Firefox offers to save passwords" (pref `signon.rememberSignons`, Firefox 60). `OfferToSaveLoginsDefault` sets the default without locking it. [OD]
  Source: Mozilla policy templates, https://mozilla.github.io/policy-templates/, checked 2026-12-09, fetched (middle part).
- Safari / iOS managed policy: not researched. **Not verified.**

Meaning [OWN]: device policy is the only control that reliably stops saving. It does not delete passwords already saved, so someone must also clear them once.

## 6. OWASP on shared computers and logout

Source for all: OWASP Session Management Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html, checked 2026-12-09, fetched. [OD]
- No dedicated "shared computer" section. It warns about a session ID "reused by the next victim using the same computer".
- A visible, easy logout button is required. Invalidate the session on both sides; the server side is "the most relevant and mandatory".
- "deleting a cookie alone does not invalidate a stolen copy of the session ID."
- Idle and absolute timeouts are required and must be enforced server-side. Idle: "2-5 minutes for high-value applications and 15-30 minutes for low risk applications".
- "Browser close events cannot reliably enforce logout." Browsers with session restore can keep session cookies after close.
- Cookies: `Secure`, `HttpOnly`, `SameSite=Strict` (preferred) or `Lax`; `__Host-` prefix recommended for session IDs.
- Return `Clear-Site-Data` at logout; use `Cache-Control: no-store` on sensitive responses.
- Authentication Cheat Sheet: on "a public computer and forgets to log out", ask for the current password before a password change.

---

## What this means for us

| Protection | Strength | Why |
|---|---|---|
| `autocomplete="off"` on the email/password field | Weak | Chrome, Firefox (since 2014) and reportedly Safari ignore it for password fields [OD] |
| `autocomplete="new-password"` on the login field | Weak, unclear | Only a hint [OD]; effect on the save prompt Not verified; may confuse password managers on personal devices [OWN] |
| Device policy `PasswordManagerEnabled=false` (Chrome, Firefox) / turn off saving by hand | **Strong** | The browser itself stops saving [OD]; old saved passwords stay until cleared |
| Server-side session delete at logout | **Strong** | OWASP: mandatory [OD] |
| Short server-side idle + absolute timeout | **Strong** | Covers "forgot to log out" [OD] |
| `Clear-Site-Data: "cookies", "storage"` on logout | Good | Wide support [OD]; secure context only; Cache API coverage Not verified |
| `Clear-Site-Data: "cache"` | Weak | Partial in Chrome, gaps in Firefox history [OD] |
| `Cache-Control: no-store` on API responses | Good | OWASP and MDN [OD]; not a guarantee |
| `preventSilentAccess()` | Almost none for us | Only affects the Credential Management API, which we do not use [OWN] |

**Proposal — to decide** (layered set) [OWN]:
1. **Device first.** On every shared hotel phone and desk computer: turn off "Offer to save passwords" (Chrome policy `PasswordManagerEnabled=false` on managed devices; manual setting otherwise), turn off the Android autofill service, and clear any passwords already saved. Write this as a hotel setup checklist step.
2. **Server logout.** Delete the session row on the server at logout; expire the cookie (`Max-Age=0`); keep `HttpOnly`, `Secure`, `SameSite=Strict`, ideally `__Host-` name.
3. **Timeouts.** Short idle timeout for manager sessions on shared devices (owner to choose minutes; OWASP range above) plus an absolute timeout. Enforced by the server.
4. **Logout response headers.** `Clear-Site-Data: "cookies", "storage"` (add `"cache"` only after testing) and `Cache-Control: no-store`.
5. **API responses.** `Cache-Control: no-store` on all `/api/v1/*` responses; the service worker must never cache `/api/`.
6. **After logout in the app.** Clear in-memory data and go to the login screen. Optionally, in JavaScript, delete our own Cache API entries that might hold personal data (`caches.delete`), because header coverage of the Cache API is Not verified.
7. **Login field.** Keep `autocomplete="username"` and `"current-password"` (correct for personal devices), OR switch to `off`/`new-password` as a small extra. Either way, do not count it as the fix. Owner to choose.
8. **HTTPS.** Clear-Site-Data and the PWA need a secure context. A plain-HTTP LAN address on hotel devices would silently disable the logout header. [OWN]

## What we copy
- OWASP session rules: server-side logout, idle + absolute timeouts, cookie flags, no-store, Clear-Site-Data at logout. [OD]
- Device policy approach (`PasswordManagerEnabled`) for shared devices. [OD]

## What we avoid
- Treating `autocomplete="off"` or `preventSilentAccess()` as a real fix. [OWN]
- Relying on `Clear-Site-Data: "cache"` alone. [OD partial support]
- Using `<meta http-equiv>` for cache control (OWASP). [OD]
- Relying on browser-close to log out (OWASP). [OD]

## Still unknown (Not verified)
- ISS-020-Q1: Does `autocomplete="new-password"` on a login field stop the save prompt in Chrome, Firefox, Safari today?
- ISS-020-Q2: Does `Clear-Site-Data: "storage"` delete the Cache API (service-worker precache) in Chrome, Firefox, Safari?
- ISS-020-Q3: Do Firefox and Safari honour Clear-Site-Data on a fetch() response (not a page navigation)?
- ISS-020-Q4: Is `http://127.0.0.1` accepted as secure for this header (dev setup)?
- ISS-020-Q5: How to push Chrome policy and turn off the Android system autofill service through a free MDM, and the Safari/iOS equivalent.
- ISS-020-Q6: Does Firefox `PasswordManagerEnabled=false` also stop filling logins already saved?
- ISS-020-Q7: Does `Cache-Control: no-store` still block the back/forward cache in current Chrome?
All of these can be answered by a small browser test in a later phase (with owner approval), not by more reading.
