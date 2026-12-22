// The publishing queue: data/queue.json merged with what was done on this device
// (by the Android app, or remembered in the browser), and the actions on a clip.
import { data } from "./data.js";
import { native } from "./native.js";
import { h, store, toast } from "./util.js";

export const UPLOAD_URL = "https://www.tiktok.com/tiktokstudio/upload";
const KEY = "astra.clips";
let memory = null;
const saved = () => (memory ||= store.get(KEY) || {});
function patch(id, values) {
  const all = saved();
  all[id] = { ...all[id], ...values };
  store.set(KEY, all);
}
addEventListener("storage", e => { if (e.key === KEY) { memory = null; changed(); } });
const changed = () => dispatchEvent(new CustomEvent("astra:clips"));

/** The bot publishes by itself. */
export const autoMode = () => !!data.queue?.auto && !data.queue.stopped;

/* ---------- state ---------- */
function view(item, fromApp = {}, note = {}, now = new Date()) {
  // the bot moves a clip that was not seen on the profile: older "handed" / "done" notes no longer apply
  const here = note.slot && note.slot !== item.at.getTime() && note.state !== "skipped" ? { caption: note.caption } : note;
  // the newest of the app's state and this device's own note wins
  const useApp = fromApp.state !== undefined && (fromApp.t ?? Infinity) >= (here.t || 0);
  let user = (useApp ? fromApp.state : here.state) || "";
  if (user === "handed" && here.notYet && here.notYet >= (useApp ? fromApp.t || 0 : here.t || 0)) user = "";
  // goes out by itself: already given to Buffer, or will be in time (the bot does it 3 days ahead)
  const alone = item.auto || autoMode() && item.at - now > 24 * 3600_000;
  const status = item.state === "published" ? "published"
    : fromApp.state === "seen" ? "seen"              // the phone saw the video on the profile
    : alone ? (item.at > now ? "auto" : "sending")
    : user === "skipped" ? "skipped"
    : user === "done" ? "checking"
    : user === "handed" ? "handed"
    : item.state === "missed" ? "missed"
    : item.at <= now ? "due" : "scheduled";
  return {
    ...item, status, user,
    since: (useApp ? fromApp.t : here.t) || null,
    text: fromApp.caption ?? here.caption ?? item.caption,
    file: fromApp.file || null,
    progress: typeof fromApp.progress === "number" ? fromApp.progress : null,
    remindAt: here.remindAt || null,
  };
}

export function clipList(now = new Date()) {
  const app = native.available ? native.info?.items : null;
  return (data.queue?.items || []).map(item => view(item, app?.[item.id], saved()[item.id], now));
}
export const findClip = id => clipList().find(c => c.id === id) || null;

/** Which clip goes on top: the one to confirm or going out right now, else the one due now, else the next one. */
export function heroClip(list, now = new Date()) {
  const handed = list.filter(c => c.status === "handed").sort((a, b) => (b.since || 0) - (a.since || 0))[0]
    || list.find(c => c.status === "sending" && now - c.at < 30 * 60_000);
  if (handed) return handed;
  const open = list.filter(c => c.status === "due" || c.status === "missed");
  const recent = [...open].reverse().find(c => now - c.at < 3 * 3600_000);
  return recent || list.find(c => c.status === "scheduled" || c.status === "auto") || open[open.length - 1] || null;
}

export const actionable = c => ["scheduled", "due", "missed", "handed"].includes(c.status);

/* ---------- actions ---------- */
export function copyText(text) {
  const area = h("textarea", { class: "offscreen", readonly: true, "aria-hidden": "true" });
  area.value = text;
  (document.querySelector("dialog[open]") || document.body).append(area);
  area.select();
  area.setSelectionRange(0, text.length);
  let ok = false;
  try { ok = document.execCommand("copy"); } catch { ok = false; }
  area.remove();
  if (!ok && navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).catch(() => toast("Copie impossible : sélectionne la légende à la main"));
    ok = true;
  }
  return ok;
}

export function setCaption(clip, text) {
  if (typeof text !== "string" || text === clip.text) return;
  native.call("caption", clip.id, text);
  patch(clip.id, { caption: text === clip.caption ? undefined : text });
  clip.text = text;
}

export function publish(clip, text = clip.text) {
  setCaption(clip, text);
  if (native.has("publish")) {
    patch(clip.id, { state: "", t: 0, notYet: 0 });     // the app reports what happens next
    native.call("publish", clip.id);
  } else {
    copyText(text);
    window.open(UPLOAD_URL, "_blank", "noopener");
    patch(clip.id, { state: "handed", t: Date.now(), notYet: 0, slot: clip.at.getTime() });
    toast("Légende copiée. Choisis la vidéo dans TikTok, puis colle la légende.", 6000);
  }
  changed();
}

export function copy(clip, text = clip.text) {
  setCaption(clip, text);
  if (!native.call("copy", clip.id)) copyText(text);
  toast("Légende copiée");
}

/** Step 3 in a browser: TikTok was opened, so ask afterwards whether it is published. */
export function openedTikTok(id) {
  const clip = findClip(id);
  if (!clip || !["scheduled", "due", "missed"].includes(clip.status)) return;
  patch(id, { state: "handed", t: Date.now(), notYet: 0, slot: clip.at.getTime() });
  changed();
}

export function confirmPublished(clip) {
  native.call("done", clip.id, true);
  patch(clip.id, { state: "done", t: Date.now(), notYet: 0, slot: clip.at.getTime() });
  toast("Noté. Le bot vérifie sur ton profil.");
  changed();
}
export function notYet(clip) {
  native.call("done", clip.id, false);
  patch(clip.id, { state: "", t: Date.now(), notYet: Date.now(), slot: clip.at.getTime() });
  changed();
}
export function setSkip(clip, on) {
  native.call("skip", clip.id, on);
  patch(clip.id, { state: on ? "skipped" : "", t: Date.now(), slot: clip.at.getTime() });
  toast(on ? "Clip passé : plus de rappel pour lui." : "Clip remis dans la file.");
  changed();
}
export function later(clip, minutes) {
  native.call("later", clip.id, minutes);
  patch(clip.id, { remindAt: Date.now() + minutes * 60_000 });
  toast(`Rappel dans ${minutes >= 60 ? minutes / 60 + " h" : minutes + " min"}.`);
  changed();
}
export function saveVideo(clip) {
  if (native.call("save", clip.id)) toast("Enregistrement de la vidéo dans la galerie…");
}

/** Forget notes about clips that left the queue a long time ago. */
export function prune() {
  if (!data.queue) return;
  const ids = new Set(data.queue.items.map(x => x.id)), all = saved(), limit = Date.now() - 45 * 864e5;
  let dirty = false;
  for (const [id, v] of Object.entries(all)) if (!ids.has(id) && (v.t || v.remindAt || 0) < limit) { delete all[id]; dirty = true; }
  if (dirty) store.set(KEY, all);
}
