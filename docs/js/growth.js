// "Ma croissance": how many followers came and left, the curve that shows it, and what it is worth on the owner's own scale.
// The bot counts from one reading of the account to the next (bot/appdata.py): TikTok only gives the total.
import { h, paris, parisDate, addDays, daysBetween, lastAt, buckets, fmtKey, fmtKeyDay, DAYS, fmt, fmt1, compact, store } from "./util.js";
import { icon } from "./icons.js";
import { growthChart } from "./charts.js";
import { data, accountReading } from "./data.js";

/** Growth over a week, in %. The owner's words: at 2 % « c'est pas ouf », at 4 or 5 % « c'est bien ». */
const SCALE = [
  { from: -Infinity, id: "down", mood: "📉", text: "Aïe, ça baisse", range: "moins de 0 %" },
  { from: 0, id: "flat", mood: "😴", text: "Ça stagne", range: "0 à 1 %" },
  { from: 1, id: "low", mood: "😐", text: "C'est pas ouf", range: "1 à 3 %" },
  { from: 3, id: "ok", mood: "🙂", text: "Pas mal", range: "3 à 4 %" },
  { from: 4, id: "good", mood: "👍", text: "C'est bien", range: "4 à 6 %" },
  { from: 6, id: "great", mood: "💪", text: "C'est très bien", range: "6 à 10 %" },
  { from: 10, id: "huge", mood: "🔥", text: "C'est énorme", range: "10 % et plus" },
];
const GOOD = SCALE.findIndex(g => g.id === "good"), ENDS = [-5, 25];      // where the drawn scale starts and stops
const KEPT = "astra.growth";

const round = v => Math.round(v * 10) / 10;
export const percent = v => { const r = round(v); return `${r > 0 ? "+" : r < 0 ? "−" : ""}${fmt1(Math.abs(r))}\u00a0%`; };
const gradeOf = pct => [...SCALE].reverse().find(g => round(pct) >= g.from);
const toneOf = v => (v > 0 ? "up" : v < 0 ? "down" : "flat"), ARROW = { up: "▲", down: "▼", flat: "■" };
const midnight = key => parisDate(...key.split("-").map(Number)).getTime();

/** Every day that was read, and the phone's own reading when it is the freshest. */
function followed() {
  const d = data.tiktok, rows = [];
  for (const r of d?.history || []) {
    if (r.followers == null) continue;
    const moved = rows.length ? r.followers - rows[rows.length - 1].followers : 0;
    rows.push({ ...r, up: r.up ?? Math.max(0, moved), down: r.down ?? Math.max(0, -moved) });
  }
  if (!rows.length) return null;
  const readings = [...d.readings], phone = accountReading(), last = rows[rows.length - 1];
  let at = d.updated;
  if (phone?.by === "phone" && phone.followers != null && paris(phone.at).key >= last.d) {
    const key = paris(phone.at).key, moved = phone.followers - last.followers, more = { followers: phone.followers, likes: phone.likes ?? last.likes };
    if (key === last.d) rows[rows.length - 1] = { ...last, ...more, up: last.up + Math.max(0, moved), down: last.down + Math.max(0, -moved) };
    else rows.push({ ...last, ...more, d: key, up: Math.max(0, moved), down: Math.max(0, -moved) });
    readings.push({ at: phone.at, followers: phone.followers });
    at = phone.at;
  }
  const now = new Date(), today = paris(now).key, first = rows[0];
  return { rows, readings, at: at && at < now ? at : now, today, since: first.d, start: first.followers - first.up + first.down, days: daysBetween(first.d, today) + 1 };
}

/** What happened to the followers between two days, both included. */
function measure(F, from, to) {
  const before = lastAt(F.rows, addDays(from, -1)), last = lastAt(F.rows, to), since = before ? from : F.since;
  if (!last || last.d < from) return null;
  const inside = F.rows.filter(r => r.d >= from && r.d <= to), total = k => inside.reduce((a, r) => a + r[k], 0);
  const base = before ? before.followers : F.start, end = last.followers, days = daysBetween(since, to) + 1, first = before || F.rows[0];
  const pct = base ? (end - base) / base * 100 : null;
  const more = k => (last[k] == null || first[k] == null ? null : last[k] - first[k]);
  return { since, to, days, base, end, net: end - base, pct, up: total("up"), down: total("down"), views: more("views"), likes: more("likes"),
    weekly: pct == null || days === 7 ? pct : ((end / base) ** (7 / days) - 1) * 100 };
}

const week = F => (F && F.days > 1 ? measure(F, addDays(F.today, -6), F.today) : null);
const span = m => ([7, 30, 90].includes(m.days) ? `en ${m.days} jours` : `depuis le ${fmtKeyDay(m.since)}`);

/** Followers won or lost since midnight. */
export function today() {
  const F = followed(), last = F?.rows[F.rows.length - 1];
  return last?.d === F?.today && F.days > 1 ? last.up - last.down : null;
}

/** For the first screen, a way to the whole card: ▲ +4,6 % C'est bien 👍 */
export function growthLine() {
  const m = week(followed());
  if (m?.weekly == null) return null;
  const g = gradeOf(m.weekly), tone = toneOf(round(m.weekly)), text = percent(m.weekly);
  return { key: text + g.id + (m.days === 7), node: h("a", { class: "growth-line", href: "#stats" },
    h("b", { class: `trend-${tone}` }, `${ARROW[tone]} ${text}`), h("span", null, h("small", null, `d'abonnés ${m.days === 7 ? "en 7 jours" : "par semaine"}`), h("strong", null, `${g.text} ${g.mood}`))) };
}

/** The round number of followers that comes next. */
function goal(n) {
  const size = 10 ** Math.floor(Math.log10(Math.max(n, 1)));
  return [1, 1.5, 2, 3, 4, 5, 7.5, 10].map(k => k * size).find(v => v > n && Number.isInteger(v));
}

export function createGrowth() {
  let picked = store.get(KEPT)?.period || "7", shown = "", drawn = "", open = false, slots = [], per = "";
  const seg = h("div", { class: "seg small", role: "group", "aria-label": "Période" }), say = h("div", { class: "growth-say" });
  const chart = h("div", { class: "chart" }), numbers = h("div", { class: "stat-row" });
  const button = h("button", { type: "button", class: "btn ghost small" }), table = h("div", { class: "tablewrap", hidden: true });
  const node = h("article", { class: "card growth" },
    h("header", { class: "card-head" }, h("p", { class: "eyebrow" }, "Ma croissance"), seg),
    say, chart, numbers,
    h("details", { class: "how" }, h("summary", null, "Comment c'est noté ?"),
      h("ul", null, SCALE.slice().reverse().map(g => h("li", { "data-id": g.id }, h("i", { class: `grade-${g.id}` }), h("span", null, g.text), h("b", null, g.range)))),
      h("p", { class: "sub" }, "C'est noté sur une semaine. TikTok ne donne que le total d'abonnés : le bot le lit une dizaine de fois par jour et compte qui arrive et qui part d'une lecture à l'autre.")),
    h("div", { class: "growth-foot" }, button), table);
  seg.addEventListener("click", e => { const k = e.target.closest("button")?.dataset.k; if (k) { picked = k; store.set(KEPT, { period: k }); render(); } });
  button.addEventListener("click", () => { open = !open; list(); });

  /** « T'es à +2 %, c'est pas ouf » */
  function verdict(F, m) {
    const tone = toneOf(round(m.weekly ?? m.net)), g = m.weekly == null ? null : gradeOf(m.weekly), lines = [], weekly = m.days === 7;
    const next = g && weekly ? SCALE[Math.max(SCALE.indexOf(g) + 1, GOOD)] : null;
    const need = next ? Math.ceil(m.base * (next.from - 0.05) / 100) - m.net : 0;
    lines.push(m.net ? `De ${fmt(m.base)} à ${fmt(m.end)} abonnés ${span(m)}${g && !weekly ? `, soit ${percent(m.pct)}` : ""}.`
      : `${fmt(m.end)} abonnés, comme ${m.days <= 90 ? `il y a ${m.days} jours` : `le ${fmtKeyDay(m.since)}`}.`);
    if (need > 0) lines.push(`Il t'en faut ${fmt(need)} de plus en 7 jours pour passer à « ${next.text} ».`);
    const aim = goal(m.end), left = Math.ceil((aim - m.end) / (m.net / m.days));
    if (m.net > 0 && left <= 365) lines.push(`À ce rythme, tu passes les ${fmt(aim)} abonnés vers le ${fmtKeyDay(addDays(F.today, left))}.`);
    const before = weekly ? measure(F, addDays(m.since, -7), addDays(m.since, -1)) : null, full = before?.days === 7 && before.pct != null;
    const better = full ? toneOf(round(m.pct) - round(before.pct)) : "";
    say.replaceChildren(...[
      g && h("span", { class: "mood", "aria-hidden": "true" }, g.mood),
      h("p", { class: "sub" }, "T'es à"),
      h("p", { class: `growth-number trend-${tone}` }, h("b", { "aria-hidden": "true" }, ARROW[tone]), h("strong", null, g ? percent(m.weekly) : `+${fmt(m.net)}`),
        g && h("small", null, weekly ? "en 7 jours" : "par semaine")),
      h("h2", null, g ? `${g.text}${SCALE.indexOf(g) >= GOOD ? " !" : ""}` : "C'est parti !"),
      g && scale(m.weekly, g),
      ...lines.map(t => h("p", null, t)),
      full && h("p", { class: `chg ${better}` }, h("b", { "aria-hidden": "true" }, ARROW[better]), ` ${{ up: "Mieux que", down: "Moins bien que", flat: "Comme" }[better]} la semaine d'avant`, h("em", null, ` (${percent(before.pct)})`)),
    ].filter(Boolean));
  }

  /** The scale, and where you are on it. */
  function scale(pct, g) {
    const i = SCALE.indexOf(g), a = Math.max(g.from, ENDS[0]), b = SCALE[i + 1]?.from ?? ENDS[1], share = Math.min(0.94, Math.max(0.06, (round(pct) - a) / (b - a)));
    return h("div", { class: "scale", role: "img", "aria-label": `Sur ton échelle : ${g.text.toLowerCase()}, ${g.range}` },
      SCALE.map((x, k) => h("i", { class: `grade-${x.id}${k === i ? " on" : ""}` }, k ? h("small", null, k === 1 || k === SCALE.length - 1 ? `${x.from} %` : String(x.from)) : null)),
      h("b", { style: { left: `${((i + share) / SCALE.length * 100).toFixed(1)}%` } }));
  }

  function draw(F, m, posts, animate) {
    const { unit, list: cut } = buckets(m.since, F.today), start = midnight(m.since), few = unit === "day" && cut.length <= 10;
    slots = cut.map(b => {
      const days = F.rows.filter(r => r.d >= b.from && r.d <= b.to), total = k => days.reduce((a, r) => a + r[k], 0);
      const day = few && (b.from === F.today ? "auj." : DAYS[(new Date(b.from).getUTCDay() + 6) % 7].slice(0, 3));
      return { title: b.title, x: !few ? b.x : day === "auj." ? "aujourd'hui" : `${day} ${Number(b.from.slice(8))}`, short: day,
        from: midnight(b.from), to: midnight(addDays(b.to, 1)), v: lastAt(F.rows, b.to)?.followers ?? null, up: total("up"), down: total("down"),
        posts: posts.filter(p => p.key >= b.from && p.key <= b.to).length, key: b.x.replace(" ", "\u00a0") };
    });
    // the hour of each reading when it is known for the whole period, else one point at the end of each day
    const fine = F.readings.filter(r => r.at >= start), whole = fine.length > 1 && F.readings[0].at < start + 864e5;
    const line = whole ? fine.map(r => ({ t: +r.at, v: r.followers }))
      : F.rows.filter(r => r.d >= m.since).map(r => ({ t: r.d === F.today ? +F.at : midnight(addDays(r.d, 1)), v: r.followers }));
    if (!line.length || line[0].t > start) line.unshift({ t: start, v: m.base });
    per = { day: "jour", week: "semaine", month: "mois" }[unit];
    growthChart(chart, { slots, line, per, animate, label: `Courbe de tes abonnés ${span(m)} : de ${fmt(m.base)} à ${fmt(m.end)}, ${fmt(m.up)} gagnés, ${fmt(m.down)} perdus` });
  }

  /** The same figures in a table. */
  function list() {
    button.replaceChildren(icon("table"), open ? "Masquer le tableau" : "Voir en tableau");
    button.setAttribute("aria-expanded", String(open));
    table.hidden = !open;
    if (open) table.replaceChildren(h("table", null,
      h("thead", null, h("tr", null, h("th", { scope: "col" }, per[0].toUpperCase() + per.slice(1)), ["Abonnés", "Gagnés", "Perdus", "Reposts"].map(t => h("th", { scope: "col", class: "n" }, t)))),
      h("tbody", null, slots.slice().reverse().map(q => h("tr", null, h("td", null, q.key), h("td", { class: "n" }, fmt(q.v)),
        h("td", { class: "n" }, q.up ? `+${fmt(q.up)}` : "0"), h("td", { class: "n" }, q.down ? `−${fmt(q.down)}` : "0"), h("td", { class: "n" }, fmt(q.posts)))))));
  }

  function render() {
    const F = followed();
    node.hidden = !F;
    if (!F) return;
    const periods = [["7", "7 jours"], ["30", "30 jours"], ["90", "90 jours"]].filter(([n]) => F.days > Number(n));
    const all = ["all", `Depuis le ${fmtKey(F.since)}`], options = [...periods, all], period = options.some(([k]) => k === picked) ? picked : options[0][0];
    const m = measure(F, period === "all" ? F.since : addDays(F.today, 1 - Number(period)), F.today) || { since: F.today, to: F.today, days: 1, base: F.rows[F.rows.length - 1].followers, end: F.rows[F.rows.length - 1].followers, net: 0, pct: 0, weekly: 0, up: 0, down: 0, views: null, likes: null };
    const key = JSON.stringify([period, options.length, m, +F.at, data.tiktok.videos.length]);
    if (key === shown) return;
    shown = key;
    seg.hidden = options.length < 2;
    seg.replaceChildren(...options.map(([k, l]) => h("button", { type: "button", dataset: { k }, "aria-pressed": String(k === period) }, l)));
    const posts = data.tiktok.videos.map(v => ({ key: paris(v.at).key })).filter(p => p.key >= m.since);
    const young = F.days < 2;
    chart.hidden = numbers.hidden = button.hidden = young;
    if (young) {
      table.hidden = true;
      say.replaceChildren(h("h2", null, "Ça commence aujourd'hui"), h("p", null, `Le bot compte tes abonnés depuis aujourd'hui (${fmt(m.end)}). Ta courbe et ta note arrivent demain.`));
      return;
    }
    verdict(F, m);
    draw(F, m, posts, drawn !== period);
    drawn = period;
    list();
    const stat = (label, value, tone) => h("div", { class: "stat" }, h("span", null, label), h("strong", { class: tone ? `trend-${tone}` : "" }, value));
    const plus = v => (v == null ? "—" : `${v > 0 ? "+" : ""}${compact(v)}`);
    numbers.replaceChildren(stat("Gagnés", m.up ? `+${fmt(m.up)}` : "0", m.up && "up"), stat("Perdus", m.down ? `−${fmt(m.down)}` : "0", m.down && "down"), stat("Reposts", fmt(posts.length)),
      stat("Gain / repost", posts.length ? `${m.net > 0 ? "+" : m.net < 0 ? "−" : ""}${fmt1(Math.abs(m.net) / posts.length)}` : "—"), stat("Vues gagnées", plus(m.views)), stat("Likes gagnés", plus(m.likes)));
    for (const li of node.querySelectorAll(".how li")) li.classList.toggle("on", m.weekly != null && li.dataset.id === gradeOf(m.weekly).id);
  }
  return { node, render };
}
