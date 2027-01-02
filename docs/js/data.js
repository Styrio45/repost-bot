// Loads the bot's data files and the live post statuses, and normalises them
// (every field may be missing or null).
import { num, store, safeUrl } from "./util.js";
import { native } from "./native.js";

const LIVE_URL = "https://api.github.com/repos/Styrio45/repost-bot/contents/data/slots.json?ref=pc-status";
export const LIVE_GAP = 90_000;           // GitHub allows 60 anonymous reads per hour
const FILES_EVERY = 5 * 60_000;

/** undefined = not loaded yet, null = not available */
export const data = {
  tiktok: undefined, bot: undefined, insta: undefined, queue: undefined, app: undefined, snap: undefined, stock: undefined, comments: undefined, words: undefined, black: undefined, mix: undefined, tube: undefined,
  live: null, liveAt: 0, liveError: null, liveNextAt: 0,
};

const listeners = new Set();
export const subscribe = fn => { listeners.add(fn); return () => listeners.delete(fn); };
function emit(kind) {
  for (const fn of listeners) {
    try { fn(kind); } catch (e) { console.error(e); }
  }
}

/* ---------- normalisers ---------- */
const str = v => (typeof v === "string" ? v : "");
const date = v => { const d = v ? new Date(v) : null; return d && !isNaN(d) ? d : null; };
const list = v => (Array.isArray(v) ? v.filter(x => x && typeof x === "object") : []);
const obj = v => (v && typeof v === "object" ? v : {});

function normTikTok(raw) {
  const a = obj(raw.account);
  return {
    updated: date(raw.updated),
    account: {
      username: str(a.username).replace(/^@/, ""), followers: num(a.followers), following: num(a.following),
      likes: num(a.likes), videos: num(a.videos),
    },
    history: list(raw.history)
      .filter(r => /^\d{4}-\d{2}-\d{2}$/.test(r.d))
      .map(r => ({ d: r.d, followers: num(r.followers), likes: num(r.likes), views: num(r.views), videos: num(r.videos), up: num(r.up), down: num(r.down) }))
      .sort((a, b) => a.d.localeCompare(b.d)),
    readings: list(raw.readings).map(r => ({ at: date(r.t), followers: num(r.followers) }))
      .filter(r => r.at && r.followers != null).sort((a, b) => a.at - b.at),
    videos: list(raw.videos)
      .map(v => ({
        id: str(String(v.id ?? "")), at: date(v.t), title: str(v.title), link: str(v.link), creator: str(v.creator),
        views: num(v.views), likes: num(v.likes), comments: num(v.comments), shares: num(v.shares),
        saves: num(v.saves), duration: num(v.duration), bot: v.bot === true,
      }))
      .filter(v => v.at)
      .sort((a, b) => b.at - a.at),
  };
}

function normBot(raw) {
  const r = obj(raw.reserve), t = obj(raw.totals), a = obj(raw.aside);
  return {
    updated: date(raw.updated),
    queue: list(raw.queue).map(q => ({ at: date(q.at), title: str(q.title), creator: str(q.creator) }))
      .filter(q => q.at).sort((a, b) => a.at - b.at),
    recent: list(raw.recent).map(q => ({
      at: date(q.at), title: str(q.title), creator: str(q.creator), link: str(q.link), error: str(q.error),
      state: ["published", "scheduled", "failed"].includes(q.state) ? q.state : "scheduled",
    })).filter(q => q.at).sort((a, b) => b.at - a.at),
    reserve: { ready: num(r.ready), later: num(r.later), creators: num(r.creators) },
    aside: num(a.total) ? { total: num(a.total), posted: num(a.posted) ?? 0, held: num(a.held) ?? 0, apart: num(a.apart) ?? 0 } : null,
    times: (Array.isArray(raw.times) ? raw.times : []).filter(x => /^\d{1,2}:\d{2}$/.test(x)),
    totals: { posted: num(t.posted_30d), failed: num(t.failed_30d) },
  };
}

const https = v => (/^https?:\/\//i.test(str(v)) ? v : "");

function normGoal(g) {
  const days = num(g?.days), perDay = num(g?.per_day);
  if (!days || !perDay) return null;
  const isDay = x => /^\d{4}-\d{2}-\d{2}$/.test(x), b = obj(g.before);       // before that day: fewer posts a day
  return { start: isDay(g.start) ? g.start : null, days, perDay, done: num(g.done) ?? 0,
    before: isDay(b.until) && num(b.per_day) ? { until: b.until, perDay: num(b.per_day) } : null };
}

function normQueue(raw) {
  return {
    updated: date(raw.updated),
    goal: normGoal(raw.goal),
    account: str(raw.account).replace(/^@/, ""),
    times: (Array.isArray(raw.times) ? raw.times : []).filter(x => /^\d{1,2}:\d{2}$/.test(x)),
    auto: raw.mode === "auto", stopped: str(raw.stopped),      // clips go out by themselves; what is wrong with that
    setup: obj(raw.setup),                                     // your steps, as far as the bot could check them
    items: [...list(raw.items), ...list(raw.auto)]
      .map(x => ({
        id: str(x.id), at: date(x.at), title: str(x.title), creator: str(x.creator), caption: str(x.caption),
        video: https(x.video), thumb: https(x.thumb), bytes: num(x.bytes), duration: num(x.duration),
        source: https(x.source), link: https(x.link), publishedAt: date(x.published_at),
        state: ["ready", "published", "missed"].includes(x.state) ? x.state : "ready", auto: x.auto === true,
      }))
      .filter(x => x.at && /^[A-Za-z0-9_-]+$/.test(x.id))
      .sort((a, b) => a.at - b.at),
  };
}

/** What people write under your videos: numbers only. "todo": the videos to look at; sure: somebody
 *  asks to take them down; out: their creator will not be reposted. "out": the prints of all those who will not. */
function normComments(raw) {
  const counts = v => Object.fromEntries(Object.entries(obj(v)).map(([k, n]) => [k, num(n) ?? 0]));
  return {
    updated: date(raw.updated), total: num(raw.total) ?? 0, week: num(raw.week) ?? 0, gone: (Array.isArray(raw.gone) ? raw.gone : []).map(String),
    out: (Array.isArray(raw.out) ? raw.out : []).map(String),
    kinds: counts(raw.kinds), wishes: Object.entries(counts(raw.wishes)),
    videos: Object.entries(obj(raw.videos)).map(([id, k]) => ({ id, n: Object.values(counts(k)).reduce((a, b) => a + b, 0) })).sort((a, b) => b.n - a.n),
    todo: list(raw.todo).map(v => ({ id: str(v.id), title: str(v.title), link: https(v.link), on: str(v.on), sure: v.sure === true, out: v.out === true }))
      .filter(v => v.link && /^\d{4}-\d{2}-\d{2}$/.test(v.on)),
  };
}

/** The comments themselves, closed: words.js opens them. */
const normWords = raw => ({ for: str(raw.for), boxes: list(raw.boxes).map(b => ({ id: str(b.id), at: date(b.at), box: str(b.box) })).filter(b => b.at && b.box) });

/** The blacklist. Who it is: closed too. n: how many of their videos the bot would recognise. */
const normBlack = raw => ({ for: str(raw.for), who: list(raw.who).map(w => ({ id: str(w.id), box: str(w.box), n: num(w.n) ?? 0 })).filter(w => w.id) });

/** What each kind of video brings, and how many of it the bot posts a week (bot/trends.py). */
function normMix(raw) {
  const kinds = list(raw.kinds).filter(k => ["voice-over", "lore", "animation", "edit", "meme", "other", "dub"].includes(k.kind)).map(k => ({
    kind: k.kind, videos: num(k.videos) ?? 0, attraction: num(k.attraction) ?? 1, trend: str(k.trend), views: num(k.views), reactions: num(k.reactions),
    week: num(k.week) ?? 0, usual: num(k.usual) ?? 0, ready: num(k.ready) ?? 0,
    best: k.best ? { title: str(k.best.title), link: https(k.best.link), views: num(k.best.views) ?? 0 } : null,
  }));
  return kinds.length ? { updated: date(raw.updated), days: num(raw.days) ?? 42, videos: num(raw.videos) ?? 0, aside: num(raw.aside) ?? 0, kinds } : null;
}

/** The videos chosen on YouTube, and what your computer has brought (bot/youtube.py). */
function normTube(raw) {
  const pc = obj(raw.pc), seen = date(pc.seen), until = str(pc.until);
  const wanted = list(raw.wanted).map(v => ({ id: str(v.id), title: str(v.title), by: str(v.by), sec: num(v.sec), kind: str(v.kind), example: v.example === true })).filter(v => /^[\w-]{11}$/.test(v.id));
  return num(raw.release) ? { ready: num(raw.ready) ?? 0, waiting: num(raw.waiting) ?? 0, posted: num(raw.posted) ?? 0, pc: seen && { seen, say: str(pc.say), until: /^\d{4}-\d\d-\d\d$/.test(until) ? until : "" }, wanted } : null;
}

const normApp = raw => ({ version: num(raw.version), url: safeUrl(raw.url) || "" });

/** What the videos already on a Snapchat account say (read once, on a given day). */
function normStudy(raw) {
  const x = obj(raw), best = list(x.best).map(b => ({ views: num(b.views), title: str(b.title) })).filter(b => b.title);
  const two = v => (Array.isArray(v) && v.length === 2 ? v : null);
  return best.length ? { on: str(x.on), videos: num(x.videos), counted: num(x.counted), side: num(x.side), middle: num(x.middle), batch: num(x.batch), best, full: two(x.full), good: two(x.good), bad: two(x.bad) } : null;
}

/** The videos of the Snapchat accounts: those that wait (snapstock.json) and those that were used (snap.json). */
const videos = raw => list(raw).map(x => ({
  id: str(x.id), title: str(x.title), creator: str(x.creator), caption: str(x.caption), video: https(x.video), thumb: https(x.thumb),
  duration: num(x.duration), state: str(x.state), at: date(x.at), link: https(x.link), views: num(x.views), why: str(x.why),
})).filter(x => /^[\w-]{2,60}$/.test(x.id));
const normStock = raw => Object.fromEntries(Object.entries(obj(raw.accounts)).map(([id, items]) => [id, videos(items)]));
const normSnap = raw => ({
  setup: obj(raw.setup), stopped: str(raw.stopped), clientId: str(raw.client_id),
  accounts: list(raw.accounts).filter(a => /^[a-z][a-z0-9-]{0,19}$/.test(a.id)).map(a => ({
    id: a.id, title: str(a.title) || a.id, icon: str(a.icon) || "camera", name: str(a.name).replace(/^@/, ""),
    followers: num(a.followers), linked: a.linked === true, problem: str(a.problem),
    study: normStudy(a.study), items: videos(a.items).filter(x => x.at),
    creators: list(a.creators).filter(c => /^[\w.]{2,24}$/.test(c.name) && c.state !== "no")
      .map(c => ({ name: c.name, about: str(c.about), link: https(c.link) || `https://www.tiktok.com/@${c.name}`, yes: c.state === "yes" })),
  })),
});

function normInsta(raw) {
  const p = obj(raw.profile);
  return {
    generated: date(raw.generated),
    profile: { username: str(p.username), followers: num(p.followers_count), posts: num(p.media_count) },
    posts: list(raw.posts)
      .map(x => ({
        at: date(x.t), title: str(x.title), link: str(x.link), creator: str(x.credit), style: str(x.style), topic: str(x.topic),
        views: num(x.views), likes: num(x.likes), comments: num(x.comments), shares: num(x.shares), saves: num(x.saved),
        duration: null, bot: false,
      }))
      .filter(x => x.at)
      .sort((a, b) => b.at - a.at),
  };
}

function normLive(raw) {
  const slots = obj(raw.slots);
  return {
    updated: date(raw.updated),
    slots: Object.entries(slots)
      .map(([key, v]) => ({
        key, at: date(key), state: str(obj(v).state), title: str(obj(v).title), creator: str(obj(v).creator),
        detail: str(obj(v).detail), link: str(obj(v).link), updated: date(obj(v).updated),
      }))
      .filter(e => e.at)
      .sort((a, b) => a.at - b.at),
  };
}

/** The freshest account numbers: the phone's own reading or tiktok.json's, whichever is newer. */
export function accountReading() {
  const d = data.tiktok, p = native.available ? native.info?.profile : null;
  const bot = d ? { followers: d.account.followers, likes: d.account.likes, videos: d.account.videos, at: d.updated, by: "bot" } : null;
  const t = num(p?.t);
  if (!t) return bot;
  const phone = { followers: num(p.followers), likes: num(p.likes), videos: num(p.videos), at: new Date(t), by: "phone" };
  if (!bot) return phone;
  const [fresh, old] = !bot.at || phone.at >= bot.at ? [phone, bot] : [bot, phone];
  return {
    followers: fresh.followers ?? old.followers, likes: fresh.likes ?? old.likes, videos: fresh.videos ?? old.videos,
    at: fresh.at, by: fresh.by,
  };
}

/* ---------- data files (same site) ---------- */
const signatures = {}, PATIENCE = 1500;
/** The network is slow: what was read the last time is shown while we wait. */
async function lastTime(name, url, norm) {
  await new Promise(r => setTimeout(r, PATIENCE));
  try {
    const kept = data[name] === undefined && await caches.match(new URL(url, location.href).href);
    const value = kept && norm(await kept.json());
    if (value && data[name] === undefined) { data[name] = value; emit(name); }
  } catch { /* nothing kept, or no cache in this browser */ }
}
async function loadFile(name, url, norm) {
  if (data[name] === undefined) lastTime(name, url, norm);
  try {
    const r = await fetch(url, { cache: "no-cache" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const text = await r.text();
    if (signatures[name] === text && data[name]) return;
    signatures[name] = text;
    data[name] = norm(JSON.parse(text));
    emit(name);
  } catch (e) {
    if (data[name] === undefined) { data[name] = null; emit(name); }
    if (!(e instanceof Error && e.message === "HTTP 404")) console.warn(`${url}: ${e.message}`);
  }
}
let filesAt = 0;
export function refreshFiles() {
  filesAt = Date.now();
  const files = [loadFile("queue", "data/queue.json", normQueue), loadFile("bot", "data/bot.json", normBot),
    loadFile("tiktok", "data/tiktok.json", normTikTok), loadFile("snap", "data/snap.json", normSnap),
    loadFile("stock", "data/snapstock.json", normStock), loadFile("comments", "data/comments.json", normComments),
    loadFile("words", "data/words.json", normWords), loadFile("black", "data/left_out.json", normBlack), loadFile("mix", "data/mix.json", normMix),
    loadFile("tube", "data/youtube.json", normTube)];
  // only the Android app cares about its own updates (avoids a 404 in browsers)
  if (native.available || native.inWebView) files.push(loadFile("app", "data/app.json", normApp));
  return Promise.all(files);
}
let instaLoading;
export function loadArchive() {
  instaLoading ||= loadFile("insta", "stats.json", normInsta).then(() => { if (!data.insta) instaLoading = null; });
  return instaLoading;
}

/* ---------- live statuses (GitHub API, throttled across reloads and tabs) ---------- */
const CACHE = "astra.live", TRIED = "astra.liveTry";
let timer = 0;

function readCache() {
  const c = store.get(CACHE);
  if (c?.data && c.at > data.liveAt) {
    data.live = normLive(c.data); data.liveAt = c.at; data.liveError = null;
    emit("live");
  }
}
const nextAllowed = () => Math.min((store.get(TRIED) || 0) + LIVE_GAP, Date.now() + 3600_000);

function schedule() {
  clearTimeout(timer);
  if (document.hidden) return;
  const wait = Math.max(0, nextAllowed() - Date.now());
  data.liveNextAt = Date.now() + wait;
  timer = setTimeout(pollLive, wait);
}

async function pollLive() {
  if (document.hidden) return;
  if (Date.now() < nextAllowed()) return schedule();
  store.set(TRIED, Date.now());
  try {
    const r = await fetch(LIVE_URL, { headers: { Accept: "application/vnd.github.raw+json" }, cache: "no-store" });
    if (r.status === 403 || r.status === 429) {
      const reset = Number(r.headers.get("x-ratelimit-reset")) * 1000;
      if (reset > Date.now()) store.set(TRIED, reset - LIVE_GAP);
      throw Object.assign(new Error("limit"), { limit: true });
    }
    if (!r.ok) throw new Error("HTTP " + r.status);
    const raw = await r.json();
    data.live = normLive(raw); data.liveAt = Date.now(); data.liveError = null;
    store.set(CACHE, { at: data.liveAt, data: raw });
    emit("live");
  } catch (e) {
    data.liveError = e.limit ? "limite de GitHub atteinte, nouvel essai plus tard"
      : navigator.onLine === false ? "hors ligne" : "statut illisible pour le moment";
    emit("liveError");
  }
  schedule();
}

/** Manual refresh: returns the number of seconds to wait if it is too soon. */
export function refreshNow() {
  const wait = Math.ceil((nextAllowed() - Date.now()) / 1000);
  refreshFiles();
  if (wait > 0) return wait;
  pollLive();
  return 0;
}

export function start() {
  readCache();
  refreshFiles();
  schedule();
  setInterval(() => { if (!document.hidden) refreshFiles(); }, FILES_EVERY);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { clearTimeout(timer); return; }
    readCache();
    if (Date.now() - filesAt > 60_000) refreshFiles();
    schedule();
  });
  addEventListener("focus", () => { if (Date.now() - filesAt > 60_000) refreshFiles(); });
  addEventListener("online", () => { refreshFiles(); schedule(); emit("conn"); });
  addEventListener("offline", () => emit("conn"));
  addEventListener("storage", e => { if (e.key === CACHE) readCache(); });   // another tab polled
}
