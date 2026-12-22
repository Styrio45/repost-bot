// Turns the bot files and the live statuses into the day's posting slots.
import { paris, parisDate, addDays } from "./util.js";

/** Status colours: orange waiting, blinking orange working, blinking green checking,
 *  green published, blinking red retrying, red failed. Always shown with icon + words. */
export const STATES = {
  pending: { label: "En attente", short: "En attente", tone: "orange", icon: "clock", blink: false },
  scheduled: { label: "Programmé", short: "Programmé", tone: "orange", icon: "calendar", blink: false },
  due: { label: "À publier maintenant", short: "À publier", tone: "orange", icon: "bolt", blink: true },
  handed: { label: "C'est publié ?", short: "Publié ?", tone: "orange", icon: "question", blink: true },
  working: { label: "En cours", short: "En cours", tone: "orange", icon: "loader", blink: true },
  confirming: { label: "Vérification sur le compte", short: "Vérification", tone: "green", icon: "eye", blink: true },
  checking: { label: "Vérification sur ton profil", short: "Vérification", tone: "green", icon: "eye", blink: true },
  posted: { label: "Publié", short: "Publié", tone: "green", icon: "check", blink: false },
  seen: { label: "Publié ✓ vu sur ton profil", short: "Publié ✓", tone: "green", icon: "eye", blink: false },
  retrying: { label: "Problème, le bot réessaie", short: "Nouvel essai", tone: "red", icon: "retry", blink: true },
  failed: { label: "Échec", short: "Échec", tone: "red", icon: "cross", blink: false },
  missed: { label: "Pas encore publié", short: "Pas publié", tone: "red", icon: "alert", blink: false },
  skipped: { label: "Passé", short: "Passé", tone: "grey", icon: "skip", blink: false },
  sent: { label: "Envoyé, pas confirmé", short: "Envoyé", tone: "grey", icon: "question", blink: false },
  unknown: { label: "Aucune nouvelle", short: "Rien", tone: "grey", icon: "question", blink: false },
  empty: { label: "Aucun clip prévu", short: "Vide", tone: "grey", icon: "clock", blink: false },
};
export const TONE_HEX = { orange: "#f59e0b", green: "#22c55e", red: "#ef4444", grey: "#8b93a3" };
/** The status of a queue clip (clips.js) as a slot state. */
export const CLIP_STATE = { published: "posted", seen: "seen", checking: "checking", handed: "handed", due: "due", scheduled: "scheduled", missed: "missed", skipped: "skipped" };
const FROM_RECENT = { published: "posted", scheduled: "scheduled", failed: "failed" };
const MATCH_MS = 30 * 60_000;

/** The bot's own warnings ("the queue is running low") arrive as a failure dated midnight,
 *  when nothing is ever posted: they are shown as a warning, not counted as a post. */
export const isBotAlert = x => x.state === "failed" && paris(x.at).h === 0 && paris(x.at).min === 0;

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

function slotFrom(at, { entry, recent, queued, now }) {
  let state;
  if (entry) {
    state = liveState(entry);
    if (recent && ["pending", "working", "unknown"].includes(state) && ["published", "failed"].includes(recent.state)) state = FROM_RECENT[recent.state];
  } else if (recent) state = FROM_RECENT[recent.state];
  else if (at > now || now - at < MATCH_MS) state = "pending";
  else state = "unknown";
  const late = state === "pending" && now - at > 5 * 60_000;
  return {
    key: at.toISOString(), at, state,
    title: entry?.title || recent?.title || queued?.title || "",
    creator: entry?.creator || recent?.creator || queued?.creator || "",
    detail: entry?.detail || recent?.error || (late ? "Prévu à cette heure, pas encore de nouvelle." : ""),
    link: entry?.link || recent?.link || "",
    updated: entry?.updated || null,
  };
}

/** Every slot of one Paris day: the planned times plus any extra post (manual, late...). */
export function daySlots(dayKey, { bot, live, now = new Date() }) {
  const entries = (live?.slots || []).filter(e => Math.abs(e.at - parisDate(...dayKey.split("-").map(Number), 12, 0)) < 36 * 3600_000);
  const recent = bot?.recent || [], queue = bot?.queue || [];
  const usedE = new Set(), usedR = new Set(), usedQ = new Set();
  const slots = plannedTimes(dayKey, bot?.times).map(at => slotFrom(at, {
    entry: nearest(entries, at, usedE), recent: nearest(recent, at, usedR), queued: nearest(queue, at, usedQ), now,
  }));
  for (const entry of entries) {
    if (usedE.has(entry) || paris(entry.at).key !== dayKey) continue;
    slots.push(slotFrom(entry.at, { entry, recent: nearest(recent, entry.at, usedR, 10 * 60_000), queued: null, now }));
  }
  for (const r of recent) {
    if (usedR.has(r) || paris(r.at).key !== dayKey) continue;
    if (slots.some(sl => Math.abs(sl.at - r.at) < 5 * 60_000)) continue;
    slots.push(slotFrom(r.at, { entry: null, recent: r, queued: null, now }));
  }
  return slots.sort((a, b) => a.at - b.at);
}

/** Today's slots from the publishing queue (phone mode): one per planned time or clip. */
export function queueSlots(dayKey, { clips, times, live, now = new Date() }) {
  const today = clips.filter(c => paris(c.at).key === dayKey);
  const used = new Set();
  const fromClip = c => ({
    key: c.id, id: c.id, at: c.at, state: CLIP_STATE[c.status], title: c.title, creator: c.creator,
    detail: c.status === "checking" ? "Le bot vérifie que la vidéo est bien sur ton profil." : "", link: c.link || "",
  });
  const slots = plannedTimes(dayKey, times).map(at => {
    const clip = nearest(today, at, used);
    if (clip) return fromClip(clip);
    return { key: at.toISOString(), at, state: "empty", title: "", creator: "", detail: "Aucun clip prévu pour ce créneau.", link: "" };
  });
  for (const c of today) if (!used.has(c)) slots.push(fromClip(c));
  // posts the bot reports outside the queue (older mode, manual posts)
  for (const e of live?.slots || []) {
    if (paris(e.at).key !== dayKey || !["working", "confirming", "posted", "retrying", "failed"].includes(e.state)) continue;
    if (slots.some(sl => Math.abs(sl.at - e.at) < MATCH_MS)) continue;
    slots.push(slotFrom(e.at, { entry: e, now }));
  }
  return slots.sort((a, b) => a.at - b.at);
}

/** Next automatic post (Buffer mode): from the queue, else the next planned time. */
export function nextPost(now, bot) {
  const today = paris(now).key;
  const candidates = [...(bot?.queue || []).map(q => q.at), ...plannedTimes(today, bot?.times), ...plannedTimes(addDays(today, 1), bot?.times)]
    .filter(at => at > now).sort((a, b) => a - b);
  if (!candidates.length) return null;
  const at = candidates[0];
  const q = (bot?.queue || []).find(x => Math.abs(x.at - at) <= MATCH_MS);
  return { at, title: q?.title || "", creator: q?.creator || "" };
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
    if ((state === "posted" || state === "failed") && !seen(e.at)) out.push({ at: e.at, state, title: e.title, detail: e.detail, updated: e.updated });
  }
  for (const r of bot?.recent || []) {
    const state = FROM_RECENT[r.state];
    if (state === "scheduled" || seen(r.at)) continue;
    out.push({ at: r.at, state, title: r.title, detail: r.error, updated: bot.updated });
  }
  return out;
}
