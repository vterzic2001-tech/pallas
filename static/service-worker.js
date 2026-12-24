const CACHE_NAME = 'pallas-v15';
// Sve sto je potrebno za prvo (offline) otvaranje; preskacemo '/' jer zna biti 302 na /login
const ASSETS = [
  '/login',
  '/register',
  '/static/manifest.json',
  '/static/vendor/tailwind.css',
  '/static/vendor/nunito.css',
  '/static/vendor/alpine.min.js',
  '/static/vendor/fonts/nunito-latin.woff2',
  '/static/vendor/fonts/nunito-latin-ext.woff2',
  '/static/icon-192.png',
  '/static/icon-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  if (event.request.method !== 'GET') return;

  // API nikad iz cachea
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(fetch(event.request));
    return;
  }

  // Ne diraj cross-origin zahtjeve
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    fetch(event.request)
      .then((response) => {
        const isHtml = event.request.mode === 'navigate' || ((response.headers.get('content-type') || '').includes('text/html'));
        if (response.status === 200 && !response.redirected && !isHtml) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
        }
        return response;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match('/login')))
  );
});
