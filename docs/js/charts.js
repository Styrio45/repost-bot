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
function interact(host, svg, { count, xOf, indexAt, content, onIndex }) {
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
    tip.style.top = `${box.top - hostBox.top}px`;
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

/* smooth curve that never overshoots the data (monotone cubic) */
function monotone(pts) {
  if (pts.length === 1) return `M${pts[0][0]},${pts[0][1]}`;
  const n = pts.length, dx = [], slope = [], m = [];
  for (let i = 0; i < n - 1; i++) { dx[i] = pts[i + 1][0] - pts[i][0]; slope[i] = (pts[i + 1][1] - pts[i][1]) / dx[i]; }
  m[0] = slope[0]; m[n - 1] = slope[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = slope[i - 1] * slope[i] <= 0 ? 0 : (slope[i - 1] + slope[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (!slope[i]) { m[i] = 0; m[i + 1] = 0; continue; }
    const a = m[i] / slope[i], b = m[i + 1] / slope[i], q = a * a + b * b;
    if (q > 9) { const t = 3 / Math.sqrt(q); m[i] = t * a * slope[i]; m[i + 1] = t * b * slope[i]; }
  }
  let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 0; i < n - 1; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[i + 1], k = dx[i] / 3;
    d += ` C${x0 + k},${y0 + m[i] * k} ${x1 - k},${y1 - m[i + 1] * k} ${x1},${y1}`;
  }
  return d;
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
export function lineChart(host, { points, unit, label, zero = true, arrows = true }) {
  responsive(host, (W, first) => {
    host.replaceChildren();
    const H = W < 520 ? 220 : 270, L = 46, R = 14, T = 30, B = 28, n = points.length;
    const values = points.map(p => p.v).filter(v => v != null);
    let lo = zero ? 0 : Math.min(...values), hi = Math.max(...values, zero ? 1 : lo);
    if (!zero) { const pad = Math.max(1, (hi - lo) * 0.25); lo = Math.max(0, lo - pad); hi += pad; }
    else hi *= 1.12;
    const { svg, Y } = frame(W, H, L, R, T, B, lo, hi, { "aria-label": `${label} : courbe d'évolution` });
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
    if (arrows) points.forEach((p, i) => {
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
      const v = b.v ?? 0, y = Y(v), height = base - y, x = X(i) - bw / 2, r = Math.min(4, bw / 2, height);
      const bar = s("path", {
        d: height > 0.5 ? `M${x},${base} V${y + r} Q${x},${y} ${x + r},${y} H${x + bw - r} Q${x + bw},${y} ${x + bw},${y + r} V${base} Z` : `M${x},${base} h${bw}`,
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
