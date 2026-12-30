// Browser notifications: at each posting time, and when a post is published or fails
// (while the page is open; new results are read only while it is visible).
// The Android app sends its own notifications.
import { store, fmtTime, cleanTitle } from "./util.js";
import { outcomes, isBotAlert } from "./slots.js";

const ON = "astra.notify", SEEN = "astra.seen";
const WINDOW = 30 * 60_000, FRESH = 6 * 3600_000;

export const supported = () => "Notification" in window;
export const enabled = () => supported() && Notification.permission === "granted" && store.get(ON) === true;

export async function enable() {
  if (!supported()) return "unsupported";
  const permission = Notification.permission === "default" ? await Notification.requestPermission() : Notification.permission;
  store.set(ON, permission === "granted");
  return permission;
}
export const disable = () => store.set(ON, false);

export async function show(title, body, tag) {
  const options = { body, tag, icon: "app-icon-192.png", badge: "app-icon-192.png", data: { url: "status.html#publier" } };
  try {
    const reg = await navigator.serviceWorker?.getRegistration();   // the only way on Android Chrome
    if (reg?.showNotification) { await reg.showNotification(title, options); return true; }
  } catch { /* fall back below */ }
  try { new Notification(title, options); return true; } catch { return false; }
}

const HEAD = { posted: "Publié ✓", failed: "Échec", missed: "Pas encore publié" };

/** Compare with the results already seen (kept across reloads) and notify the new ones. */
export function check(data) {
  if (data.bot === undefined || data.queue === undefined) return;   // wait for the first load
  const seen = store.get(SEEN);                               // [[time, state], ...]
  const current = outcomes(data).map(o => ({ ...o, t: o.at.getTime() }));
  const near = (o, t) => Math.abs(t - o.t) < (isBotAlert(o) ? 1 : WINDOW);      // (its warnings follow each other by a minute)
  const fresh = seen ? current.filter(o =>
    !seen.some(([t, state]) => near(o, t) && state === o.state) &&
    Date.now() - (o.updated || o.at) < FRESH) : [];           // first visit: only record
  const merged = current.map(o => [o.t, o.state]);
  for (const [t, state] of seen || []) if (!current.some(o => near(o, t))) merged.push([t, state]);
  store.set(SEEN, merged.sort((a, b) => b[0] - a[0]).slice(0, 200));
  if (!enabled()) return;
  for (const o of fresh.slice(0, 3)) {
    const what = o.state === "failed" ? (o.detail || cleanTitle(o.title) || "Le bot n'a pas pu publier.")
      : o.state === "missed" ? "La vidéo n'est pas sur ton profil. " + cleanTitle(o.title)
      : cleanTitle(o.title) || "Le post du créneau est en ligne.";
    show(isBotAlert(o) ? o.title : `${HEAD[o.state]} · ${fmtTime(o.at)}`, what, "slot-" + o.t);
  }
}

const RANG = "astra.rang";
/** At each posting time (or "remind me later"): "it's time to publish". */
export function remind(clips, now = Date.now()) {
  if (!enabled()) return;
  const rang = store.get(RANG) || {};
  let dirty = false;
  for (const c of clips) {
    if (!["due", "scheduled"].includes(c.status)) continue;
    const at = c.at.getTime();
    const due = [at, c.remindAt].find(t => t && t <= now && now - t < 15 * 60_000 && rang[c.id] !== t);
    if (!due) continue;
    rang[c.id] = due;
    dirty = true;
    show(`À publier maintenant · ${fmtTime(c.at)}`, cleanTitle(c.title) || "Ta vidéo est prête.", "due-" + c.id);
  }
  if (dirty) store.set(RANG, Object.fromEntries(Object.entries(rang).slice(-60)));
}
