// Small drawing kit: every picture is a pure function of the time, so a video is always rendered the same way.
const W = 1080, H = 1920, TAU = Math.PI * 2;
const cv = document.getElementById("c"), g = cv.getContext("2d");
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k, seg = (t, a, b) => clamp((t - a) / (b - a));
const out3 = k => 1 - (1 - k) ** 3, in3 = k => k ** 3, io = k => (k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2), back = (k, s = 1.8) => 1 + (s + 1) * (k - 1) ** 3 + s * (k - 1) ** 2;
const spring = k => (k <= 0 ? 0 : k >= 1 ? 1 : 1 - Math.exp(-6.5 * k) * Math.cos(k * 13));
const seeded = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const art = {}, side = {};
const layer = (key, w, h, draw) => side[key] ||= (() => { const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d")); return c; })();

function put(fn, x = 0, y = 0, { s = 1, sx = s, sy = s, r = 0, a = 1, skew = 0 } = {}) {
  if (a <= 0) return; g.save(); g.translate(x, y); if (r) g.rotate(r); if (skew) g.transform(1, 0, skew, 1, 0, 0); g.scale(sx, sy); g.globalAlpha *= clamp(a); fn(g); g.restore();
}
/** One line of text, made smaller when it is wider than max. */
function words(s, x, y, size, { font = "Anton", fill = "#fff", line, lw = 0, align = "center", glow, blur = 0, max = 900, a = 1, shadow } = {}) {
  g.save(); g.globalAlpha *= a; g.textAlign = align; g.textBaseline = "alphabetic"; g.font = `${size}px "${font}"`;
  const w = g.measureText(s).width; if (w > max) { size *= max / w; g.font = `${size}px "${font}"`; }
  g.lineJoin = "round";
  if (shadow) { g.fillStyle = shadow; g.strokeStyle = shadow; g.lineWidth = lw; if (lw) g.strokeText(s, x + size * .045, y + size * .06); g.fillText(s, x + size * .045, y + size * .06); }
  if (glow) { g.shadowColor = glow; g.shadowBlur = blur; }
  if (line) { g.strokeStyle = line; g.lineWidth = lw; g.strokeText(s, x, y); }
  if (glow && line) { g.shadowBlur = 0; }
  g.fillStyle = fill; g.fillText(s, x, y); g.restore(); return Math.min(w, max);
}
function wide(s, size, font) { g.save(); g.font = `${size}px "${font}"`; const w = g.measureText(s).width; g.restore(); return w; }
function box(x, y, w, h, r, fill, line, lw = 3) { g.beginPath(); g.roundRect(x, y, w, h, r); if (fill) { g.fillStyle = fill; g.fill(); } if (line) { g.strokeStyle = line; g.lineWidth = lw; g.stroke(); } }
const pic = (name, x, y, size, o = {}) => put(() => g.drawImage(art[name], -size / 2, -size / 2, size, size), x, y, o);
const fade = (stops, x0, y0, x1, y1) => { const f = g.createLinearGradient(x0, y0, x1, y1); stops.forEach(([p, c]) => f.addColorStop(p, c)); return f; };
const ball = (stops, x, y, r) => { const f = g.createRadialGradient(x, y, 0, x, y, r); stops.forEach(([p, c]) => f.addColorStop(p, c)); return f; };
/** The whole picture jumps after a hit, less and less. */
const shake = (t, hits, force = 22) => hits.reduce((o, [at, f = 1]) => { const d = t - at; if (d < 0 || d > .45) return o; const k = force * f * Math.exp(-d * 9); return [o[0] + k * Math.sin(d * 95 + at), o[1] + k * Math.cos(d * 83 + at * 2)]; }, [0, 0]);
const flash = (t, at, len = .3, color = "#fff", a = 1) => { const d = t - at; if (d >= 0 && d < len) { g.save(); g.globalAlpha = a * (1 - d / len) ** 1.6; g.fillStyle = color; g.fillRect(-60, -60, W + 120, H + 120); g.restore(); } };

async function start(pictures, scene) {
  await Promise.all(["Anton", "Bangers", "Dela Gothic One"].map(f => document.fonts.load(`80px "${f}"`, "AZ019!正解クイズだれ？")));
  await Promise.all(Object.entries(pictures).map(([k, v]) => new Promise((ok, no) => { const i = new Image(); i.onload = () => { art[k] = i; ok(); }; i.onerror = () => no(new Error("picture " + k)); i.src = v; })));
  window.scene = scene; window.shot = (t, q = .93) => { g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over"; g.filter = "none"; scene.draw(t); return cv.toDataURL("image/jpeg", q).split(",")[1]; };
  window.ready = true;
}
