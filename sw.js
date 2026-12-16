/* Service Worker der Kalender-App (Luisen-Apotheke)
   - Ermöglicht die Installation als Edge-App und den Start ohne Internet.
   - Programmdateien: immer zuerst die neueste Version holen (Updates kommen so von selbst),
     nur ohne Internet die gespeicherte Kopie benutzen.
   - Aufgaben und Termine werden hier NIE gespeichert – die liegen ausschließlich auf Laufwerk X:. */
const CACHE = 'luisen-kalender';
const FILES = ['./', './index.html', './manifest.json', './icon-192.png', './icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  const isApp = e.request.mode === 'navigate' || FILES.some(f => new URL(f, self.registration.scope).pathname === url.pathname);
  if (!isApp) return; // alles andere (z. B. version.json) geht direkt ins Netz
  const key = e.request.mode === 'navigate' ? './' : e.request;
  e.respondWith(
    fetch(e.request.url, { cache: 'no-cache', credentials: 'same-origin' })
      .then(r => { if (r.ok) { const c = r.clone(); caches.open(CACHE).then(x => x.put(key, c)); } return r; })
      .catch(() => caches.match(key).then(r => r || caches.match('./')))
  );
});
/* Klick auf eine Windows-Benachrichtigung holt das Programm-Fenster nach vorne */
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => cs.length ? cs[0].focus() : self.clients.openWindow('./')));
});
