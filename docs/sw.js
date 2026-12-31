// Offline reading: the app and the last data are kept on the device.
// Online, the network always wins. When it does not answer in time, the whole app comes from the device at once.
// VERSION is the fingerprint of the files of SHELL, which change together: python3 tests/offline_test.py fix
const VERSION = "astra-48914837";
const SHELL = [
  "status.html", "app.css", "manifest.json",
  "js/main.js", "js/util.js", "js/icons.js", "js/data.js", "js/native.js", "js/clips.js", "js/slots.js", "js/notify.js",
  "js/publish.js", "js/steps.js", "js/snap.js", "js/comments.js", "js/words.js", "js/sheet.js", "js/ui.js", "js/stats.js", "js/growth.js", "js/mix.js", "js/tube.js", "js/bot.js", "js/charts.js",
  "js/stage.js", "js/orbit.js", "js/skyline.js",
  "app-icon-192.png", "app-icon-512.png", "app-icon-180.png",
];
// may not exist yet: cached only when they do
const DATA = ["data/queue.json", "data/bot.json", "data/tiktok.json", "data/snap.json", "data/snapstock.json", "data/comments.json", "data/words.json", "data/left_out.json", "data/mix.json", "data/youtube.json", "stats.json"];
const START = 2500, TIMEOUT = 5000, SLOW = 700;     // how long the page itself, then a file, may take (ms)
const kept = new Set();                            // the pages whose files come from the device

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
  const shell = SHELL.some(name => url.pathname.endsWith("/" + name));
  url.search = "";
  event.respondWith(shell && request.mode !== "navigate" && kept.has(event.clientId) ? fromDevice(request, url.href) : networkFirst(event, url, shell));
});

async function fromDevice(request, key) {
  return (await (await caches.open(VERSION)).match(key)) || fetch(request);
}

async function networkFirst(event, key, shell) {
  const { request } = event;
  const cache = await caches.open(VERSION);
  const stop = new AbortController();
  const network = (async () => {
    setTimeout(() => stop.abort(), 30_000);        // a dead connection is not kept for ever
    const response = await fetch(request.url, { cache: "no-cache", credentials: "same-origin", signal: stop.signal });
    if (!shell && response.ok && !response.redirected) await cache.put(key.href, response.clone());
    return response;
  })();
  event.waitUntil(network.catch(() => {}));      // keep updating the cache after a timeout
  const page = request.mode === "navigate";
  const cached = async () => {
    const hit = (await cache.match(key.href)) || (page ? await cache.match("status.html") : undefined);
    if (hit && page && event.resultingClientId) kept.add(event.resultingClientId);
    return hit;
  };
  try {
    const start = Date.now(), slow = new Promise(resolve => setTimeout(resolve, page ? START : TIMEOUT));
    const response = await Promise.race([network, slow]);
    if (page && response?.ok && Date.now() - start > SLOW) {      // a slow network, and the page is the one we have: no need to ask for its files
      const copy = await cache.match(key.href);
      if (copy && await copy.text() === await response.clone().text() && event.resultingClientId) kept.add(event.resultingClientId);
    }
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
