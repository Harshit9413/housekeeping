// D-029: the offline helper (service worker). sw-build.mjs puts VERSION and FILES (every built file) above this line.
const CACHE = `hk-${VERSION}`

self.addEventListener('install', (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES.map((f) => new Request(f, { cache: 'reload' }))))))
// No skipWaiting on install: a new version waits until the user taps Reload (UpdateBar). A cleaner may be mid-task.
self.addEventListener('message', (e) => { if (e.data === 'SKIP_WAITING') self.skipWaiting() })
// On update, delete every other cache in this browser storage (old versions, old Workbox caches). A future offline store must not use Cache Storage, or it is wiped on each update.
self.addEventListener('activate', (e) => e.waitUntil(caches.keys().then((keys) =>
  Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))))

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  // Never answer /api from the cache: room states and logins must always come from the server.
  if (e.request.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return
  const page = e.request.mode === 'navigate'
  // App files from the cache first, so the app opens without signal. A page (e.g. /?hotel=…) falls back to the app's start page.
  e.respondWith(caches.match(e.request, { ignoreSearch: page }).then((hit) =>
    hit || fetch(e.request).catch((err) => (page ? caches.match('/') : Promise.reject(err)))))
})
