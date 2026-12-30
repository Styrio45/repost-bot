// 2D charts in SVG: one axis, thin marks, hover / touch / keyboard tooltips.
import { h, s, compact, fmt, pctText, reducedMotion } from "./util.js";

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

/* New charts wait for each other: every width is read first, then they are all drawn. Reading one after drawing
   another would make the phone lay out the whole page again for each of them. */
const fresh = new Map();
function drawFresh() {
  const all = [...fresh].map(([host, run]) => [run, host.clientWidth]);
  fresh.clear();
  for (const [run, width] of all) run(width);
}
/** Redraw when the width changes (also when a hidden tab becomes visible). */
function responsive(host, draw) {
  host.chartObserver?.disconnect();
  let width = 0;
  const run = wide => {
    const w = Math.round(wide);
    if (w > 0 && w !== width) { const first = !width; width = w; draw(w, first); }
  };
  host.chartObserver = new ResizeObserver(() => run(host.clientWidth));
  host.chartObserver.observe(host);
  if (!fresh.size) queueMicrotask(drawFresh);
  fresh.set(host, run);
}

export function ticks(lo, hi, count = 4) {
  if (hi <= lo) hi = lo + 1;
  const raw = (hi - lo) / count, mag = 10 ** Math.floor(Math.log10(raw));
  let step = [1, 2, 2.5, 5, 10].map(k => k * mag).find(k => k >= raw);
  if (step < 1) step = 1; else if (step === 2.5 && mag === 1) step = 5;
  const out = [];
  for (let v = Math.floor(lo / step) * step; v < hi + step - 1e-9; v += step) out.push(Math.round(v * 100) / 100);
  return out;
}

export function arrowShape(x, y, up, size = 4) {
  const d = up ? `M${x},${y - size} L${x + size},${y + size * 0.75} L${x - size},${y + size * 0.75} Z`
    : `M${x},${y + size} L${x + size},${y - size * 0.75} L${x - size},${y - size * 0.75} Z`;
  return s("path", { d, class: up ? "arr-up" : "arr-down" });
}

export const change = (cur, prev) => {
  if (cur == null || prev == null) return null;
  if (!prev) return cur ? { dir: "up", text: "nouveau" } : { dir: "flat", text: "=" };
  const d = (cur - prev) / Math.abs(prev) * 100;
  const dir = Math.abs(d) < 0.5 ? "flat" : d > 0 ? "up" : "down";
  return { dir, text: (d > 0 && dir !== "flat" ? "+" : "") + pctText(Math.abs(d) >= 10 ? Math.round(d) : d) };
};
export function changeBadge(cur, prev, extra) {
  const c = change(cur, prev);
  if (!c) return h("span", { class: "chg flat" }, "—", extra ? ` ${extra}` : null);
  const mark = c.dir === "up" ? "▲" : c.dir === "down" ? "▼" : "■";
  const words = c.dir === "up" ? "en hausse" : c.dir === "down" ? "en baisse" : "stable";
  return h("span", { class: `chg ${c.dir}` }, h("b", { "aria-hidden": "true" }, mark), h("span", { class: "sr-only" }, words), ` ${c.text}`, extra ? h("em", null, ` ${extra}`) : null);
}

/* ---------- tooltip + pointer / keyboard handling shared by all charts ---------- */
function interact(host, svg, { count, xOf, indexAt, content, onIndex, above }) {
  const tip = h("div", { class: "tip", role: "status" });
  host.append(tip);
  let current = -1;
  const hide = () => { current = -1; tip.classList.remove("on"); onIndex(-1); };
  const show = i => {
    if (i < 0 || i >= count) return hide();
    current = i;
    tip.replaceChildren(...content(i));
    tip.classList.add("on");
    const box = svg.getBoundingClientRect(), hostBox = host.getBoundingClientRect();
    const x = box.left - hostBox.left + xOf(i);
    tip.style.left = `${clamp(x - tip.offsetWidth / 2, 2, host.clientWidth - tip.offsetWidth - 2)}px`;
    // over the chart when there is room under the header: the finger and the curve stay visible
    tip.style.top = `${box.top - hostBox.top - (above && box.top - tip.offsetHeight > 70 ? tip.offsetHeight - 14 : 0)}px`;
    onIndex(i);
  };
  const move = e => show(indexAt(e.clientX - svg.getBoundingClientRect().left));
  svg.addEventListener("pointermove", move);
  svg.addEventListener("pointerdown", move);
  svg.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") hide(); });
  svg.addEventListener("keydown", e => {
    if (e.key === "ArrowRight") show(current < 0 ? 0 : Math.min(count - 1, current + 1));
    else if (e.key === "ArrowLeft") show(current < 0 ? count - 1 : Math.max(0, current - 1));
    else if (e.key === "Escape") hide();
    else return;
    e.preventDefault();
  });
  svg.addEventListener("blur", hide);
  document.addEventListener("pointerdown", function away(e) {
    if (!svg.isConnected) return document.removeEventListener("pointerdown", away);
    if (!svg.contains(e.target)) hide();
  });
}

/* smooth curve that never overshoots the data (monotone cubic): one piece from each point to the next */
function pieces(pts) {
  if (pts.length === 1) return [];
  const n = pts.length, dx = [], slope = [], m = [];
  for (let i = 0; i < n - 1; i++) { dx[i] = pts[i + 1][0] - pts[i][0]; slope[i] = (pts[i + 1][1] - pts[i][1]) / dx[i]; }
  m[0] = slope[0]; m[n - 1] = slope[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = slope[i - 1] * slope[i] <= 0 ? 0 : (slope[i - 1] + slope[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (!slope[i]) { m[i] = 0; m[i + 1] = 0; continue; }
    const a = m[i] / slope[i], b = m[i + 1] / slope[i], q = a * a + b * b;
    if (q > 9) { const t = 3 / Math.sqrt(q); m[i] = t * a * slope[i]; m[i + 1] = t * b * slope[i]; }
  }
  return dx.map((d, i) => {
    const [x0, y0] = pts[i], [x1, y1] = pts[i + 1], k = d / 3;
    return ` C${x0 + k},${y0 + m[i] * k} ${x1 - k},${y1 - m[i + 1] * k} ${x1},${y1}`;
  });
}
const monotone = pts => `M${pts[0][0]},${pts[0][1]}${pieces(pts).join("")}`;

/* a column from its base to its value, rounded at the value; it hangs when the value is under the base */
function column(x, width, base, y) {
  const k = y < base ? 1 : -1, r = Math.min(4, width / 2, Math.abs(base - y));
  return `M${x},${base} V${y + k * r} Q${x},${y} ${x + r},${y} H${x + width - r} Q${x + width},${y} ${x + width},${y + k * r} V${base} Z`;
}

function frame(W, H, L, R, T, B, lo, hi, svgAttrs) {
  const tk = ticks(lo, hi), min = tk[0], max = tk[tk.length - 1];
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, tabindex: "0", role: "img", ...svgAttrs });
  const Y = v => T + (H - T - B) * (1 - (v - min) / (max - min));
  for (const v of tk) {
    svg.append(s("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), class: v === min ? "axis" : "grid" }),
      s("text", { x: L - 7, y: Y(v) + 3.5, class: "tick", "text-anchor": "end" }, compact(v)));
  }
  return { svg, Y, min, max };
}

function xLabels(svg, labels, X, W, H, R, room) {
  const n = labels.length, step = n > 1 ? X(1) - X(0) : W, every = Math.max(1, Math.ceil(room / step));
  labels.forEach((t, i) => {
    if ((n - 1 - i) % every) return;
    const last = i === n - 1 && X(i) + room / 2 > W - R;
    svg.append(s("text", { x: last ? W - R + 2 : X(i), y: H - 8, class: "tick", "text-anchor": last ? "end" : "middle" }, t));
  });
}

/** The white evolution curve with green up / red down arrows.
 *  points: [{x, title, v, note}] */
export function lineChart(host, { points, unit, label }) {
  responsive(host, (W, first) => {
    host.replaceChildren();
    const H = W < 520 ? 220 : 270, L = 46, R = 14, T = 30, B = 28, n = points.length;
    const hi = Math.max(1, ...points.map(p => p.v ?? 0)) * 1.12;
    const { svg, Y } = frame(W, H, L, R, T, B, 0, hi, { "aria-label": `${label} : courbe d'évolution` });
    const step = (W - L - R) / Math.max(1, n), X = i => L + step * (i + 0.5);
    xLabels(svg, points.map(p => p.x), X, W, H, R, 52);

    const segments = [[]];
    points.forEach((p, i) => { if (p.v == null) segments.push([]); else segments[segments.length - 1].push([X(i), Y(p.v)]); });
    const gradient = "wash-" + Math.random().toString(36).slice(2, 7);
    svg.append(s("defs", null, s("linearGradient", { id: gradient, x1: 0, y1: 0, x2: 0, y2: 1 },
      s("stop", { offset: "0", "stop-color": "#fff", "stop-opacity": ".16" }), s("stop", { offset: "1", "stop-color": "#fff", "stop-opacity": "0" }))));
    for (const seg of segments.filter(q => q.length)) {
      const d = monotone(seg);
      if (seg.length > 1) svg.append(s("path", { d: `${d} L${seg[seg.length - 1][0]},${H - B} L${seg[0][0]},${H - B} Z`, fill: `url(#${gradient})`, class: "area" }));
      const line = s("path", { d, class: "curve", pathLength: 1 });
      if (first && !reducedMotion()) line.classList.add("draw");
      svg.append(line);
      if (seg.length === 1) svg.append(s("circle", { cx: seg[0][0], cy: seg[0][1], r: 3, class: "dot-white" }));
    }

    const size = clamp(step / 3.2, 2.8, 4.5);
    points.forEach((p, i) => {
      const prev = points[i - 1];
      if (!prev || p.v == null || prev.v == null || p.v === prev.v) return;
      const up = p.v > prev.v;
      svg.append(arrowShape(X(i), Y(p.v) + (up ? -11 : 11), up, size));
    });

    // the record and the latest value
    let best = -1;
    points.forEach((p, i) => { if (p.v != null && (best < 0 || p.v > points[best].v)) best = i; });
    let last = n - 1;
    while (last >= 0 && points[last].v == null) last--;
    for (const i of new Set([best, last])) {
      if (i < 0) continue;
      const x = X(i), y = Y(points[i].v);
      svg.append(s("circle", { cx: x, cy: y, r: 4, class: "marker" }));
      const text = (i === best && n > 1 ? "record " : "") + compact(points[i].v);
      const anchor = x > W - 60 ? "end" : x < L + 40 ? "start" : "middle";
      if (i === best || Math.abs(X(best) - x) > 70) svg.append(s("text", { x: anchor === "end" ? W - R : x, y: Math.max(12, y - 19), class: "val", "text-anchor": anchor }, text));
    }

    const cross = s("line", { y1: T, y2: H - B, class: "cross" }), focus = s("circle", { r: 5, class: "focus" });
    svg.append(cross, focus);
    host.append(svg);
    interact(host, svg, {
      count: n, xOf: X, indexAt: px => clamp(Math.floor((px - L) / step), 0, n - 1),
      content: i => {
        const p = points[i], prev = points[i - 1];
        return [h("div", { class: "tip-title" }, p.title || p.x),
          h("div", null, h("strong", null, fmt(p.v)), ` ${unit}`),
          prev && p.v != null && prev.v != null ? h("div", null, changeBadge(p.v, prev.v, "vs avant")) : null,
          p.note ? h("div", { class: "tip-note" }, p.note) : null].filter(Boolean);
      },
      onIndex: i => {
        const on = i >= 0 && points[i].v != null;
        cross.style.opacity = i >= 0 ? 1 : 0;
        focus.style.opacity = on ? 1 : 0;
        if (i >= 0) { cross.setAttribute("x1", X(i)); cross.setAttribute("x2", X(i)); }
        if (on) { focus.setAttribute("cx", X(i)); focus.setAttribute("cy", Y(points[i].v)); }
      },
    });
  });
}

/** The followers. The curve is light green over the days that won some, light red over the days that lost some; under it, on
 *  the same days: how many came, how many left, how many videos went out.
 *  slots: [{x, short, title, from, to, v, up, down, posts}], line: [{t, v}] (from, to and t in ms), per: "jour" */
export function growthChart(host, { slots, line, label, per, animate }) {
  responsive(host, (W, first) => {
    host.replaceChildren();
    const moving = animate && first && !reducedMotion();
    const wide = W >= 520, n = slots.length, L = 38, R = 14, step = (W - L - R) / n;
    const most = Math.max(1, ...slots.map(q => q.up)), least = Math.max(0, ...slots.map(q => q.down)), posts = Math.max(1, ...slots.map(q => q.posts));
    const told = step >= 10 + 6.6 * (1 + fmt(Math.max(most, least)).length), counted = step >= 26;      // a figure on each column, or only on the longest
    const top = 24, bottom = top + (wide ? 190 : 140);
    const unit = (wide ? 62 : 48) / (most + least), moves = bottom + 26, zero = moves + 20 + most * unit;
    const sent = zero + least * unit + (least ? 38 : 26), ground = sent + (counted ? 20 : 9) + (wide ? 26 : 20), H = ground + 26;

    const values = line.map(p => p.v), lo = Math.min(...values), hi = Math.max(...values), pad = Math.max(1, (hi - lo) * 0.12);
    const { svg, Y } = frame(W, H, L, R, top, H - bottom, Math.max(0, lo - pad), hi + pad, { "aria-label": label });
    const X = t => {
      const i = Math.max(0, slots.findIndex(q => t <= q.to)), q = t > slots[n - 1].to ? slots[n - 1] : slots[i];
      return L + step * (slots.indexOf(q) + clamp((t - q.from) / (q.to - q.from), 0, 1));
    };
    const band = s("rect", { y: top - 8, width: step, height: ground - top + 8, rx: 6, class: "band" });
    svg.append(band);

    // the curve, cut at the border of each slot: every piece has the colour of its day
    const between = t => {
      const i = line.findIndex(p => p.t >= t), a = line[i - 1], b = line[i];
      return a.v + (b.v - a.v) * (t - a.t) / (b.t - a.t);
    };
    const cuts = slots.slice(1).map(q => q.from).filter(t => t > line[0].t && t < line[line.length - 1].t).map(t => ({ t, v: between(t), cut: true }));
    const pts = [];
    for (const p of [...line, ...cuts].sort((a, b) => a.t - b.t || (a.cut ? 1 : -1))) {
      const x = X(p.t), before = pts[pts.length - 1];
      if (before && x - before.x < 0.05) { if (!p.cut) before.y = Y(p.v); continue; }       // two readings in the same minute
      pts.push({ x, y: Y(p.v), t: p.t });
    }
    const id = "tone-" + Math.random().toString(36).slice(2, 7);
    svg.append(s("defs", null, ["up", "down", "flat"].map(tone => s("linearGradient", { id: `${id}-${tone}`, gradientUnits: "userSpaceOnUse", x1: 0, y1: top, x2: 0, y2: bottom, class: `trend-${tone}` },
      s("stop", { offset: "0", "stop-color": "currentColor", "stop-opacity": ".3" }), s("stop", { offset: "1", "stop-color": "currentColor", "stop-opacity": ".03" })))));
    const drawn = s("g", { class: moving ? "reveal" : "" });
    const toneAt = t => { const q = slots.find(x => t <= x.to) || slots[n - 1]; return q.up > q.down ? "up" : q.up < q.down ? "down" : "flat"; };
    const runs = [];                                         // the days of the same colour, side by side, are one line
    pieces(pts.map(p => [p.x, p.y])).forEach((d, i) => {
      const tone = toneAt((pts[i].t + pts[i + 1].t) / 2), run = runs[runs.length - 1];
      if (run?.tone === tone) { run.d += d; run.end = pts[i + 1]; } else runs.push({ tone, start: pts[i], end: pts[i + 1], d: `M${pts[i].x},${pts[i].y}${d}` });
    });
    for (const r of runs) drawn.append(s("path", { d: `${r.d} L${r.end.x},${bottom} L${r.start.x},${bottom} Z`, fill: `url(#${id}-${r.tone})` }), s("path", { d: r.d, class: `trend trend-${r.tone}` }));
    // the first and the last figure, on the side where the curve is not
    const besides = (p, x0, x1, gap) => {
      const near = pts.filter(q => q.x > x0 && q.x < x1).map(q => q.y).concat([x0, x1].map(x => {
        const i = pts.findIndex(q => q.x >= x), a = pts[i - 1], b = pts[i];
        return !b ? tail.y : !a ? head.y : a.y + (b.y - a.y) * (x - a.x) / (b.x - a.x);
      })), high = Math.min(...near), low = Math.max(...near);
      return (p.y - high <= low - p.y || low + gap + 8 > bottom) && high - gap > 8 ? high - gap : low + gap + 8;
    };
    const head = pts[0], tail = pts[pts.length - 1], start = fmt(line[0].v), last = fmt(line[line.length - 1].v);
    drawn.append(
      s("text", { x: head.x + 3, y: besides(head, head.x, head.x + 7 * start.length + 6, 7), class: "val" }, start),
      s("circle", { cx: tail.x, cy: tail.y, r: 4.5, class: `tip-dot trend-${toneAt(tail.t)}` }),
      s("text", { x: tail.x + 5, y: besides(tail, tail.x - 8.5 * last.length, tail.x, 11), class: "val last", "text-anchor": "end" }, last));
    svg.append(drawn);

    // who came, who left, and the videos of the day
    const width = clamp(step - (step > 14 ? 8 : 2), 3, 22);
    const caption = (y, ...parts) => svg.append(s("text", { x: 0, y, class: "tick" }, parts));
    const mark = (tone, sign) => s("tspan", { class: `trend-${tone}` }, sign);
    caption(moves, mark("up", "▲"), " gagnés  ", mark("down", "▼"), ` perdus, par ${per}`);
    caption(sent, mark("post", "■"), ` reposts, par ${per}`);
    svg.append(s("line", { x1: L, x2: W - R, y1: zero, y2: zero, class: "axis" }), s("line", { x1: L, x2: W - R, y1: ground, y2: ground, class: "axis" }));
    const best = slots.reduce((a, q, i) => (q.up > slots[a].up ? i : a), 0), worst = slots.reduce((a, q, i) => (q.down > slots[a].down ? i : a), 0);
    slots.forEach((q, i) => {
      const x = L + step * i + (step - width) / 2, middle = x + width / 2;
      const bar = (base, y, cls) => svg.append(s("path", { d: column(x, width, base, y), class: `bar ${cls}${moving ? " grow" : ""}`, style: { "--i": String(i) } }));
      const say = (y, text) => svg.append(s("text", { x: middle, y, class: "val", "text-anchor": "middle" }, text));
      if (q.up) bar(zero - 1, zero - Math.max(3, q.up * unit), "came");
      if (q.down) bar(zero + 1, zero + Math.max(3, q.down * unit), "left");
      if (q.posts) bar(ground - 1, ground - Math.max(3, q.posts / posts * (wide ? 26 : 20)), "");
      if (q.up && (told || i === best)) say(zero - Math.max(3, q.up * unit) - 5, `+${fmt(q.up)}`);
      if (q.down && (told || i === worst)) say(zero + Math.max(3, q.down * unit) + 13, `−${fmt(q.down)}`);
      if (q.posts && counted) say(ground - Math.max(3, q.posts / posts * (wide ? 26 : 20)) - 5, fmt(q.posts));
    });
    xLabels(svg, slots.map(q => (step < 48 && q.short) || q.x), i => L + step * (i + 0.5), W, H, R, slots[0].short ? 30 : 60);

    const focus = s("circle", { r: 5, class: "focus" });
    svg.append(focus);
    host.append(svg);
    interact(host, svg, {
      above: true, count: n, xOf: i => L + step * (i + 0.5), indexAt: px => clamp(Math.floor((px - L) / step), 0, n - 1),
      content: i => {
        const q = slots[i], move = (dir, sign, v) => h("span", { class: `chg ${v ? dir : "flat"}` }, h("b", { "aria-hidden": "true" }, dir === "up" ? "▲" : "▼"), ` ${v ? sign : ""}${fmt(v)}`);
        return [h("div", { class: "tip-title" }, q.title), h("div", null, h("strong", null, fmt(q.v)), " abonnés"),
          h("div", null, move("up", "+", q.up), " gagnés  ", move("down", "−", q.down), " perdus"),
          h("div", { class: "tip-note" }, q.posts ? `${fmt(q.posts)} repost${q.posts > 1 ? "s" : ""}` : "aucun repost")];
      },
      onIndex: i => {
        const p = i < 0 ? null : pts.filter(q => q.t <= slots[i].to).pop();
        band.style.opacity = i < 0 ? 0 : 1;
        focus.style.opacity = p ? 1 : 0;
        if (i >= 0) band.setAttribute("x", L + step * i);
        if (p) { focus.setAttribute("cx", p.x); focus.setAttribute("cy", p.y); }
      },
    });
  });
}

/** Selected period (white) against the previous one (grey), cumulated day after day. */
export function compareChart(host, { points, unit, curName, prevName }) {
  responsive(host, W => {
    host.replaceChildren(h("div", { class: "keys" },
      h("span", null, h("i", { class: "key-cur" }), curName), h("span", null, h("i", { class: "key-prev" }), prevName)));
    const H = W < 520 ? 210 : 250, L = 46, R = 46, T = 14, B = 28, n = points.length;
    const hi = Math.max(1, ...points.flatMap(p => [p.cur ?? 0, p.prev ?? 0])) * 1.06;
    const { svg, Y } = frame(W, H, L, R, T, B, 0, hi, { "aria-label": `${unit} cumulés, comparaison avec la période précédente` });
    const step = (W - L - R) / Math.max(1, n), X = i => L + step * (i + 0.5);
    xLabels(svg, points.map(p => p.x), X, W, H, R, 52);
    const ends = [];
    for (const [key, cls] of [["prev", "prev"], ["cur", "cur"]]) {
      const pts = points.map((p, i) => (p[key] == null ? null : [X(i), Y(p[key])])).filter(Boolean);
      if (!pts.length) continue;
      svg.append(s("path", { d: monotone(pts), class: `series ${cls}` }));
      const lastPoint = pts[pts.length - 1];
      svg.append(s("circle", { cx: lastPoint[0], cy: lastPoint[1], r: 4, class: `marker ${cls}` }));
      const lastValue = [...points].reverse().find(p => p[key] != null)[key];
      ends.push({ x: lastPoint[0], y: lastPoint[1], text: compact(lastValue) });
    }
    ends.sort((a, b) => a.y - b.y).forEach((e, i) => {
      if (i && e.y - ends[i - 1].y < 14) e.y = ends[i - 1].y + 14;
      svg.append(s("text", { x: e.x + 7, y: e.y + 4, class: "val" }, e.text));
    });
    const cross = s("line", { y1: T, y2: H - B, class: "cross" });
    svg.append(cross);
    host.append(svg);
    interact(host, svg, {
      count: n, xOf: X, indexAt: px => clamp(Math.floor((px - L) / step), 0, n - 1),
      content: i => {
        const p = points[i];
        return [h("div", { class: "tip-title" }, p.title || p.x),
          h("div", { class: "tip-row" }, h("i", { class: "key-cur" }), h("strong", null, fmt(p.cur)), " ", curName),
          h("div", { class: "tip-row" }, h("i", { class: "key-prev" }), h("strong", null, fmt(p.prev)), " ", prevName),
          h("div", null, changeBadge(p.cur, p.prev))];
      },
      onIndex: i => {
        cross.style.opacity = i >= 0 ? 1 : 0;
        if (i >= 0) { cross.setAttribute("x1", X(i)); cross.setAttribute("x2", X(i)); }
      },
    });
  });
}

/** Columns (one series). bars: [{x, title, v, note, prev}] */
export function barChart(host, { bars, unit, label, values = "max", arrows = false, onPick }) {
  responsive(host, (W, first) => {
    host.replaceChildren();
    const H = arrows ? 230 : 200, L = 46, R = 8, T = arrows ? 40 : 22, B = 28, n = bars.length;
    const hi = Math.max(1, ...bars.map(b => b.v ?? 0));
    const { svg, Y } = frame(W, H, L, R, T, B, 0, hi, { "aria-label": label });
    const step = (W - L - R) / Math.max(1, n), X = i => L + step * (i + 0.5);
    const bw = clamp(step - 3, 3, 24), base = Y(0);
    const best = bars.reduce((a, b, i) => ((b.v ?? 0) > (bars[a].v ?? 0) ? i : a), 0);
    const marks = [];
    bars.forEach((b, i) => {
      const v = b.v ?? 0, y = Y(v), x = X(i) - bw / 2;
      const bar = s("path", {
        d: base - y > 0.5 ? column(x, bw, base, y) : `M${x},${base} h${bw}`,
        class: "bar" + (first && !reducedMotion() ? " grow" : ""), style: { "--i": String(i) },
      });
      marks.push(bar);
      svg.append(bar);
      const room = step >= 34;
      if (v > 0 && (values === "all" ? room || i === best : i === best)) svg.append(s("text", { x: X(i), y: y - 6, class: "val", "text-anchor": "middle" }, compact(v)));
      const c = arrows && b.prev != null ? (b.v > b.prev ? "up" : b.v < b.prev ? "down" : null) : null;
      if (c) svg.append(arrowShape(X(i), y - 26, c === "up", 5));
    });
    xLabels(svg, bars.map(b => b.x), X, W, H, R, n > 12 ? 30 : Math.min(step, 40));
    host.append(svg);
    if (onPick) svg.addEventListener("click", e => onPick(clamp(Math.floor((e.clientX - svg.getBoundingClientRect().left - L) / step), 0, n - 1)));
    interact(host, svg, {
      count: n, xOf: X, indexAt: px => clamp(Math.floor((px - L) / step), 0, n - 1),
      content: i => {
        const b = bars[i];
        return [h("div", { class: "tip-title" }, b.title || b.x),
          h("div", null, h("strong", null, fmt(b.v)), ` ${unit}`),
          b.prev != null ? h("div", null, changeBadge(b.v, b.prev, "vs avant")) : null,
          b.note ? h("div", { class: "tip-note" }, b.note) : null].filter(Boolean);
      },
      onIndex: i => marks.forEach((m, k) => m.classList.toggle("hot", k === i)),
    });
  });
}
