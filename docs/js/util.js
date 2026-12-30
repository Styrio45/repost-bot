// Small shared helpers: French formatting, Europe/Paris time, DOM building without innerHTML.

export const TZ = "Europe/Paris";

/* ---------- numbers ---------- */
const nf = new Intl.NumberFormat("fr-FR");
const cf = new Intl.NumberFormat("fr-FR", { notation: "compact", maximumFractionDigits: 1 });
const nf1 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

export const num = v => (typeof v === "number" && Number.isFinite(v) ? v : null);
export const fmt = v => (v == null ? "—" : nf.format(Math.round(v)));
export const compact = v => (v == null ? "—" : Math.abs(v) < 10000 ? nf.format(Math.round(v)) : cf.format(v));
export const fmt1 = v => (v == null ? "—" : nf1.format(v));
export const pctText = v => (v == null ? "—" : nf1.format(v) + " %");
export const signed = v => (v == null ? "—" : (v > 0 ? "+" : "") + compact(v));
export const plural = (n, one, many) => `${fmt(n)} ${Math.abs(n) >= 2 ? many : one}`;

/* ---------- Paris time ---------- */
const partsFmt = new Intl.DateTimeFormat("en-CA", {
  timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});
/** How far ahead of UTC Paris is (ms). Asking the calendar is slow: once a month, or once an hour in the months it changes. */
const ahead = new Map();
function offset(ms) {
  const at = new Date(ms), month = at.getUTCFullYear() * 12 + at.getUTCMonth(), hour = Math.floor(ms / 36e5);
  const ask = t => {
    const p = {};
    for (const x of partsFmt.formatToParts(t)) p[x.type] = +x.value;
    return Date.UTC(p.year, p.month - 1, p.day, p.hour % 24, p.minute) - t;
  };
  if (!ahead.has(month)) {
    const first = ask(Date.UTC(0, month)), last = ask(Date.UTC(0, month + 1) - 36e5);
    ahead.set(month, first === last ? first : null);
  }
  const all = ahead.get(month);
  if (all != null) return all;
  if (!ahead.has("h" + hour)) ahead.set("h" + hour, ask(hour * 36e5));
  return ahead.get("h" + hour);
}

/** Calendar parts of a Date as seen in Paris. wd: 0 = Monday. */
export function paris(date) {
  const p = new Date(+date + offset(+date));
  return {
    y: p.getUTCFullYear(), m: p.getUTCMonth() + 1, d: p.getUTCDate(), h: p.getUTCHours(), min: p.getUTCMinutes(), s: p.getUTCSeconds(),
    wd: (p.getUTCDay() + 6) % 7, key: p.toISOString().slice(0, 10),
  };
}

/** The instant at which it is y-m-d h:min in Paris (handles summer/winter time). */
export function parisDate(y, m, d, h = 0, min = 0) {
  const wanted = Date.UTC(y, m - 1, d, h, min);
  let guess = wanted;
  for (let i = 0; i < 2; i++) {
    const p = paris(new Date(guess));
    guess += wanted - Date.UTC(p.y, p.m - 1, p.d, p.h, p.min);
  }
  return new Date(guess);
}

/* day keys ("2026-12-22") are calendar days; arithmetic is done at noon UTC */
export const keyDate = k => new Date(k + "T12:00:00Z");
export const addDays = (k, n) => new Date(keyDate(k).getTime() + n * 864e5).toISOString().slice(0, 10);
export const daysBetween = (a, b) => Math.round((keyDate(b) - keyDate(a)) / 864e5);
export const addMonths = (ym, n) => {
  const [y, m] = ym.split("-").map(Number), t = y * 12 + (m - 1) + n;
  return `${Math.floor(t / 12)}-${String((t % 12) + 1).padStart(2, "0")}`;
};

const inParis = opts => new Intl.DateTimeFormat("fr-FR", { timeZone: TZ, ...opts });
const inUTC = opts => new Intl.DateTimeFormat("fr-FR", { timeZone: "UTC", ...opts });
const timeF = inParis({ hour: "2-digit", minute: "2-digit" });
const clockF = inParis({ hour: "2-digit", minute: "2-digit", second: "2-digit" });
const longDayF = inParis({ weekday: "long", day: "numeric", month: "long" });
const shortDayF = inParis({ weekday: "short", day: "numeric", month: "short" });
const fullDateF = inParis({ day: "numeric", month: "long", year: "numeric" });
const keyShortF = inUTC({ day: "numeric", month: "short" });
const keyLongF = inUTC({ weekday: "long", day: "numeric", month: "long", year: "numeric" });
const keyMediumF = inUTC({ day: "numeric", month: "short", year: "numeric" });
const keyDayF = inUTC({ day: "numeric", month: "long" });

export const upperFirst = t => t.charAt(0).toLocaleUpperCase("fr-FR") + t.slice(1);
export const fmtTime = d => timeF.format(d);
export const fmtClock = d => clockF.format(d);
export const fmtDayLong = d => longDayF.format(d);
export const fmtDayShort = d => shortDayF.format(d);
export const fmtFullDate = d => fullDateF.format(d);
export const fmtKey = k => keyShortF.format(keyDate(k));
export const fmtKeyLong = k => keyLongF.format(keyDate(k));
export const fmtKeyMedium = k => keyMediumF.format(keyDate(k));
export const fmtKeyDay = k => keyDayF.format(keyDate(k)).replace(/^1 /, "1er ").replace(" ", "\u00a0");
export const MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
export const DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"];
export const fmtMonth = (ym, long) => {
  const [y, m] = ym.split("-").map(Number);
  return long ? `${MONTHS[m - 1]} ${y}` : `${MONTHS[m - 1]} ${String(y).slice(2)}`;
};

/* ---------- periods ---------- */
/** The last row of a daily history on that day or before it. */
export const lastAt = (rows, key) => { let found = null; for (const r of rows) { if (r.d > key) break; found = r; } return found; };

/** A period cut in days, weeks or months, for a chart. */
export function buckets(from, to, force) {
  const days = daysBetween(from, to) + 1, unit = force || (days <= 35 ? "day" : days <= 190 ? "week" : "month"), list = [];
  if (unit === "day") {
    for (let i = 0; i < days; i++) { const k = addDays(from, i); list.push({ from: k, to: k, x: fmtKey(k), title: fmtKeyLong(k) }); }
  } else if (unit === "week") {
    for (let i = Math.ceil(days / 7) - 1; i >= 0; i--) {
      const b = addDays(to, -7 * i), a = addDays(b, -6) < from ? from : addDays(b, -6);
      list.push({ from: a, to: b, x: fmtKey(a), title: `Semaine du ${fmtKey(a)} au ${fmtKeyMedium(b)}` });
    }
  } else {
    for (let ym = from.slice(0, 7); ym <= to.slice(0, 7); ym = addMonths(ym, 1)) {
      const first = `${ym}-01`, last = addDays(`${addMonths(ym, 1)}-01`, -1);
      list.push({ from: first < from ? from : first, to: last > to ? to : last, x: fmtMonth(ym), title: fmtMonth(ym, true) });
    }
  }
  return { unit, list };
}

/** "il y a 3 min" for a past instant */
export function ago(date, now = new Date()) {
  const s = Math.max(0, Math.round((now - date) / 1000));
  if (s < 60) return `il y a ${s} s`;
  if (s < 3600) return `il y a ${Math.round(s / 60)} min`;
  if (s < 86400) return `il y a ${Math.round(s / 3600)} h`;
  return `il y a ${Math.round(s / 86400)} j`;
}

/* ---------- DOM (text is always inserted as text: titles come from strangers) ---------- */
const SVGNS = "http://www.w3.org/2000/svg";
/** French punctuation never starts a line: « ? », « ! », « : » stay with their word. */
const held = text => text.replace(/ (?=[?!:;»])/g, "\u00a0").replace(/« /g, "«\u00a0");

function apply(node, attrs, kids) {
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") node.setAttribute("class", v);
    else if (k === "text") node.textContent = v;
    else if (k === "style" && typeof v === "object") for (const [p, val] of Object.entries(v)) node.style.setProperty(p, val);
    else if (k === "dataset") Object.assign(node.dataset, v);
    else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid == null || kid === false) continue;
    node.append(kid instanceof Node ? kid : /^(code|pre|textarea)$/i.test(node.tagName) ? String(kid) : held(String(kid)));
  }
  return node;
}
export const h = (tag, attrs, ...kids) => apply(document.createElement(tag), attrs, kids);
export const s = (tag, attrs, ...kids) => apply(document.createElementNS(SVGNS, tag), attrs, kids);
export const clear = node => (node.replaceChildren(), node);
export const $ = sel => document.querySelector(sel);

/** Only web links are clickable (a javascript: link in the data must never run). */
export function safeUrl(u) {
  if (!u || typeof u !== "string") return null;
  try {
    const url = new URL(u, location.href);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch { return null; }
}
export const extLink = (url, ...kids) => {
  const u = safeUrl(url);
  return u ? h("a", { href: u, target: "_blank", rel: "noopener" }, ...kids) : h("span", null, ...kids);
};

/** A post title without its hashtags and credit line, kept short. */
export function cleanTitle(t, max = 80) {
  const s = String(t || "").replace(/#\S+/g, "").replace(/(all )?credits? to.*$/i, "").replace(/\s+/g, " ").trim();
  if (!s || /^[•·.\-–—]+$/.test(s)) return "";
  return s.length > max ? s.slice(0, max - 1).trimEnd() + "…" : s;
}

/* ---------- storage (may be unavailable in private mode) ---------- */
export const store = {
  get(key) { try { return JSON.parse(localStorage.getItem(key)); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* ignore */ } },
};

export const motion = matchMedia("(prefers-reduced-motion: reduce)");
export const reducedMotion = () => motion.matches;

/** Count a number up on its first appearance, or from its previous value when it changes. */
export function countUp(node, value, format = compact, duration = 800, from = 0) {
  if (value == null || reducedMotion() || Math.abs(value - from) < (from ? 1 : 10)) { node.textContent = format(value); return; }
  const t0 = performance.now();
  const step = t => {
    const k = Math.min(1, (t - t0) / duration), e = 1 - Math.pow(1 - k, 3);
    node.textContent = format(k < 1 ? Math.round(from + (value - from) * e) : value);
    if (k < 1 && node.isConnected) requestAnimationFrame(step);
    else node.textContent = format(value);
  };
  node.textContent = format(from);
  requestAnimationFrame(step);
}

/** Desktop only: cards lean towards the mouse (a small 3D effect). */
export function tilt(node) {
  if (!matchMedia("(hover: hover) and (pointer: fine)").matches) return node;
  node.classList.add("tilt");
  node.addEventListener("pointermove", e => {
    if (reducedMotion()) return;
    const r = node.getBoundingClientRect();
    node.style.setProperty("--rx", `${((0.5 - (e.clientY - r.top) / r.height) * 7).toFixed(2)}deg`);
    node.style.setProperty("--ry", `${(((e.clientX - r.left) / r.width - 0.5) * 9).toFixed(2)}deg`);
    node.style.setProperty("--mx", `${(((e.clientX - r.left) / r.width) * 100).toFixed(1)}%`);
    node.style.setProperty("--my", `${(((e.clientY - r.top) / r.height) * 100).toFixed(1)}%`);
  });
  node.addEventListener("pointerleave", () => { node.style.setProperty("--rx", "0deg"); node.style.setProperty("--ry", "0deg"); });
  return node;
}

export function toast(message, ms = 3200) {
  const box = document.getElementById("toast");
  box.textContent = message;
  box.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => box.classList.remove("show"), ms);
}
