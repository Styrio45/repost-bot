// Turns the queue and the live statuses into the day's posting slots.
import { paris, parisDate } from "./util.js";

/** Status colours: orange waiting, blinking orange working, blinking green checking,
 *  green published, blinking red retrying, red failed. Always shown with icon + words. */
export const STATES = {
  pending: { label: "En attente", short: "En attente", tone: "orange", icon: "clock", blink: false },
  scheduled: { label: "Programmé", short: "Programmé", tone: "orange", icon: "calendar", blink: false },
  auto: { label: "Part toute seule", short: "Auto", tone: "orange", icon: "robot", blink: false },
  due: { label: "À publier maintenant", short: "À publier", tone: "orange", icon: "bolt", blink: true },
  handed: { label: "C'est publié ?", short: "Publié ?", tone: "orange", icon: "question", blink: true },
  working: { label: "En cours", short: "En cours", tone: "orange", icon: "loader", blink: true },
  confirming: { label: "Vérification sur le compte", short: "Vérification", tone: "green", icon: "eye", blink: true },
  checking: { label: "Vérification sur ton profil", short: "Vérification", tone: "green", icon: "eye", blink: true },
  sending: { label: "Partie, vérification", short: "Vérification", tone: "green", icon: "eye", blink: true },
  posted: { label: "Publié", short: "Publié", tone: "green", icon: "check", blink: false },
  seen: { label: "Publié ✓ vu sur ton profil", short: "Publié ✓", tone: "green", icon: "eye", blink: false },
  retrying: { label: "Problème, le bot réessaie", short: "Nouvel essai", tone: "red", icon: "retry", blink: true },
  failed: { label: "Échec", short: "Échec", tone: "red", icon: "cross", blink: false },
  missed: { label: "Pas encore publié", short: "Pas publié", tone: "red", icon: "alert", blink: false },
  skipped: { label: "Passé", short: "Passé", tone: "grey", icon: "skip", blink: false },
  sent: { label: "Envoyé, pas confirmé", short: "Envoyé", tone: "grey", icon: "question", blink: false },
  unknown: { label: "Aucune nouvelle", short: "Rien", tone: "grey", icon: "question", blink: false },
  alert: { label: "À voir", short: "À voir", tone: "orange", icon: "alert", blink: false },
  empty: { label: "Aucun clip prévu", short: "Vide", tone: "grey", icon: "clock", blink: false },
};
export const TONE_HEX = { orange: "#f59e0b", green: "#22c55e", red: "#ef4444", grey: "#8b93a3" };
/** The status of a queue clip (clips.js) as a slot state. */
export const CLIP_STATE = { published: "posted", seen: "seen", checking: "checking", handed: "handed", due: "due", scheduled: "scheduled",
  auto: "auto", sending: "sending", missed: "missed", skipped: "skipped" };
const FROM_RECENT = { published: "posted", scheduled: "scheduled", failed: "failed" };
const MATCH_MS = 30 * 60_000;

/** The bot's own warnings ("the queue is running low") arrive as a failure dated midnight, or some minutes
 *  later, when nothing is ever posted: they are shown as a warning, not counted as a post. */
export const isBotAlert = x => x.state === "failed" && paris(x.at).h === 0 && paris(x.at).min < 20;

export function liveState(entry) {
  if (!entry || !STATES[entry.state]) return "unknown";
  // old entries of the first TikTok mode: sent to TikTok but not published by the bot
  if (entry.state === "posted" && /brouillon/i.test(entry.detail)) return "sent";
  return entry.state;
}

function nearest(items, at, used, window = MATCH_MS) {
  let best = null, gap = window;
  for (const it of items) {
    if (used.has(it)) continue;
    const g = Math.abs(it.at - at);
    if (g <= gap) { best = it; gap = g; }
  }
  if (best) used.add(best);
  return best;
}

export function plannedTimes(dayKey, times) {
  const [y, m, d] = dayKey.split("-").map(Number);
  return (times || []).map(t => { const [hh, mm] = t.split(":").map(Number); return parisDate(y, m, d, hh, mm); });
}

const fromEntry = e => ({ key: e.at.toISOString(), at: e.at, state: liveState(e), title: e.title, creator: e.creator, detail: e.detail, link: e.link });

/** What the bot reported for one Paris day. */
export const reportedSlots = (dayKey, live) => (live?.slots || []).filter(e => paris(e.at).key === dayKey).map(fromEntry);

/** Today's slots: one per planned time or clip of the queue, plus what the bot reported. */
export function queueSlots(dayKey, { clips, times, live }) {
  const today = clips.filter(c => paris(c.at).key === dayKey);
  const reported = (live?.slots || []).filter(e => paris(e.at).key === dayKey
    && ["working", "confirming", "posted", "retrying", "failed"].includes(e.state));
  const used = new Set(), told = new Set();
  const fromClip = c => {
    const slot = { key: c.id, id: c.id, at: c.at, state: CLIP_STATE[c.status], title: c.title, creator: c.creator, detail: "", link: c.link || "" };
    const e = nearest(reported, c.at, told, 5 * 60_000);
    if (e && c.status === "sending" && ["posted", "retrying", "failed"].includes(e.state)) return { ...slot, state: e.state, detail: e.detail, link: e.link };
    return slot;
  };
  const slots = plannedTimes(dayKey, times).map(at => {
    const clip = nearest(today, at, used);
    if (clip) return fromClip(clip);
    const e = nearest(reported, at, told);                  // it left the queue: refused, replaced…
    if (e) return fromEntry(e);
    return { key: at.toISOString(), at, state: "empty", title: "", creator: "", detail: "Aucun clip prévu pour ce créneau.", link: "" };
  });
  for (const c of today) if (!used.has(c)) slots.push(fromClip(c));
  // posts outside the queue (manual ones)
  for (const e of reported) if (!told.has(e) && !slots.some(sl => Math.abs(sl.at - e.at) < MATCH_MS)) slots.push(fromEntry(e));
  return slots.sort((a, b) => a.at - b.at);
}

/** Published / not published results known now, one per post. */
export function outcomes({ live, bot, queue }) {
  const out = [];
  for (const c of queue?.items || []) {
    if (c.state === "published") out.push({ at: c.at, state: "posted", title: c.title, detail: "", updated: c.publishedAt || queue.updated });
    else if (c.state === "missed") out.push({ at: c.at, state: "missed", title: c.title, detail: "", updated: queue.updated });
  }
  const seen = at => out.some(o => Math.abs(o.at - at) < MATCH_MS);
  for (const e of live?.slots || []) {
    const state = liveState(e);
    if ((state === "posted" || state === "failed") && (isBotAlert(e) || !seen(e.at))) out.push({ at: e.at, state, title: e.title, detail: e.detail, updated: e.updated });
  }
  for (const r of bot?.recent || []) {
    const state = FROM_RECENT[r.state];
    if (state === "scheduled" || seen(r.at)) continue;
    out.push({ at: r.at, state, title: r.title, detail: r.error, updated: bot.updated });
  }
  return out;
}
