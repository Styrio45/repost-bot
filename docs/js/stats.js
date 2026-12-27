// Statistics, used for TikTok (with daily account history) and for the Instagram archive.
// Two definitions are always spelled out on screen: what the ACCOUNT gained each day (history),
// and the totals of the VIDEOS PUBLISHED during a period (by publication date).
import {
  h, clear, paris, addDays, addMonths, daysBetween, keyDate, fmtKey, fmtKeyLong, fmtKeyMedium, fmtMonth, fmtTime,
  fmtFullDate, MONTHS, DAYS, fmt, compact, fmt1, cleanTitle, store, countUp, tilt, safeUrl, ago, upperFirst,
} from "./util.js";
import { icon } from "./icons.js";
import { lineChart, compareChart, barChart, changeBadge } from "./charts.js";
import { createSkyline } from "./skyline.js";
import { accountReading } from "./data.js";

const METRICS = [
  { k: "views", label: "Vues", unit: "vues", gain: "Vues gagnées" },
  { k: "likes", label: "Likes", unit: "likes", gain: "Likes gagnés" },
  { k: "shares", label: "Partages", unit: "partages" },
  { k: "comments", label: "Commentaires", unit: "commentaires" },
  { k: "saves", label: "Enregistrements", unit: "enregistrements" },
  { k: "followers", label: "Abonnés", unit: "abonnés", historyOnly: true },
];
const small = matchMedia("(max-width: 699px)");
const UNIT_TEXT = { day: "jour par jour", week: "semaine par semaine", month: "mois par mois" };
const STYLE_FR = { meme: "Memes / parodies", edit: "Edits / cinématiques", lore: "Lore", animation: "Animations", other: "Autres" };

const sum = (list, k) => list.reduce((a, p) => a + (p[k] ?? 0), 0);
const known = (list, k) => list.filter(p => p[k] != null);
const avg = (list, k) => { const l = known(list, k); return l.length ? sum(l, k) / l.length : 0; };
const inRange = (posts, from, to) => posts.filter(p => p.key >= from && p.key <= to);
const lastAt = (rows, key) => { let found = null; for (const r of rows) { if (r.d > key) break; found = r; } return found; };

/** Gain of a cumulated counter during [from, to]; null when nothing was measured. */
function gained(rows, field, from, to) {
  if (!rows?.length) return null;
  const end = lastAt(rows, to);
  if (!end || end.d < from) return null;
  const base = lastAt(rows, addDays(from, -1));
  if (base) return { v: end[field] - base[field], full: true };
  if (rows[0] === end) return null;
  return { v: end[field] - rows[0][field], full: false, since: rows[0].d };
}

function prepare(src) {
  const posts = src.posts.map(p => {
    const q = paris(p.at);
    return { ...p, key: q.key, ym: q.key.slice(0, 7), y: q.y, hour: q.h, wd: q.wd };
  });
  const history = src.history || [];
  const series = Object.fromEntries(["views", "likes", "followers"].map(f => [f, history.filter(r => r[f] != null)]));
  const refKey = paris(src.ref).key;
  const firstKey = [posts[posts.length - 1]?.key, history[0]?.d].filter(Boolean).sort()[0] || refKey;
  const metrics = METRICS.filter(m => (m.historyOnly ? series[m.k].length > 1 : posts.some(p => p[m.k] > 0)));
  return { ...src, posts, history, series, refKey, firstKey, metrics: metrics.length ? metrics : [METRICS[0]] };
}

function periodRange(period, S) {
  const to = S.refKey;
  if (period === "all") return { from: S.firstKey, to, label: "depuis le début", prev: null };
  if (period[0] === "y") {
    const y = Number(period.slice(1)), end = `${y}-12-31`, stop = end < to ? end : to;
    const prevTo = stop.endsWith("-02-29") ? `${y - 1}-02-28` : `${y - 1}${stop.slice(4)}`;
    return {
      from: `${y}-01-01`, to: stop, label: `en ${y}${stop < end ? " (à ce jour)" : ""}`,
      prev: { from: `${y - 1}-01-01`, to: prevTo, vs: `à ${y - 1}${stop < end ? " à la même date" : ""}` },
    };
  }
  const n = Number(period), from = addDays(to, -(n - 1));
  return {
    from, to, label: n === 365 ? "sur les 12 derniers mois" : `sur les ${n} derniers jours`,
    prev: { from: addDays(from, -n), to: addDays(from, -1), vs: n === 365 ? "aux 12 mois d'avant" : `aux ${n} jours d'avant` },
  };
}

function buckets(from, to, force) {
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

/** The account history covers the period (so "gains per day" are complete). */
const covers = (S, metric, from) => !!S.series[metric]?.length && S.series[metric][0].d <= from && S.series[metric].length > 1;

function bucketValue(S, metric, bucket, fromHistory) {
  if (metric === "followers") {
    const r = lastAt(S.series.followers, bucket.to);
    return r ? r.followers : null;
  }
  if (fromHistory) {
    const g = gained(S.series[metric], metric, bucket.from, bucket.to);
    return g ? Math.max(0, g.v) : null;
  }
  return sum(inRange(S.posts, bucket.from, bucket.to), metric);
}

export function createStats(root, { kind }) {
  const insta = kind === "insta";
  const word = insta ? "post" : "vidéo", words = insta ? "posts" : "vidéos";
  const prefs = store.get("astra.stats." + kind) || {};
  // what the owner picked (kept), else a default that suits the data
  let pickedPeriod = prefs.period || null, pickedSky = prefs.sky || null;
  let period = "all", metric = prefs.metric || "views", skyMode = "video";
  let S = null, sky = null, skyModel = null, tableOpen = false, active = false, lastRender = "";
  let ageNode = null, shown = null;
  const save = () => store.set("astra.stats." + kind, { period: pickedPeriod, metric, sky: pickedSky });
  const autoPeriod = () => (!insta && inRange(S.posts, addDays(S.refKey, -29), S.refKey).length >= 3 ? "30" : "all");

  /* ---------- layout ---------- */
  const card = (eyebrow, title, ...content) => h("article", { class: "card" },
    h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, eyebrow), title)), content);
  const title = () => h("h2");
  const el = {
    empty: h("div", { class: "card empty-state", hidden: true }),
    body: h("div", { class: "stats-body" }),
    account: h("article", { class: "card account" }),
    select: h("select", { "aria-label": "Période", class: "btn" }),
    seg: h("div", { class: "seg", role: "group", "aria-label": "Indicateur" }),
    kpiTitle: h("h2", { class: "block-title" }), kpis: h("div", { class: "tiles" }),
    accountTitle: h("h2", { class: "block-title" }), accountKpis: h("div", { class: "tiles" }), accountNote: h("p", { class: "sub" }),
    quiet: h("div", { class: "card quiet", hidden: true }),
    curveTitle: title(), curve: h("div", { class: "chart" }), curveNote: h("p", { class: "sub" }),
    vsTitle: title(), vs: h("div", { class: "chart" }), vsNote: h("p", { class: "sub" }),
    skyTitle: title(), skyHost: h("div", { class: "skyline", "aria-label": "Relief 3D" }), skyDetail: h("div", { class: "sky-detail" }),
    skySeg: h("div", { class: "seg small", role: "group", "aria-label": "Relief par" }), skyTableBtn: h("button", { type: "button", class: "btn ghost small" }),
    skyTable: h("div", { class: "tablewrap", hidden: true }), skyNote: h("p", { class: "sub" }),
    months: h("div", { class: "tablewrap" }), years: h("div", { class: "tablewrap" }),
    topTitle: title(), top: h("ol", { class: "top-list" }), bestMonth: h("div", { class: "tablewrap" }),
    analyses: h("div", { class: "grid-cards" }), engagement: h("div", { class: "tiles" }),
  };
  const curveCard = card("Évolution", el.curveTitle, el.curve, el.curveNote);
  const vsCard = card("Comparaison", el.vsTitle, el.vs, el.vsNote);
  const skyCard = h("article", { class: "card sky-card" },
    h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, "Relief 3D"), el.skyTitle), el.skySeg),
    el.skyHost, el.skyNote, el.skyDetail, h("div", { class: "sky-foot" }, el.skyTableBtn), el.skyTable);
  const vsSkyRow = h("div", { class: "two" }, vsCard, skyCard);
  const topRow = h("div", { class: "two" },
    card("Meilleures vidéos", el.topTitle, el.top),
    card("Palmarès", h("h2", null, "Le meilleur de chaque mois"), el.bestMonth));
  const analysisHead = [h("h2", { class: "block-title" }, "Analyses"),
    h("p", { class: "sub" }, `Moyenne par ${word} sur la période choisie : ce qui marche le mieux chez toi.`)];
  const engagementTitle = h("h2", { class: "block-title" }, "Engagement");
  el.body.append(
    el.account,
    h("div", { class: "filters" }, el.select, el.seg),
    el.quiet,
    el.accountTitle, el.accountKpis, el.accountNote,
    el.kpiTitle, el.kpis,
    curveCard,
    vsSkyRow,
    h("div", { class: "two" },
      card("Mois par mois", h("h2", null, "Chaque mois face au précédent"), el.months),
      card("Année par année", h("h2", null, "Chaque année face à la précédente"), el.years)),
    topRow,
    ...analysisHead,
    el.analyses,
    engagementTitle,
    el.engagement);
  clear(root).append(el.empty, el.body);

  el.select.addEventListener("change", () => { pickedPeriod = el.select.value; save(); render(true); });
  el.seg.addEventListener("click", e => { const k = e.target.closest("button")?.dataset.k; if (k) { metric = k; save(); render(true); } });
  el.skySeg.addEventListener("click", e => { const k = e.target.closest("button")?.dataset.k; if (k) { skyMode = pickedSky = k; save(); renderSky(periodRange(period, S)); } });
  el.skyTableBtn.addEventListener("click", () => { tableOpen = !tableOpen; renderSkyTable(); });

  const post = () => (metric === "followers" ? "views" : metric);
  const info = k => METRICS.find(m => m.k === k);

  /* ---------- account header ---------- */
  function renderAccount() {
    const posts = S.posts;
    const stat = (label, value, note) => h("div", { class: "stat" }, h("span", null, label), h("strong", null, value), note || null);
    if (insta) {
      el.account.replaceChildren(
        h("div", { class: "archive-banner" }, icon("archive"), h("div", null,
          h("strong", null, "Compte Instagram désactivé le 18/12/2026"),
          h("p", null, `Instagram a désactivé @${S.username || "astraquantinutum40k"}. Voici tout son historique, figé au ${fmtFullDate(S.asOf)}.`))),
        h("div", { class: "stat-row" },
          stat("Abonnés à la fin", compact(S.followers)), stat("Posts", fmt(posts.length)),
          stat("Vues", compact(sum(posts, "views"))), stat("Likes", compact(sum(posts, "likes"))),
          stat("Partages", compact(sum(posts, "shares")))));
      return;
    }
    const month = gained(S.series.followers, "followers", addDays(S.refKey, -29), S.refKey);
    const views = S.series.views.length ? S.series.views[S.series.views.length - 1].views : null;
    const reading = accountReading() || {};
    const now = {
      followers: reading.followers ?? S.followers, likes: reading.likes ?? S.account.likes,
      videos: reading.videos ?? S.account.videos ?? posts.length,
    };
    const animated = (node, key, format) => {
      const value = now[key], before = shown?.[key];
      if (before == null) { countUp(node, value, format); return null; }
      countUp(node, value, format, 900, before);
      const d = value - before;
      return d ? h("b", { class: `delta ${d > 0 ? "up" : "down"}`, "aria-hidden": "true" }, (d > 0 ? "+" : "") + fmt(d)) : null;
    };
    const followers = h("strong", { class: "hero-number" }), likes = h("strong"), videos = h("strong");
    const followersDelta = animated(followers, "followers", compact);
    const likesDelta = animated(likes, "likes", compact), videosDelta = animated(videos, "videos", fmt);
    shown = now;
    ageNode = h("p", { class: "sub age" });
    el.account.replaceChildren(
      h("div", { class: "account-head" },
        h("div", null,
          h("p", { class: "eyebrow" }, "Compte TikTok"),
          h("h2", null, S.username ? h("a", { href: `https://www.tiktok.com/@${encodeURIComponent(S.username)}`, target: "_blank", rel: "noopener" }, "@" + S.username) : "TikTok"),
          ageNode),
        h("div", { class: "followers" }, followers, followersDelta, h("span", null, "abonnés"),
          month ? changeText(month.v, month.full ? "sur 30 jours" : `depuis le ${fmtKey(month.since)}`) : null)),
      h("div", { class: "stat-row" },
        h("div", { class: "stat" }, h("span", null, "Likes reçus"), likes, likesDelta),
        h("div", { class: "stat" }, h("span", null, "Vidéos"), videos, videosDelta),
        stat("Vues au total", compact(views ?? sum(posts, "views"))), stat("Abonnements", compact(S.account.following))));
    renderAge();
  }

  /* tiktok.json is refreshed by GitHub only every few hours: always say how old numbers are */
  function renderAge() {
    if (!ageNode || !S) return;
    const reading = accountReading();
    const parts = [];
    if (reading?.by === "phone") parts.push(`Abonnés, likes et vidéos lus par ton téléphone ${ago(reading.at)}`, `vues et détails relevés ${ago(S.asOf)}`);
    else parts.push(`Chiffres relevés ${ago(reading?.at || S.asOf)}, actualisés quelques fois par jour`);
    const text = parts.join(" · ");
    if (ageNode.textContent !== text) ageNode.textContent = text;
  }
  const changeText = (v, label) => h("p", { class: `chg ${v > 0 ? "up" : v < 0 ? "down" : "flat"}` },
    h("b", { "aria-hidden": "true" }, v > 0 ? "▲" : v < 0 ? "▼" : "■"), ` ${v > 0 ? "+" : ""}${compact(v)} `, h("em", null, label));

  /* ---------- filters ---------- */
  function renderFilters() {
    const years = [...new Set([...S.posts.map(p => p.y), ...S.history.map(r => Number(r.d.slice(0, 4)))])].sort((a, b) => b - a);
    const options = [["7", "7 derniers jours"], ["30", "30 derniers jours"], ["90", "90 derniers jours"], ["365", "12 derniers mois"],
      ...years.map(y => ["y" + y, "Année " + y]), ["all", "Depuis le début"]];
    period = options.some(([v]) => v === pickedPeriod) ? pickedPeriod : autoPeriod();
    el.select.replaceChildren(...options.map(([v, l]) => h("option", { value: v, selected: v === period }, l)));
    el.select.value = period;
    if (!S.metrics.some(m => m.k === metric)) metric = S.metrics[0].k;
    el.seg.replaceChildren(...S.metrics.map(m => h("button", { type: "button", dataset: { k: m.k }, "aria-pressed": String(m.k === metric) }, m.label)));
  }

  /* ---------- numbers ---------- */
  function tile(label, value, previous, { note, format = compact } = {}) {
    const v = h("strong", { class: "v" });
    countUp(v, value, format);
    return tilt(h("div", { class: "tile" }, h("span", { class: "k" }, label), v,
      previous !== undefined ? changeBadge(value, previous) : null, note ? h("span", { class: "s" }, note) : null));
  }

  function renderKpis(R, cur, prev) {
    const has = R.prev && R.prev.to >= S.firstKey;
    const p = v => (has ? v : undefined);
    el.kpiTitle.textContent = `${insta ? "Les posts" : "Les vidéos"} publié${insta ? "s" : "es"} ${R.label}` + (has ? `, face ${R.prev.vs}` : "");
    const items = [tile(insta ? "Posts" : "Vidéos publiées", cur.length, p(prev.length), { format: fmt })];
    for (const m of METRICS) {
      if (m.historyOnly || !S.posts.some(x => x[m.k] > 0)) continue;
      items.push(tile(m.label, sum(cur, m.k), p(sum(prev, m.k))));
    }
    const k = post(), lab = info(k).label.toLowerCase();
    items.push(tile(`Moyenne ${lab} / ${word}`, Math.round(avg(cur, k)), p(Math.round(avg(prev, k)))));
    el.kpis.replaceChildren(...items);

    // what the whole account gained (needs the daily history)
    const account = [];
    for (const [field, label] of [["followers", "Abonnés gagnés"], ["views", "Vues gagnées"], ["likes", "Likes gagnés"]]) {
      const now = gained(S.series[field], field, R.from, R.to);
      if (!now) continue;
      const before = R.prev ? gained(S.series[field], field, R.prev.from, R.prev.to) : null;
      account.push(tile(label, now.v, now.full && before?.full ? before.v : undefined,
        { format: v => (v > 0 ? "+" : "") + compact(v), note: now.full ? null : `suivi depuis le ${fmtKey(now.since)}` }));
    }
    const young = !insta && S.history.length < 2;
    el.accountTitle.hidden = !account.length && !young;
    el.accountKpis.hidden = !account.length;
    el.accountNote.hidden = !young;
    el.accountNote.textContent = !young ? "" : S.history.length
      ? `Le suivi quotidien du compte a commencé le ${fmtKeyLong(S.history[0].d)} : les gains d'abonnés, de vues et de likes, et la courbe des abonnés, apparaîtront dès le relevé d'un deuxième jour.`
      : "Le suivi quotidien du compte n'a pas encore commencé.";
    el.accountTitle.textContent = `Le compte ${R.label}`;
    el.accountKpis.replaceChildren(...account);
  }

  /* ---------- curve and comparison ---------- */
  function renderCurve(R) {
    const m = info(metric), fromHistory = metric === "followers" || covers(S, metric, R.from);
    const B = buckets(R.from, R.to);
    const points = B.list.map(b => {
      const n = inRange(S.posts, b.from, b.to).length;
      return { x: b.x, title: b.title, v: bucketValue(S, metric, b, fromHistory), note: n ? `${fmt(n)} ${n > 1 ? words : word} publié${insta ? "" : "e"}${n > 1 ? "s" : ""}` : null };
    });
    el.curveTitle.textContent = metric === "followers" ? "Courbe des abonnés" : fromHistory ? m.gain : `${m.label} par date de publication`;
    el.curveNote.textContent = (metric === "followers" ? "Nombre d'abonnés" : fromHistory ? `${m.gain} par le compte` : `${m.label} des ${words} selon leur date de publication`)
      + `, ${UNIT_TEXT[B.unit]}. Flèches : hausse ▲ ou baisse ▼ par rapport au point d'avant.`;
    if (points.filter(p => p.v != null).length < 2) {
      el.curve.chartObserver?.disconnect();
      el.curve.replaceChildren(h("p", { class: "empty" }, "Pas encore assez de données pour tracer la courbe."));
      return;
    }
    lineChart(el.curve, { points, unit: m.unit, label: el.curveTitle.textContent, zero: metric !== "followers" });
  }

  function renderVs(R) {
    const m = info(metric);
    const stop = message => {
      el.vs.chartObserver?.disconnect();
      el.vs.replaceChildren(h("p", { class: "empty" }, message));
      el.vsNote.textContent = "";
    };
    el.vsTitle.replaceChildren(R.prev ? `Face ${R.prev.vs}` : "Période précédente");
    if (!R.prev || R.prev.to < S.firstKey) return stop("Pas encore de période précédente à comparer : choisis une période plus courte.");
    const followers = metric === "followers";
    const fromHistory = followers ? true : covers(S, metric, R.prev.from);
    if (followers && !(S.series.followers[0]?.d <= R.prev.from)) return stop("L'historique des abonnés n'est pas encore assez long pour comparer.");
    const a = buckets(R.from, R.to), b = buckets(R.prev.from, R.prev.to, a.unit);
    const series = (B, from) => {
      if (followers) {
        const base = lastAt(S.series.followers, addDays(from, -1))?.followers ?? S.series.followers[0].followers;
        return B.list.map(x => { const v = bucketValue(S, metric, x, true); return v == null ? null : v - base; });
      }
      let total = 0;
      return B.list.map(x => (total += bucketValue(S, metric, x, fromHistory) ?? 0));
    };
    const cur = series(a, R.from), prev = series(b, R.prev.from);
    const n = Math.max(cur.length, prev.length);
    const points = Array.from({ length: n }, (_, i) => ({
      x: a.list[i]?.x ?? "", title: a.list[i] ? a.list[i].title : "", cur: cur[i] ?? null, prev: prev[i] ?? null,
    }));
    const last = l => [...l].reverse().find(v => v != null);
    el.vsTitle.append(" ", changeBadge(last(cur), last(prev)));
    el.vsNote.textContent = followers ? "Abonnés gagnés depuis le début de chaque période."
      : `${m.label} ${metric === "views" ? "cumulées" : "cumulés"} depuis le début de chaque période (${fromHistory ? "gains du compte" : "par date de publication"}).`;
    compareChart(el.vs, { points, unit: m.unit, curName: "Période choisie", prevName: "Période précédente" });
  }

  /* ---------- 3D relief ---------- */
  function skyData(R) {
    const k = post(), m = info(k);
    if (skyMode === "video") {
      const list = inRange(S.posts, R.from, R.to).slice().reverse().slice(-96);
      const cols = list.length <= 12 ? Math.max(1, list.length) : Math.min(16, Math.ceil(Math.sqrt(list.length * 2.5)));
      const cells = list.map((p, i) => ({ col: i % cols, row: Math.floor(i / cols), v: p[k] ?? 0, post: p, title: cleanTitle(p.title) || "Sans titre", short: fmtKey(p.key) }));
      const rows = Math.ceil(list.length / cols) || 1;
      const rowLabels = rows > 1 ? Array.from({ length: rows }, (_, r) => ({ row: r, text: cells[r * cols].short })) : [];
      const colLabels = rows === 1 && cols <= 8 ? cells.map(c => ({ col: c.col, text: c.short })) : [];
      return {
        model: { cells, cols, rows, rowLabels, colLabels, unit: m.unit, label: `${m.label} par ${word}` },
        heading: `${m.label} ${word} par ${word}`,
        note: list.length ? `Une tour par ${word}, de la plus ancienne à la plus récente.` : "",
      };
    }
    const days = daysBetween(R.from, R.to) + 1, history = covers(S, k, R.from);
    const value = (a, b) => bucketValue(S, k, { from: a, to: b }, history) ?? 0;
    const weekday = key => (keyDate(key).getUTCDay() + 6) % 7;
    const narrow = small.matches;
    const note = history ? `${m.gain} par le compte.` : `${m.label} des ${words}, à leur date de publication.`;
    if (days <= 10) {
      const cells = Array.from({ length: days }, (_, i) => { const d = addDays(R.from, i); return { col: i, row: 0, v: value(d, d), from: d, to: d, title: fmtKeyLong(d), short: fmtKey(d) }; });
      return { model: { cells, cols: days, rows: 1, rowLabels: [], colLabels: cells.map(c => ({ col: c.col, text: c.short })), unit: m.unit, label: m.label }, heading: `${m.label} jour par jour`, note };
    }
    if (days <= (narrow ? 130 : 371)) {
      const monday = addDays(R.from, -weekday(R.from));
      const cells = Array.from({ length: days }, (_, i) => {
        const d = addDays(R.from, i);
        return { col: Math.floor(daysBetween(monday, d) / 7), row: weekday(d), v: value(d, d), from: d, to: d, title: fmtKeyLong(d), short: fmtKey(d) };
      });
      const cols = cells[cells.length - 1].col + 1;
      const colLabels = [];
      for (const c of cells) {
        const isStart = c.row === 0 && (cols <= 14 ? c.col % 2 === 0 : c.from.slice(8) <= "07");
        if (isStart) colLabels.push({ col: c.col, text: cols <= 14 ? fmtKey(c.from) : MONTHS[Number(c.from.slice(5, 7)) - 1] });
      }
      const rowLabels = DAYS.map((d, row) => ({ row, text: d.slice(0, 3) }));
      return { model: { cells, cols, rows: 7, rowLabels, colLabels, unit: m.unit, label: m.label }, heading: `${m.label} : le calendrier en relief`, note: `${note} Une tour par jour, une colonne par semaine.` };
    }
    const B = buckets(R.from, R.to, "month"), firstYear = Number(B.list[0].from.slice(0, 4));
    const cells = B.list.map(b => {
      const y = Number(b.from.slice(0, 4)), mo = Number(b.from.slice(5, 7)) - 1;
      return { col: mo, row: y - firstYear, v: value(b.from, b.to), from: b.from, to: b.to, title: b.title, short: b.x };
    });
    const rows = cells[cells.length - 1].row + 1;
    return {
      model: { cells, cols: 12, rows, rowLabels: Array.from({ length: rows }, (_, r) => ({ row: r, text: String(firstYear + r) })),
        colLabels: MONTHS.map((t, col) => ({ col, text: t })), unit: m.unit, label: m.label },
      heading: `${m.label} mois par mois`, note: `${note} Une rangée par année.`,
    };
  }

  function renderSky(R) {
    if (!sky) sky = createSkyline(el.skyHost, { onSelect: showCell });
    skyMode = pickedSky || (inRange(S.posts, R.from, R.to).length <= 40 ? "video" : "day");
    sky.setActive(active);
    el.skySeg.replaceChildren(...[["day", "Par jour"], ["video", insta ? "Par post" : "Par vidéo"]].map(([k, l]) =>
      h("button", { type: "button", dataset: { k }, "aria-pressed": String(k === skyMode) }, l)));
    const { model, heading, note } = skyData(R);
    el.skyTitle.textContent = heading;
    el.skyNote.textContent = model.cells.length ? `${note} Glisse pour tourner, touche une tour.` : `Aucune publication ${R.label}.`;
    const key = JSON.stringify([skyMode, model.cols, model.rows, model.cells.map(c => c.v)]);
    skyModel = model;
    if (key !== el.skyHost.dataset.key) {
      el.skyHost.dataset.key = key;
      sky.setData(model);
      el.skyDetail.replaceChildren();
    }
    renderSkyTable();
  }

  function showCell(cell) {
    const k = post(), m = info(k);
    if (cell.post) {
      const p = cell.post;
      el.skyDetail.replaceChildren(
        h("p", { class: "sky-when" }, `${upperFirst(fmtKeyLong(p.key))} · ${fmtTime(p.at)}`),
        h("p", { class: "sky-title" }, safeUrl(p.link) ? h("a", { href: safeUrl(p.link), target: "_blank", rel: "noopener" }, cleanTitle(p.title) || "Sans titre") : cleanTitle(p.title) || "Sans titre"),
        h("div", { class: "chips" }, METRICS.filter(x => !x.historyOnly && p[x.k] != null).map(x => h("span", null, h("b", null, compact(p[x.k])), " " + x.unit))),
        p.creator ? h("p", { class: "clip-meta" }, "@" + p.creator) : null);
      return;
    }
    const inside = inRange(S.posts, cell.from, cell.to).sort((a, b) => (b[k] ?? 0) - (a[k] ?? 0));
    el.skyDetail.replaceChildren(
      h("p", { class: "sky-when" }, upperFirst(cell.title)),
      h("p", { class: "sky-title" }, h("b", null, fmt(cell.v)), ` ${m.unit}`),
      inside.length ? h("ul", null, inside.slice(0, 4).map(p => h("li", null,
        safeUrl(p.link) ? h("a", { href: safeUrl(p.link), target: "_blank", rel: "noopener" }, cleanTitle(p.title, 60) || "Sans titre") : cleanTitle(p.title, 60) || "Sans titre",
        h("span", null, compact(p[k]))))) : h("p", { class: "clip-meta" }, `Aucune publication ${cell.from === cell.to ? "ce jour-là" : "sur cette période"}.`));
  }

  function renderSkyTable() {
    el.skyTableBtn.replaceChildren(icon("table"), tableOpen ? "Masquer le tableau" : "Voir en tableau");
    el.skyTableBtn.setAttribute("aria-expanded", String(tableOpen));
    el.skyTable.hidden = !tableOpen;
    if (!tableOpen || !skyModel) return;
    const rows = [...skyModel.cells].reverse().slice(0, 370);
    el.skyTable.replaceChildren(skyMode === "video"
      ? table(["Date", insta ? "Post" : "Vidéo", skyModel.label], rows.map(c => [c.short, c.title, { n: fmt(c.v) }]))
      : table(["Période", skyModel.label], rows.map(c => [c.short, { n: fmt(c.v) }])));
  }

  /* ---------- tables ---------- */
  function table(head, rows) {
    return h("table", null,
      h("thead", null, h("tr", null, head.map((t, i) => h("th", { scope: "col", class: rows[0]?.[i]?.n !== undefined ? "n" : "" }, t)))),
      h("tbody", null, rows.map(r => h("tr", null, r.map(c => (c && typeof c === "object" && "n" in c ? h("td", { class: "n" }, c.n, c.sub || null) : h("td", null, c)))))));
  }

  /** Month by month / year by year: every period next to the one before (same number of days if still running). */
  function periodTable(unit) {
    const keyOf = unit === "month" ? p => p.ym : p => String(p.y);
    const previousKey = k => (unit === "month" ? addMonths(k, -1) : String(Number(k) - 1));
    const bounds = (k, until) => {
      const from = unit === "month" ? `${k}-01` : `${k}-01-01`;
      let to = unit === "month" ? addDays(`${addMonths(k, 1)}-01`, -1) : `${k}-12-31`;
      if (until && until < to) to = until;
      return [from, to];
    };
    const keys = [...new Set([...S.posts.map(keyOf), ...S.history.map(r => r.d.slice(0, unit === "month" ? 7 : 4))])].sort().reverse();
    if (!keys.length) return h("p", { class: "empty" }, "Rien à afficher pour l'instant.");
    const current = S.refKey.slice(0, unit === "month" ? 7 : 4);
    const followers = S.series.followers.length > 1;
    const head = [unit === "month" ? "Mois" : "Année", insta ? "Posts" : "Vidéos", "Vues", "Likes", "Partages"];
    if (followers) head.push("Abonnés");
    const rows = keys.slice(0, unit === "month" ? 24 : 10).map(k => {
      const running = k === current;
      const [a, b] = bounds(k, running ? S.refKey : null);
      const list = inRange(S.posts, a, b);
      const pk = previousKey(k);
      // same point in the previous month / year when this one is still running
      const until = running ? (unit === "month" ? `${pk}-${S.refKey.slice(8)}` : `${pk}${S.refKey.slice(4)}`) : null;
      const [pa, pb] = bounds(pk, until);
      const before = pk >= S.firstKey.slice(0, pk.length) ? inRange(S.posts, pa, pb) : null;
      const cell = (now, was) => ({ n: compact(now), sub: was == null || (!now && !was) ? null : changeBadge(now, was) });
      const label = unit === "month" ? fmtMonth(k, false) : k;
      const row = [
        running ? h("span", null, label, h("em", { class: "running" }, "en cours")) : label,
        cell(list.length, before && before.length),
        cell(sum(list, "views"), before && sum(before, "views")),
        cell(sum(list, "likes"), before && sum(before, "likes")),
        cell(sum(list, "shares"), before && sum(before, "shares")),
      ];
      if (followers) {
        const g = gained(S.series.followers, "followers", a, b);
        row.push({ n: g ? (g.v > 0 ? "+" : "") + compact(g.v) : "—" });
      }
      return row;
    });
    return table(head, rows);
  }

  function renderTop(R, cur) {
    const k = post(), m = info(k), mean = avg(S.posts, k);
    const best = known(cur, k).sort((a, b) => b[k] - a[k]).slice(0, 10);
    el.topTitle.textContent = `Top 10 ${R.label} · ${m.label.toLowerCase()}`;
    el.top.replaceChildren(...best.map((p, i) => h("li", null,
      h("span", { class: "rank" }, String(i + 1)),
      h("div", { class: "top-main" },
        h("p", null, safeUrl(p.link) ? h("a", { href: safeUrl(p.link), target: "_blank", rel: "noopener" }, cleanTitle(p.title, 70) || "Sans titre") : cleanTitle(p.title, 70) || "Sans titre"),
        h("p", { class: "clip-meta" }, [`${fmtKeyMedium(p.key)}`, p.creator && "@" + p.creator, p.bot && "par le bot"].filter(Boolean).join(" · "))),
      h("div", { class: "top-value" }, h("strong", null, compact(p[k])), mean ? times(p[k] / mean) : null))));
    if (!best.length) el.top.replaceChildren(h("li", { class: "empty" }, `Aucune publication ${R.label}.`));

    const months = new Map();
    for (const p of cur) (months.get(p.ym) || months.set(p.ym, []).get(p.ym)).push(p);
    const rows = [...months].sort((a, b) => b[0].localeCompare(a[0])).slice(0, 24).map(([ym, list]) => {
      const p = known(list, k).sort((a, b) => b[k] - a[k])[0];
      if (!p) return null;
      const name = cleanTitle(p.title, 48) || "Sans titre";
      return [fmtMonth(ym), safeUrl(p.link) ? h("a", { href: safeUrl(p.link), target: "_blank", rel: "noopener" }, name) : name, { n: compact(p[k]), sub: mean ? times(p[k] / mean) : null }];
    }).filter(Boolean);
    el.bestMonth.replaceChildren(rows.length ? table(["Mois", insta ? "Post" : "Vidéo", m.label], rows) : h("p", { class: "empty" }, "Rien sur la période."));
  }
  const times = x => h("span", { class: `chg ${x >= 1 ? "up" : "down"}` }, h("b", { "aria-hidden": "true" }, x >= 1 ? "▲" : "▼"),
    h("span", { class: "sr-only" }, x >= 1 ? "au-dessus de la moyenne" : "sous la moyenne"), ` ×${fmt1(x)}`);

  /* ---------- analyses ---------- */
  function analysisCard(heading, content) {
    return h("article", { class: "card" }, h("header", { class: "card-head" }, h("h3", null, heading)), content);
  }

  function averagesTable(cur, keyOf, name, { min = 1, limit = 12, order } = {}) {
    const k = post(), m = info(k), mean = avg(cur, k);
    const groups = new Map();
    for (const p of cur) { const key = keyOf(p); if (key == null || key === "") continue; (groups.get(key) || groups.set(key, []).get(key)).push(p); }
    let rows = [...groups].filter(([, l]) => l.length >= min).map(([key, l]) => ({ key, n: l.length, v: Math.round(avg(l, k)) }));
    rows.sort(order || ((a, b) => b.v - a.v));
    rows = rows.slice(0, limit);
    if (!rows.length) return h("p", { class: "empty" }, "Pas assez de publications sur la période.");
    return h("div", { class: "tablewrap" }, table([name, insta ? "Posts" : "Vidéos", `${m.label} moy.`, "vs moyenne"],
      rows.map(r => [r.key, { n: fmt(r.n) }, { n: compact(r.v) }, { n: mean ? times(r.v / mean) : "—" }])));
  }

  function renderAnalyses(R, cur, prev) {
    const k = post(), m = info(k), lab = m.label.toLowerCase();
    el.analyses.replaceChildren();
    const chartCard = (heading, bars, unit, values = "max") => {
      const box = h("div", { class: "chart" });
      el.analyses.append(analysisCard(heading, bars.some(b => b.v) ? box : h("p", { class: "empty" }, "Pas assez de publications sur la période.")));
      if (bars.some(b => b.v)) barChart(box, { bars, unit, label: heading, values });
    };
    const groupBars = (keyOf, keys, name) => keys.map(key => {
      const list = cur.filter(p => keyOf(p) === key);
      return { x: name(key), title: name(key), v: Math.round(avg(list, k)), note: `${fmt(list.length)} ${list.length > 1 ? words : word}` };
    });
    const hours = [...new Set(cur.map(p => p.hour))].sort((a, b) => a - b);
    const hourBars = groupBars(p => p.hour, hours, hour => `${String(hour).padStart(2, "0")} h`);
    const bestHour = [...hourBars].sort((a, b) => b.v - a.v)[0];
    chartCard(`Heure de publication (Paris)${bestHour?.v ? ` · meilleure : ${bestHour.x}` : ""}`, hourBars, `${lab} en moyenne`, "all");
    chartCard("Jour de la semaine", groupBars(p => p.wd, [0, 1, 2, 3, 4, 5, 6], d => DAYS[d].slice(0, 3)), `${lab} en moyenne`);
    if (cur.some(p => p.duration)) {
      const tiers = [[0, 15, "< 15 s"], [15, 30, "15–30 s"], [30, 60, "30–60 s"], [60, 120, "1–2 min"], [120, Infinity, "> 2 min"]];
      chartCard("Durée de la vidéo", tiers.map(([a, b, name]) => {
        const list = cur.filter(p => p.duration != null && p.duration >= a && p.duration < b);
        return { x: name, title: name, v: Math.round(avg(list, k)), note: `${fmt(list.length)} ${list.length > 1 ? words : word}` };
      }), `${lab} en moyenne`, "all");
    }
    const scale = k === "views" ? 1 : k === "likes" ? 0.1 : 0.01;
    const tiers = insta
      ? [[0, 1e4, "< 10 k"], [1e4, 5e4, "10–50 k"], [5e4, 1e5, "50–100 k"], [1e5, 5e5, "100–500 k"], [5e5, 1e6, "0,5–1 M"], [1e6, Infinity, "> 1 M"]]
      : [[0, 1e3, "< 1 k"], [1e3, 1e4, "1–10 k"], [1e4, 5e4, "10–50 k"], [5e4, 1e5, "50–100 k"], [1e5, 5e5, "100–500 k"], [5e5, Infinity, "> 500 k"]];
    chartCard(`Viralité : ${words} par palier de ${lab}`, tiers.map(([a, b, name]) => {
      const n = known(cur, k).filter(p => p[k] >= a * scale && p[k] < b * scale).length;
      return { x: k === "views" ? name : `${compact(a * scale)}+`, title: `${k === "views" ? name : compact(a * scale) + " et plus"} ${lab}`, v: n };
    }), words, "all");
    if (cur.some(p => p.creator))
      el.analyses.append(analysisCard("Par créateur crédité", averagesTable(cur, p => p.creator && "@" + p.creator, "Créateur", { min: 2 })));
    if (cur.some(p => p.bot) && cur.some(p => !p.bot))
      el.analyses.append(analysisCard("Bot ou à la main", averagesTable(cur, p => (p.bot ? "Publiées par le bot" : "À la main"), "Origine")));
    if (cur.some(p => p.style)) el.analyses.append(analysisCard("Par style de contenu", averagesTable(cur, p => STYLE_FR[p.style || "other"] || p.style, "Style")));
    if (cur.some(p => p.topic)) el.analyses.append(analysisCard("Par sujet", averagesTable(cur, p => p.topic, "Sujet", { min: 2 })));

    const rate = (list, a) => { const l = known(list, "views").filter(p => p[a] != null); const v = sum(l, "views"); return v ? (sum(l, a) / v) * 100 : null; };
    const has = R.prev && R.prev.to >= S.firstKey;
    const pctTile = (label, a, note) => {
      const now = rate(cur, a);
      return tile(label, now, has ? rate(prev, a) : undefined, { format: v => (v == null ? "—" : fmt1(v) + " %"), note });
    };
    el.engagement.replaceChildren(
      pctTile("Likes / vues", "likes", "part des vues qui likent"),
      pctTile("Partages / vues", "shares", "le signal le plus fort"),
      pctTile("Commentaires / vues", "comments"),
      ...(S.posts.some(p => p.saves > 0) ? [pctTile("Enregistrements / vues", "saves")] : []));
  }

  /* ---------- everything ---------- */
  function render(force) {
    const empty = !S || (!S.posts.length && !S.history.length);
    el.empty.hidden = !empty;
    el.body.hidden = empty;
    if (empty) {
      el.empty.replaceChildren(icon("chart", "big-ico"), h("h2", null, insta ? "Archive indisponible" : "Les statistiques TikTok arrivent"),
        h("p", null, insta ? "Impossible de lire l'historique Instagram pour le moment." : "Dès que le bot aura relevé les chiffres de ton compte, ils apparaîtront ici."));
      return;
    }
    if (!active) return;
    const key = [S.asOf?.getTime(), S.posts.length, S.history.length, period, metric, skyMode, small.matches].join("|");
    if (!force && key === lastRender) return;
    lastRender = key;
    renderFilters();
    const R = periodRange(period, S);
    const cur = inRange(S.posts, R.from, R.to), prev = R.prev ? inRange(S.posts, R.prev.from, R.prev.to) : [];
    renderAccount();
    renderQuiet(R, cur);
    renderKpis(R, cur, prev);
    // a period without publications: only what the whole account did, and the history tables
    const quiet = !cur.length, curveData = !quiet || metric === "followers" || covers(S, metric, R.from);
    el.kpiTitle.hidden = el.kpis.hidden = quiet;
    curveCard.hidden = !curveData;
    vsSkyRow.hidden = quiet;
    vsCard.hidden = !R.prev;
    vsSkyRow.classList.toggle("single", !R.prev);
    topRow.hidden = quiet;
    for (const node of [...analysisHead, el.analyses, engagementTitle, el.engagement]) node.hidden = quiet;
    if (curveData) renderCurve(R);
    if (!quiet && R.prev) renderVs(R);
    if (!quiet) renderSky(R);
    el.months.replaceChildren(periodTable("month"));
    el.years.replaceChildren(periodTable("year"));
    if (!quiet) { renderTop(R, cur); renderAnalyses(R, cur, prev); }
  }

  function renderQuiet(R, cur) {
    el.quiet.hidden = !!cur.length || !S.posts.length;
    if (el.quiet.hidden) return;
    const last = S.posts[0];
    el.quiet.replaceChildren(icon("calendar", "big-ico"),
      h("h2", null, `Aucune ${insta ? "publication" : "vidéo publiée"} ${R.label}`),
      h("p", null, `Ta dernière ${word} date du ${fmtKeyMedium(last.key)}.${insta ? "" : " Les statistiques de la période se rempliront avec les prochains posts."}`),
      h("button", { type: "button", class: "btn primary", onclick: () => { pickedPeriod = "all"; save(); render(true); } }, "Voir depuis le début"));
  }

  return {
    update(source) { S = source ? prepare(source) : null; if (active) render(); else lastRender = ""; },
    setActive(value) { active = value; sky?.setActive(value); if (value) render(); },
    /** New reading from the phone: only the account header changes. */
    refreshAccount() { if (active && S && !insta) renderAccount(); },
    tick: renderAge,
    waiting() { el.empty.hidden = false; el.body.hidden = true; el.empty.replaceChildren(h("p", null, "Chargement des statistiques…")); },
  };
}
