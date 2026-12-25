// The anime side: the look of a manga page, a neon street, cherry trees… Nothing is taken from a manga.
SKINS.anime = show => {
  const BIG = "Dela Gothic One", FUN = "Bangers", INK = "#07060b", tint = show.color || "#ff3b30", dark = show.deep || "#3a0a10";
  const LOOKS = {
    manga: { draw: (t, u, c, d) => (u >= 0 ? blaze : night)(t, c || tint, d || dark), title: ["#fff36b", "#ff9d1c"], glow: "rgba(255,80,40,.8)", dare: tint, own: true },
    sakura: { draw: sakura, title: ["#fff0f6", "#ff8fc0"], glow: "rgba(255,120,190,.8)", dare: "#e0407f" },
    neon: { draw: neon, title: ["#b8fbff", "#2fd8ff"], glow: "rgba(47,216,255,.9)", dare: "#ff2fa0" },
    paper: { draw: paper, title: ["#ff6a4d", "#e5121d"], glow: "rgba(255,255,255,.9)", dare: "#e5121d", light: true },
    ocean: { draw: ocean, title: ["#fff6c4", "#ffc531"], glow: "rgba(255,200,90,.8)", dare: "#ff5a3d" },
    torii: { draw: torii, title: ["#fff1b8", "#ffb02e"], glow: "rgba(255,120,30,.85)", dare: "#c4122f" },
  };
  const look = LOOKS[show.look] || LOOKS.manga, PANEL = look.light ? "#fff" : INK, PEN = look.light ? INK : "#fff", EDGE = look.light ? INK : "#fff";

  function speed(t, { color = "#fff", many = 96, near = 560, power = .3, cx = W / 2, cy = 900, plain = "#fff" } = {}) {   // twelve drawings a second, like the real thing
    const r = seeded(1 + Math.floor(t * 12) * 77); g.save(); g.translate(cx, cy);
    for (let i = 0; i < many; i++) { const a = (i + r()) / many * TAU, d = near + r() * 330, w = .004 + r() * .016; g.globalAlpha = power * (.35 + r() * .65); g.fillStyle = r() < .3 ? color : plain; path([Math.cos(a) * d, Math.sin(a) * d], [Math.cos(a - w) * 1500, Math.sin(a - w) * 1500], [Math.cos(a + w) * 1500, Math.sin(a + w) * 1500]); g.fill(); }
    g.restore();
  }
  const dots = color => layer("dots" + color, W + 120, H + 120, c => { c.fillStyle = color; for (let y = 0, k = 0; y < H + 120; y += 23, k++) for (let x = k % 2 * 13; x < W + 120; x += 26) { const e = Math.max(clamp((y - 1180) / 760), clamp((430 - y) / 520)) + .18 * clamp(Math.abs(x - 600) / 600 - .55); if (e > .02) { c.beginPath(); c.arc(x, y, 14 * Math.sqrt(e), 0, TAU); c.fill(); } } });
  function night(t, color, deep) { all(ball([[0, deep], [.75, "#0a0812"], [1, "#040308"]], W / 2, 900, 1250)); g.save(); g.globalAlpha = .5; g.drawImage(dots(color), -60, -60 + Math.sin(t * 1.4) * 14); g.restore(); speed(t, { color }); }
  function blaze(t, color, deep) { all(ball([[0, "#fff"], [.22, color], [1, deep]], W / 2, 930, 1300)); g.save(); g.globalAlpha = .55; g.drawImage(dots(INK), -60, -60); g.restore(); speed(t, { color: INK, many: 130, near: 430, power: .85, cy: 930 }); }
  const petal = (x, y, z, r, color) => put(() => { g.fillStyle = color; g.beginPath(); g.moveTo(0, -z); g.bezierCurveTo(z * .9, -z * .7, z * .7, z * .7, 0, z); g.bezierCurveTo(-z * .7, z * .7, -z * .9, -z * .7, 0, -z); g.fill(); }, x, y, { r });
  function sakura(t) {
    all(fade([[0, "#120a30"], [.4, "#3a1757"], [.72, "#8c2f73"], [1, "#2a0f36"]], 0, 0, 0, H));
    g.save(); g.shadowColor = "rgba(255,214,235,.9)"; g.shadowBlur = 130; g.fillStyle = "#ffe9f2"; g.beginPath(); g.arc(W / 2, 760, 330, 0, TAU); g.fill(); g.restore(); g.fillStyle = "rgba(58,23,87,.55)"; g.beginPath(); g.arc(W / 2, 760, 334, 0, TAU); g.fill();
    g.drawImage(layer("tree", W + 120, H + 120, c => { const r = seeded(15); c.lineCap = "round"; const grow = (x, y, a, l, w, n) => { const ex = x + Math.cos(a) * l, ey = y + Math.sin(a) * l; c.strokeStyle = "#150920"; c.lineWidth = w; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo((x + ex) / 2 + (r() - .5) * 40, (y + ey) / 2 + (r() - .5) * 40, ex, ey); c.stroke(); if (n < 4) for (let i = 0; i < 1 + n; i++) { const z = 15 + r() * 26; c.fillStyle = ["#ffc4dd", "#ff9fc8", "#ffe3ef", "#f57fb3"][Math.floor(r() * 4)]; c.globalAlpha = .9; for (let k = 0; k < 5; k++) { c.beginPath(); c.arc(ex + Math.cos(k * TAU / 5) * z * .6 + (r() - .5) * 60, ey + Math.sin(k * TAU / 5) * z * .6 + (r() - .5) * 50, z * .56, 0, TAU); c.fill(); } c.globalAlpha = 1; } if (n) for (let i = 0; i < 2 + (r() < .4); i++) grow(ex, ey, a + (r() - .5) * 1.25, l * (.62 + r() * .22), w * .62, n - 1); };
      grow(-20, 60, .5, 210, 40, 5); grow(W + 140, 180, Math.PI - .45, 200, 36, 5); grow(-20, H + 60, -.85, 200, 34, 4); grow(W + 140, H + 40, Math.PI + .8, 200, 34, 4); }), -60 + Math.sin(t * .9) * 5, -60);
    const q = seeded(2); for (let i = 0; i < 54; i++) { const v = 90 + q() * 150, y = (q() * (H + 100) + t * v) % (H + 100) - 50, x = (q() * (W + 300) + t * 60 + Math.sin(t * 1.6 + i) * 70) % (W + 300) - 150; petal(x, y, 9 + q() * 13, t * (1 + q() * 2) + i, ["#ffd2e4", "#ffaccf", "#fff0f6"][i % 3]); }
    g.fillStyle = fade([[0, "rgba(18,8,40,.35)"], [.5, "rgba(18,8,40,.12)"], [1, "rgba(18,8,40,.6)"]], 0, 0, 0, H); g.fillRect(-60, -60, W + 120, H + 120);
  }
  const SIGNS = [["最強", "#ff2fa0"], ["アニメ", "#2fd8ff"], ["クイズ", "#ffe14d"], ["夜", "#9b5cff"], ["夢", "#ff5a4a"], ["王者", "#38ffb0"]];
  function neon(t) {
    all(fade([[0, "#05030f"], [.5, "#1b0b3d"], [.68, "#4a1466"], [.7, "#0c0720"], [1, "#04020c"]], 0, 0, 0, H));
    g.drawImage(layer("city", W + 120, H + 120, c => { const r = seeded(31); for (let k = 0; k < 3; k++) for (let x = -40; x < W + 160; ) { const w = 70 + r() * 120, h = 300 + r() * (820 - k * 170), y = 1390 - h; c.fillStyle = ["#150a30", "#100726", "#0a041a"][k]; c.fillRect(x, y, w, h); for (let j = 0; j < h / 42; j++) for (let i = 0; i < w / 30 - 1; i++) if (r() < .2) { c.fillStyle = `rgba(${r() < .5 ? "255,205,120" : "120,215,255"},${.25 + r() * .5})`; c.fillRect(x + 12 + i * 30, y + 16 + j * 42, 12, 18); } x += w + r() * 16; } }), -60, -60);
    SIGNS.forEach(([s, color], i) => { const left = i % 2 === 0, x = left ? 62 : W - 62, y = 330 + Math.floor(i / 2) * 420 + (left ? 0 : 130), on = Math.sin(t * 9 + i * 5) > -.93 ? 1 : .25; g.save(); g.globalAlpha = on; g.shadowColor = color; g.shadowBlur = 34; g.strokeStyle = color; g.lineWidth = 6; const h = s.length * 92 + 30; box(x - 52, y - h / 2, 104, h, 16, "rgba(6,3,18,.85)", color, 6); [...s].forEach((l, j) => words(l, x, y - h / 2 + 82 + j * 92, 78, { font: BIG, fill: "#fff", glow: color, blur: 24 })); g.restore(); });
    g.save(); g.globalCompositeOperation = "lighter"; SIGNS.forEach(([, color], i) => { const x = i % 2 ? W - 62 - i * 26 : 62 + i * 30, w = 70 + Math.sin(t * 3 + i) * 10; g.fillStyle = fade([[0, color + "77"], [1, color + "00"]], 0, 1350, 0, 1850); for (let k = 0; k < 9; k++) g.fillRect(x - w / 2 + Math.sin(t * 4 + k + i) * 14, 1360 + k * 54, w, 30); });
    const q = seeded(Math.floor(t * 20)); g.strokeStyle = "rgba(190,225,255,.25)"; g.lineWidth = 3; for (let i = 0; i < 70; i++) { const x = q() * (W + 200), y = q() * H; g.beginPath(); g.moveTo(x, y); g.lineTo(x - 16, y + 70); g.stroke(); } g.restore();
    g.fillStyle = "rgba(5,3,15,.3)"; g.fillRect(-60, -60, W + 120, H + 120);
  }
  function paper(t, u) {
    all(u >= 0 ? "#ffdf3b" : "#f6f1e4"); g.save(); g.globalAlpha = u >= 0 ? .9 : .28; g.drawImage(dots(INK), -60, -60); g.restore(); speed(t, { color: "#e5121d", plain: INK, many: 120, near: 600, power: .8 });
    g.save(); g.strokeStyle = INK; g.lineWidth = 16; g.strokeRect(34, 34, W - 68, H - 68); g.restore();
  }
  function ocean(t) {
    all(fade([[0, "#07173f"], [.3, "#1c5aa8"], [.55, "#6fc4dc"], [.62, "#ffe2a8"], [.63, "#0f4c86"], [1, "#041a3a"]], 0, 0, 0, H));
    g.save(); g.shadowColor = "rgba(255,90,60,.8)"; g.shadowBlur = 80; g.fillStyle = "#ff5a3d"; g.beginPath(); g.arc(W / 2, 900, 230, 0, TAU); g.fill(); g.restore();
    const q = seeded(19); for (let i = 0; i < 7; i++) { const x = (q() * (W + 500) + t * (14 + q() * 22)) % (W + 500) - 250, y = 170 + q() * 560, z = 60 + q() * 80; g.save(); g.beginPath(); g.rect(x - 3 * z, y - 2 * z, 6 * z, 2.3 * z); g.clip(); g.fillStyle = "#fff"; for (const [a, b, c] of [[0, 0, 1], [-.8, .22, .7], [.85, .2, .74], [1.5, .34, .46], [-1.4, .34, .4]]) { g.beginPath(); g.arc(x + a * z, y + b * z, c * z * .62, 0, TAU); g.fill(); } g.restore(); }
    ["#2f97cf", "#1f78b8", "#155a9a", "#0d4079", "#082c58"].forEach((color, k) => { const y0 = 1130 + k * 150, v = (k % 2 ? -1 : 1) * (60 + k * 24), n = 210 + k * 34, up = 38 + k * 12, wave = x => { const p = (((x + t * v) % n) + n) % n / n; return y0 - up * (p < .72 ? Math.sin(p / .72 * Math.PI / 2) ** 2 : Math.cos((p - .72) / .28 * Math.PI / 2) ** 2) + Math.sin(t * 1.4 + k) * 9; };
      if (k === 1) put(() => { g.fillStyle = "#2b130b"; path([-120, 0], [120, 0], [82, 58], [-84, 58]); g.fill(); g.fillRect(-7, -190, 14, 200); g.fillStyle = "#fff4dc"; path([12, -180], [104, -54], [12, -40]); g.fill(); path([-12, -164], [-88, -50], [-12, -40]); g.fill(); g.fillStyle = "#e5121d"; path([0, -236], [52, -218], [0, -198]); g.fill(); }, W / 2 + Math.sin(t * .5) * 130, y0 - 62 + Math.sin(t * 1.7) * 14, { r: Math.sin(t * 1.7 + .8) * .06 });
      g.fillStyle = color; g.beginPath(); g.moveTo(-60, H + 60); for (let x = -60; x <= W + 60; x += 12) g.lineTo(x, wave(x)); g.lineTo(W + 60, H + 60); g.fill(); g.strokeStyle = "rgba(255,255,255,.85)"; g.lineWidth = 9 - k; g.beginPath(); for (let x = -60; x <= W + 60; x += 12) g[x > -60 ? "lineTo" : "moveTo"](x, wave(x)); g.stroke(); });
    g.fillStyle = "rgba(4,18,46,.2)"; g.fillRect(-60, -60, W + 120, H + 120);
  }
  function torii(t) {
    all(fade([[0, "#2a0716"], [.3, "#8f1c25"], [.55, "#f0632c"], [.72, "#ffb648"], [1, "#4a0f1c"]], 0, 0, 0, H));
    g.save(); g.shadowColor = "rgba(255,230,150,.9)"; g.shadowBlur = 110; g.fillStyle = "#ffe9a3"; g.beginPath(); g.arc(W / 2, 1000, 340, 0, TAU); g.fill(); g.restore();
    [["#a3262a", 1230, 120, 3.1], ["#6d1522", 1330, 100, 4.3], ["#390a17", 1450, 80, 5.7]].forEach(([c, y, up, f], k) => { g.fillStyle = c; g.beginPath(); g.moveTo(-60, H + 60); for (let x = -60; x <= W + 60; x += 20) g.lineTo(x, y - up * Math.abs(Math.sin(x / W * f + k * 1.7)) - 20 * Math.sin(x / 70 + k)); g.lineTo(W + 60, H + 60); g.fill(); });
    g.fillStyle = "#19040c"; g.beginPath(); g.moveTo(90, 700); g.quadraticCurveTo(540, 770, 990, 700); g.lineTo(1010, 640); g.quadraticCurveTo(540, 720, 70, 640); g.fill(); g.fillRect(170, 836, 740, 46); g.fillRect(505, 740, 70, 110); for (const s of [-1, 1]) { path([W / 2 + s * 292 - 34, 730], [W / 2 + s * 292 + 34, 730], [W / 2 + s * 330 + 42, H + 60], [W / 2 + s * 330 - 42, H + 60]); g.fill(); }
    g.save(); g.strokeStyle = "#19040c"; g.lineWidth = 7; g.lineCap = "round"; for (let i = 0; i < 6; i++) { const x = (i * 210 + t * (26 + i * 5)) % (W + 200) - 100, y = 470 + (i * 97) % 190, k = Math.sin(t * 9 + i * 2) * 13; g.beginPath(); g.moveTo(x - 27, y - k); g.quadraticCurveTo(x - 12, y - 14, x, y); g.quadraticCurveTo(x + 12, y - 14, x + 27, y - k); g.stroke(); } g.restore();
    g.save(); g.globalCompositeOperation = "lighter"; const q = seeded(44); for (let i = 0; i < 70; i++) { const y = (q() * H - t * (70 + q() * 160) + 9 * H) % H, x = q() * W + Math.sin(t * 2 + i) * 30, z = 2 + q() * 6; g.fillStyle = `rgba(255,${150 + q() * 80},70,${.35 + q() * .6})`; g.beginPath(); g.arc(x, y, z, 0, TAU); g.fill(); } g.restore();
    g.fillStyle = "rgba(30,4,14,.36)"; g.fillRect(-60, -60, W + 120, H + 120);
  }

  function spikes(size, seed, fill, line) { const r = seeded(seed), n = 17; g.beginPath(); for (let i = 0; i < n * 2; i++) { const a = i / (n * 2) * TAU, d = size * (i % 2 ? .385 + r() * .03 : .5 + r() * .09); g[i ? "lineTo" : "moveTo"](Math.cos(a) * d, Math.sin(a) * d); } g.closePath(); g.fillStyle = fill; g.fill(); if (line) { g.lineJoin = "miter"; g.strokeStyle = line; g.lineWidth = 12; g.stroke(); } }
  const slant = (w, h, fill, line, lw = 6, x = 0, y = 0, k = -.14) => { g.save(); g.transform(1, 0, k, 1, 0, 0); g.fillStyle = fill; g.fillRect(x - w / 2, y - h / 2, w, h); if (line) { g.strokeStyle = line; g.lineWidth = lw; g.strokeRect(x - w / 2, y - h / 2, w, h); } g.restore(); };
  function label(text, x, y, size, { back: under = INK, ink = "#fff", line, font = FUN, k = 1, r = 0, pad = 46, max = 860 } = {}) { const w = Math.min(max, wide(text, size, font)) + pad * 2; put(() => { slant(w, size * 1.3, under, line, 8, 0, 0, -.18); words(text, 0, size * .36, size, { font, fill: ink, max }); }, x, y, { s: k, r }); return w; }
  const gold = (y0, y1) => fade([[0, look.title[0]], [1, look.title[1]]], 0, y0, 0, y1);

  const S = { id: "anime", font: FUN, ink: INK, title: look.light ? "#fff" : look.title[1], letters: ["#2f8bff", "#ff9d1c", "#e0407f", "#1fb877"], yes: "#38e07b", no: "#ff3b4a", low: 1530, spikes, label, slant, INK, BIG, FUN,
    scene: look.draw, sound: { open: "gong", cut: "slash", show: "slam", last: "slam" }, levels: { 1: ["TOP 5"], 3: ["EASY", "MEDIUM", "TRUE FANS"], 4: ["EASY", "MEDIUM", "HARD", "TRUE FANS"], 5: ["ROOKIE", "EASY", "MEDIUM", "HARD", "TRUE FANS"] } };
  const TONES = { 1: ["#ffc531"], 3: ["#38e07b", "#ffc531", "#ff4b4b"], 4: ["#38e07b", "#ffc531", "#ff8a3d", "#ff4b4b"], 5: ["#6fd3ff", "#38e07b", "#ffc531", "#ff8a3d", "#ff4b4b"] };
  S.tone = (n, of) => (TONES[of] || TONES[5])[n]; S.level = (n, of) => (S.levels[of] || S.levels[5])[n];
  S.back = (t, u, tone, q) => { look.draw(t, u, q?.color, q?.deep); if (u >= 0 && !look.own && !look.light) { g.save(); g.globalAlpha = .5 * clamp(u * 6); all(ball([[0, tone + "cc"], [.6, tone + "33"], [1, tone + "00"]], W / 2, 900, 1100)); g.restore(); speed(t, { color: tone, many: 110, near: 460, power: .75 }); } };
  S.say = (text, x, y, o) => lines(text, x, y, { font: FUN, fill: PEN, ...o });
  S.badge = (n, of, t) => {
    const tone = S.tone(n, of), k = back(seg(t, 0, .28)); if (of === 1) return void label(show.badge || "TOP 5", W / 2, 268, 92, { back: tone, ink: INK, line: INK, k, r: -.025 });
    const level = S.level(n, of), w = wide(`LEVEL ${n + 1}`, 92, FUN), v = wide(level, 92, FUN), sum = w + v + 150;
    put(() => { g.save(); g.transform(1, 0, -.18, 1, 0, 0); g.fillStyle = "#fff"; g.fillRect(-sum / 2, -62, w + 75, 124); g.fillStyle = tone; g.fillRect(-sum / 2 + w + 75, -62, v + 75, 124); g.strokeStyle = INK; g.lineWidth = 9; g.strokeRect(-sum / 2, -62, sum, 124); g.restore(); words(`LEVEL ${n + 1}`, -sum / 2 + 38, 34, 92, { font: FUN, fill: INK, align: "left" }); words(level, sum / 2 - 38, 34, 92, { font: FUN, fill: INK, align: "right" }); }, W / 2, 268, { s: k, r: -.025 }); };
  S.ask = (text, y, high, t, o = {}) => put(() => lines(text, 0, 0, { size: 118, font: FUN, max: 890, high, most: 3, step: 1.06, line: INK, lw: 24, ...o }), W / 2, y, { s: back(seg(t, .12, .4), 1.2), r: -.015 });
  S.card = (x, y, w, h, { tone = "#fff", on = 0, a = 1, s = 1, r = 0, hot = 0, edge = false } = {}, draw) => put(() => {
    slant(w, h, on > 0 ? "#fff" : edge ? tone : "rgba(0,0,0,.45)", null, 0, 12, 13); slant(w, h, on > 0 ? S.yes : PANEL, on > 0 ? "#fff" : on < 0 ? "rgba(140,140,150,.6)" : EDGE, on > 0 ? 9 : 6);
    if (draw) draw(w, h, on > 0 ? INK : PEN); if (hot > 0) { g.save(); g.globalAlpha *= hot * .7; slant(w, h, "#fff"); g.restore(); } }, x, y, { a, s, r });
  S.chip = (text, x, y, size, tone) => put(() => { slant(size, size, tone, INK, 5); words(text, 0, size * .29, size * .8, { font: FUN, fill: "#fff", line: INK, lw: size * .1 }); }, x, y);
  S.pic = (what, x, y, size, o = {}) => { const name = String(what).split(":").pop(); g.save(); g.shadowColor = "rgba(0,0,0,.38)"; g.shadowBlur = 16; g.shadowOffsetY = 12; pic(name, x, y, size, o); g.restore(); };
  /** A drawing on a white burst. */
  S.star = (what, x, y, size, t, i, o = {}) => put(() => { put(() => spikes(size, 31 + i, "#fff", INK), 0, 0, { r: Math.floor(t * 8) % 2 * .015 }); pic(String(what).split(":").pop(), 0, 0, size * .52, { r: Math.sin(t * 5 + i) * .07 }); }, x, y, o);
  S.timer = (t, from, to) => { if (t < from - .1 || t >= to) return; const left = to - t, d = Math.min(3, Math.ceil(left)), f = d - left, hot = d === 1 ? "#ff4b4b" : d === 2 ? "#ffc531" : "#38e07b", k = back(seg(t, from - .1, from + .15));
    put(() => { g.save(); g.transform(1, 0, -.5, 1, 0, 0); g.fillStyle = INK; g.fillRect(-396, -32, 792, 64); g.strokeStyle = "#fff"; g.lineWidth = 6; g.strokeRect(-396, -32, 792, 64); g.fillStyle = hot; g.fillRect(-386, -22, 772 * clamp(left / (to - from)), 44); g.restore(); }, W / 2, S.low, { s: k });
    put(() => { spikes(250, 71 + d, hot, INK); words(String(d), 0, 46, 130, { font: BIG, fill: "#fff", line: INK, lw: 20 }); }, W / 2, S.low, { s: k * (1 + .3 * (1 - out3(clamp(f * 4)))) }); };
  S.party = (u, seed) => { const r = seeded(300 + seed); g.save(); for (let i = 0; i < 70; i++) { const px = r() * W, v = 300 + r() * 900, py = H + 60 - ((u * v + r() * H) % (H + 200)), z = 5 + r() * 15; g.globalAlpha = .9 * clamp(u * 6); g.fillStyle = r() < .5 ? "#fff" : look.own || look.light ? INK : S.title; g.save(); g.translate(px + Math.sin(u * 4 + i) * 30, py); g.rotate(i + u * 3); g.fillRect(-z / 2, -z / 2, z, z); g.restore(); } g.restore(); };
  S.name = (text, y, high, k, tone, u = 0) => { const x = 1 + 1.7 * (1 - out3(k)), f = fit(text, { size: 300, font: BIG, max: 850, high, most: 2, step: 1.13 }), z = f.size, at = i => (i - f.lines.length + 1) * f.step, thick = Math.min(1, z / 190);
    put(() => { f.lines.forEach((s, i) => words(s, 12, at(i) + 16, z, { font: BIG, fill: INK, line: INK, lw: 62 * thick, max: 1e9 })); f.lines.forEach((s, i) => words(s, 0, at(i), z, { font: BIG, fill: fade([[0, "#fff"], [.45, "#fff"], [1, tone]], 0, at(i) - z * .78, 0, at(i) + z * .06), line: INK, lw: 44 * thick, max: 1e9 })); }, W / 2, y, { s: x * (1 + .02 * Math.sin(u * 9)), a: k, r: -.05, skew: -.1 }); };
  S.tag = (text, y, k, tone, picture) => { if (k <= 0) return; const f = fit(text, { size: 72, font: FUN, max: 740, most: 2, high: 136, step: 1.06 }), w = f.wide + (picture ? 190 : 110), h = f.high + 40; put(() => { slant(w, h, tone, null, 0, 10, 11); slant(w, h, INK, "#fff", 7); if (picture) S.pic(picture, -w / 2 + 70, 0, 76); lines(text, picture ? 44 : 0, 0, { size: 72, font: FUN, max: 740, most: 2, high: 136, step: 1.06 }); }, W / 2, y, { s: k, r: -.02 }); };
  S.seal = (x, y, k) => { if (k > 0) put(() => { g.beginPath(); g.arc(0, 0, 132, 0, TAU); g.fillStyle = "#e5121d"; g.fill(); g.lineWidth = 9; g.strokeStyle = "#fff"; g.stroke(); g.beginPath(); g.arc(0, 0, 114, 0, TAU); g.lineWidth = 4; g.stroke(); words("正解!", 0, 32, 92, { font: BIG, max: 200 }); }, x, y, { s: lerp(2.6, .9, out3(k)), a: k, r: .2 }); };
  S.stamp = (yes, x, y, k) => put(() => { const c = yes ? "#12a86b" : "#e5121d", s = yes ? "TRUE!" : "FALSE!", w = wide(s, 220, FUN) + 90; slant(w, 250, "rgba(255,255,255,.94)", c, 18); words(s, 0, 80, 220, { font: FUN, fill: c }); }, x, y, { s: lerp(2.8, 1, out3(k)), a: k, r: -.13 });
  S.crown = (x, y, size, k) => pic("crown", x, y, size, { s: k, r: -.12 });

  S.tagline = (text, x, y, tone) => put(() => { const w = wide(text, 62, FUN) + 46; slant(w, 78, tone, INK, 5); words(text, 0, 22, 62, { font: FUN, line: INK, lw: 8 }); }, x - 24, y);
  /** The answer, in letters as large as the page. */
  S.reveal = (q, u, n, tone) => {
    const color = q.color || tone, few = q.clues && typeof q.clues[0] === "string" ? q.clues : q.pics || [], from = GAMES.emoji.spot;
    few.forEach((c, i) => { const m = show.game === "emoji" ? out3(seg(u, .05, .4)) : 1, x = W / 2 + (i - (few.length - 1) / 2) * 280, name = String(c).split(":").pop(); put(() => spikes(300, 31 + i, "#fff", INK), x, 520, { s: back(seg(u, .2, .45)) }); pic(name, lerp(from[i][0], x, m), lerp(from[i][1], 520, m), lerp(280, 168, m), { r: Math.sin(u * 5 + i) * .07, a: show.game === "emoji" ? 1 : seg(u, .25, .4) }); });
    S.name(q.name, 1010, 320, seg(u, .1, .34), color, u); if (q.from) label(q.from, 432, 1196, 116, { back: INK, line: "#fff", k: back(seg(u, .42, .68)), r: -.05, max: 560 });
    if (u < .5) for (let i = 0; i < 3; i++) { const a = seg(u, i * .06, i * .06 + .12), b = 1 - seg(u, .22 + i * .06, .48); if (a > 0 && b > 0) put(() => { g.fillStyle = "#fff"; g.shadowColor = color; g.shadowBlur = 50; path([-1000, 0], [-1000 + 2000 * a, -34 * b], [-1000 + 2000 * a, 34 * b]); g.fill(); }, W / 2, 760 + i * 190, { r: -.42 }); }
    S.party(u, n); if (q.fact) S.tag(q.fact, 1400, back(seg(u, .6, .85)), color); S.seal(q.from ? 912 : W / 2, 1184, seg(u, .7, .86));
  };

  S.hook = t => {
    look.draw(t, -1); const s = 1 + .07 * (1 - out3(seg(t, 0, .22))), beat = 1 + .025 * Math.max(0, Math.cos(t * TAU * 2)) ** 6, [a, b, c] = show.hook;
    const f = fit(b, { size: 300, font: BIG, max: 830, most: 2, high: 460, step: 1.02 }), y0 = 40 + f.size * .76, end = y0 + (f.lines.length - 1) * f.step + (/[QJ]/.test(b) ? 180 : 160), two = f.lines.length > 1, top = two ? 390 : 500;
    put(() => { words(a, 0, 0, 200, { font: FUN, line: INK, lw: 30, max: 860 }); f.lines.forEach((x, i) => { const y = y0 + i * f.step; words(x, 0, y, f.size, { font: BIG, fill: gold(y - f.size * .76, y), line: INK, lw: 40, max: 1e9, glow: look.glow, blur: 50 }); }); words(c, 0, end, 138, { font: FUN, line: INK, lw: 24, max: 820 }); }, W / 2, top, { s: s * beat, r: -.03 });
    const z = Math.min(350, (1420 - (top + end + 24)) * 1.02); (show.pics || []).forEach((p, i, l) => S.star(p, W / 2 + (i - (l.length - 1) / 2) * z * .915, lerp(1410 - z / 2, 1180, two ? 0 : 1) + Math.sin(t * TAU + i * 1.2) * 12, z, t, i));
    label(show.dare, W / 2, 1470, 84, { back: look.dare, line: look.light ? INK : null, k: back(seg(t, .5, .8)), r: -.03, max: 760 });
  };
  S.last = t => {
    look.draw(t, -1); const rows = show.ranks;
    put(() => { words(show.end?.[0] || "WHAT'S", 0, 0, 150, { font: FUN, line: INK, lw: 24, max: 860 }); words(show.end?.[1] || "YOUR RANK?", 0, 170, 160, { font: BIG, fill: gold(30, 170), line: INK, lw: 32, max: 860 }); }, W / 2, 420, { s: back(seg(t, 0, .3)), r: -.03 });
    rows.forEach(([score, name], i) => { const k = seg(t, .45 + i * .25, .72 + i * .25), color = ["#a9b3c1", "#38e07b", "#ffc531", "#ff4b4b"][i]; if (k > 0) put(() => { const up = i === 3 ? 1 + .03 * Math.max(0, Math.sin(t * TAU)) : 1; g.scale(up, up); slant(800, 140, color, null, 0, 12, 12); slant(800, 140, INK, "#fff", 6); const z = words(score, -352, 38, 108, { font: FUN, align: "left", fill: color, max: 230 }); words(name, 352, 36, 96, { font: FUN, align: "right", max: 664 - z }); if (i === 3) pic("crown", 384, -92, 112, { r: .28 }); }, W / 2 + (i % 2 ? 1 : -1) * 900 * (1 - out3(k)), 742 + i * 172); });
    put(() => { const say = show.call || "COMMENT IT", w = Math.min(640, wide(say, 124, FUN)); words(say, -60, 40, 124, { font: FUN, line: INK, lw: 22, max: 640 }); pic("point", w / 2 + 30, 4 + Math.sin(t * TAU * 2) * 13, 118); }, W / 2, 1470, { s: back(seg(t, 1.6, 1.9)) });
  };
  S.wipe = (t, at) => { const k = seg(t, at - .2, at + .24); if (k <= 0 || k >= 1) return; g.save(); g.transform(1, 0, -.4, 1, 0, 0); const x = lerp(-W * 2, W * 2.4, k); g.fillStyle = "#fff"; g.fillRect(x - 60, -60, W + 120, H + 120); g.fillStyle = INK; g.fillRect(x, -60, W, H + 120); g.restore(); };
  return S;
};
