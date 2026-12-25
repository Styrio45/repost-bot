// Offline reading: the app and the last data are kept on the device.
// Online, the network always wins (the cache only answers when it fails or is too slow).
const VERSION = "astra-v1";
const SHELL = [
  "status.html", "app.css", "manifest.json",
  "js/main.js", "js/util.js", "js/icons.js", "js/data.js", "js/native.js", "js/clips.js", "js/slots.js", "js/notify.js",
  "js/publish.js", "js/steps.js", "js/snap.js", "js/sheet.js", "js/ui.js", "js/stats.js", "js/bot.js", "js/charts.js",
  "js/stage.js", "js/orbit.js", "js/skyline.js",
  "vendor/three-0.188.0.min.js",
  "app-icon-192.png", "app-icon-512.png", "app-icon-180.png",
];
// may not exist yet: cached only when they do
const DATA = ["data/queue.json", "data/bot.json", "data/tiktok.json", "data/snap.json", "data/snapstock.json", "stats.json"];
const TIMEOUT = 5000;

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(VERSION);
    await cache.addAll(SHELL.map(url => new Request(url, { cache: "reload" })));
    await Promise.all(DATA.map(url => cache.add(new Request(url, { cache: "reload" })).catch(() => {})));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) if (name.startsWith("astra-") && name !== VERSION) await caches.delete(name);
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  // videos, partial requests and other sites (GitHub API, TikTok…) go straight to the network
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (request.destination === "video" || request.headers.has("range") || url.pathname.endsWith(".mp4")) return;
  event.respondWith(url.pathname.includes("/vendor/") ? cacheFirst(request) : networkFirst(event));
});

async function cacheFirst(request) {
  const cache = await caches.open(VERSION);
  const hit = await cache.match(request, { ignoreSearch: true });
  if (hit) return hit;
  const response = await fetch(request);
  if (response.ok) await cache.put(request, response.clone());
  return response;
}

async function networkFirst(event) {
  const { request } = event;
  const cache = await caches.open(VERSION);
  const key = new URL(request.url);
  key.search = "";
  const network = (async () => {
    const response = await fetch(request.url, { cache: "no-cache", credentials: "same-origin" });
    if (response.ok && !response.redirected) await cache.put(key.href, response.clone());
    return response;
  })();
  event.waitUntil(network.catch(() => {}));      // keep updating the cache after a timeout
  const cached = async () => (await cache.match(key.href)) ||
    (request.mode === "navigate" ? cache.match("status.html") : undefined);
  try {
    const slow = new Promise(resolve => setTimeout(resolve, TIMEOUT));
    const response = await Promise.race([network, slow]);
    if (response && response.status < 500) return response;
    return (await cached()) || network;
  } catch {
    return (await cached()) || Response.error();
  }
}

/* a tap on a browser notification brings the app back */
self.addEventListener("notificationclick", event => {
  event.notification.close();
  const target = new URL(event.notification.data?.url || "status.html", self.registration.scope).href;
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    const open = windows.find(c => new URL(c.url).pathname === new URL(target).pathname);
    if (!open) return self.clients.openWindow(target);
    await open.focus();
    if (open.url !== target) await open.navigate(target).catch(() => {});
  })());
});
