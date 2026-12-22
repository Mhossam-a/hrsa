// Service worker: app shell + static assets only. API responses are never cached,
// so personal data (payslips, custody ...) does not stay on a shared phone.
import { precacheAndRoute, cleanupOutdatedCaches } from "workbox-precaching"
import { registerRoute, NavigationRoute } from "workbox-routing"
import { NetworkFirst } from "workbox-strategies"

self.skipWaiting()
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()))

cleanupOutdatedCaches()
precacheAndRoute(self.__WB_MANIFEST)

registerRoute(
	new NavigationRoute(new NetworkFirst({ cacheName: "ess-shell", networkTimeoutSeconds: 4 }), {
		allowlist: [/^\/ess(\/|$)/],
		denylist: [/^\/ess\/(sw\.js|manifest\.webmanifest)/],
	}),
)
