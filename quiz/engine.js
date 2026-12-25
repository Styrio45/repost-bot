// Small drawing kit: every picture is a pure function of the time, so a video is always rendered the same way.
const W = 1080, H = 1920, TAU = Math.PI * 2;
const cv = document.getElementById("c"), g = cv.getContext("2d");
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k, seg = (t, a, b) => clamp((t - a) / (b - a));
const out3 = k => 1 - (1 - k) ** 3, in3 = k => k ** 3, back = (k, s = 1.8) => 1 + (s + 1) * (k - 1) ** 3 + s * (k - 1) ** 2;
const spring = k => (k <= 0 ? 0 : k >= 1 ? 1 : 1 - Math.exp(-6.5 * k) * Math.cos(k * 13));
const seeded = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const art = {}, side = {}, SKINS = {}, GAMES = {};
/** Something drawn once and used in every picture. */
const layer = (key, w, h, draw) => side[key] ||= (() => { const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d")); return c; })();

function put(fn, x = 0, y = 0, { s = 1, sx = s, sy = s, r = 0, a = 1, skew = 0 } = {}) {
  if (a <= 0) return; g.save(); g.translate(x, y); if (r) g.rotate(r); if (skew) g.transform(1, 0, skew, 1, 0, 0); g.scale(sx, sy); g.globalAlpha *= clamp(a); fn(g); g.restore();
}
/** One line of text, made smaller when it is wider than max. */
function words(s, x, y, size, { font = "Anton", fill = "#fff", line, lw = 0, align = "center", glow, blur = 0, max = 900, a = 1 } = {}) {
  g.save(); g.globalAlpha *= a; g.textAlign = align; g.textBaseline = "alphabetic"; g.font = `${size}px "${font}"`;
  const w = g.measureText(s).width; if (w > max) { size *= max / w; lw *= max / w; g.font = `${size}px "${font}"`; }
  g.lineJoin = "round"; if (glow) { g.shadowColor = glow; g.shadowBlur = blur; }
  if (line) { g.strokeStyle = line; g.lineWidth = lw; g.strokeText(s, x, y); if (glow) g.shadowBlur = 0; }
  g.fillStyle = fill; g.fillText(s, x, y); g.restore(); return Math.min(w, max);
}
function wide(s, size, font) { g.save(); g.font = `${size}px "${font}"`; const w = g.measureText(s).width; g.restore(); return w; }
/** The words cut in one to `most` lines, so that they are as large as they can be in max x high. */
const fit = (() => { const known = new Map(); return (text, { size, font, max, high = 1e9, most = 3, step = 1.16 }) => {
  const key = [text, size, font, max, high, most].join("|"); if (known.has(key)) return known.get(key);
  const w = text.split(" "), long = (a, b) => wide(w.slice(a, b).join(" "), 100, font), cuts = (a, left) => left === 1 ? [[[a, w.length]]] : Array.from({ length: w.length - a - left + 1 }, (_, i) => a + i + 1).flatMap(b => cuts(b, left - 1).map(rest => [[a, b], ...rest]));
  let best = { size: 0 };
  for (let n = 1; n <= Math.min(most, w.length); n++) for (const c of cuts(0, n)) {   // as large as possible, then lines of the same length, and no line of two letters
    const said = c.map(([a, b]) => w.slice(a, b).join(" ")), m = Math.max(...c.map(([a, b]) => long(a, b))), z = Math.min(size, max / m * 100, high / (n * step)), gain = z / best.size;
    if (n > 1 && said.some(x => x.length < 3)) continue; if (gain > 1.04 || (n === best.lines?.length && gain > .98 && m < best.m * .99)) best = { size: z, m, lines: said, wide: m * z / 100, high: n * z * step, step: z * step };
  }
  known.set(key, best); return best; }; })();
/** Those lines, centred on y. */
function lines(text, x, y, o) { const f = fit(text, o); f.lines.forEach((s, i) => words(s, x, y + (i - (f.lines.length - 1) / 2) * f.step + f.size * .36, f.size, { ...o, max: 1e9, lw: (o.lw || 0) * f.size / o.size })); return f; }
function box(x, y, w, h, r, fill, line, lw = 3) { g.beginPath(); g.roundRect(x, y, w, h, r); if (fill) { g.fillStyle = fill; g.fill(); } if (line) { g.strokeStyle = line; g.lineWidth = lw; g.stroke(); } }
const pic = (name, x, y, size, o = {}) => put(() => g.drawImage(art[name], -size / 2, -size / 2, size, size), x, y, o);
const fade = (stops, x0, y0, x1, y1) => { const f = g.createLinearGradient(x0, y0, x1, y1); stops.forEach(([p, c]) => f.addColorStop(p, c)); return f; };
const ball = (stops, x, y, r) => { const f = g.createRadialGradient(x, y, 0, x, y, r); stops.forEach(([p, c]) => f.addColorStop(p, c)); return f; };
const all = fill => { g.fillStyle = fill; g.fillRect(-60, -60, W + 120, H + 120); };
const path = (...p) => { g.beginPath(); p.forEach(([x, y], i) => g[i ? "lineTo" : "moveTo"](x, y)); g.closePath(); };
/** The whole picture jumps after a hit, less and less. */
const shake = (t, hits, force = 22) => hits.reduce((o, [at, f = 1]) => { const d = t - at; if (d < 0 || d > .45) return o; const k = force * f * Math.exp(-d * 9); return [o[0] + k * Math.sin(d * 95 + at), o[1] + k * Math.cos(d * 83 + at * 2)]; }, [0, 0]);
const flash = (t, at, len = .3, color = "#fff", a = 1) => { const d = t - at; if (d >= 0 && d < len) { g.save(); g.globalAlpha = a * (1 - d / len) ** 1.6; all(color); g.restore(); } };
const tick = (x, y, size, color) => { g.save(); g.translate(x, y); g.strokeStyle = color; g.lineWidth = size * .2; g.lineCap = g.lineJoin = "round"; g.beginPath(); g.moveTo(-size * .32, 0); g.lineTo(-size * .08, size * .25); g.lineTo(size * .36, -size * .27); g.stroke(); g.restore(); };
const cross = (x, y, size, color) => { g.save(); g.translate(x, y); g.strokeStyle = color; g.lineWidth = size * .2; g.lineCap = "round"; g.beginPath(); const k = size * .27; g.moveTo(-k, -k); g.lineTo(k, k); g.moveTo(k, -k); g.lineTo(-k, k); g.stroke(); g.restore(); };

async function start(show, pictures, fonts) {
  await Promise.all(fonts.map(f => document.fonts.load(`80px "${f}"`, JSON.stringify(show) + "AZ019!?正解クイズアニメ最強王者夜夢")));
  await Promise.all(Object.entries(pictures).map(([k, v]) => new Promise((ok, no) => { const i = new Image(); i.onload = () => { art[k] = i; ok(); }; i.onerror = () => no(new Error("picture " + k)); i.src = v; })));
  const scene = play(show);
  window.scene = scene; window.shot = (t, q = .93) => { g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over"; g.filter = "none"; scene.draw(t); return cv.toDataURL(scene.clear ? "image/png" : "image/jpeg", q).split(",")[1]; };
  window.ready = true;
}
