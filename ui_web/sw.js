/* MyCinema sul telefono: serve solo perché il telefono la possa installare come app. Niente cache: i dati sono
   sempre quelli del PC. */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
