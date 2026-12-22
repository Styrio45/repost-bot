// "Guess the hero with 3 emojis": the look of a manga page, with nothing taken from a manga.
const LEVELS = [["EASY", "#38e07b"], ["MEDIUM", "#ffc531"], ["TRUE FANS", "#ff4b4b"]];
const T0 = 2, ROUND = 8, ASK = 3, SHOW = 6, END = 4, DROP = [.5, 1, 1.5], HINT = 4.5, SPOT = [[286, 762], [794, 762], [540, 1140]];
const BIG = "Dela Gothic One", FUN = "Bangers", INK = "#07060b";

function speed(t, { color = "#fff", many = 96, near = 560, power = .3, cx = W / 2, cy = 900 } = {}) {   // twelve drawings a second, like the real thing
  const r = seeded(1 + Math.floor(t * 12) * 77); g.save(); g.translate(cx, cy);
  for (let i = 0; i < many; i++) { const a = (i + r()) / many * TAU, d = near + r() * 330, w = .004 + r() * .016; g.globalAlpha = power * (.35 + r() * .65); g.fillStyle = r() < .3 ? color : "#fff"; g.beginPath(); g.moveTo(Math.cos(a) * d, Math.sin(a) * d); g.lineTo(Math.cos(a - w) * 1500, Math.sin(a - w) * 1500); g.lineTo(Math.cos(a + w) * 1500, Math.sin(a + w) * 1500); g.fill(); }
  g.restore();
}
const dots = color => layer("dots" + color, W + 120, H + 120, c => { c.fillStyle = color; for (let y = 0, k = 0; y < H + 120; y += 23, k++) for (let x = k % 2 * 13; x < W + 120; x += 26) { const e = Math.max(clamp((y - 1180) / 760), clamp((430 - y) / 520)) + .18 * clamp(Math.abs(x - 600) / 600 - .55); if (e > .02) { c.beginPath(); c.arc(x, y, 14 * Math.sqrt(e), 0, TAU); c.fill(); } } });
function night(t, color, deep) { g.fillStyle = ball([[0, deep], [.75, "#0a0812"], [1, "#040308"]], W / 2, 900, 1250); g.fillRect(-60, -60, W + 120, H + 120); g.save(); g.globalAlpha = .5; g.drawImage(dots(color), -60, -60 + Math.sin(t * 1.4) * 14); g.restore(); speed(t, { color }); }
function blaze(t, color, deep) { g.fillStyle = ball([[0, "#fff"], [.22, color], [1, deep]], W / 2, 930, 1300); g.fillRect(-60, -60, W + 120, H + 120); g.save(); g.globalAlpha = .55; g.drawImage(dots(INK), -60, -60); g.restore(); speed(t, { color: INK, many: 130, near: 430, power: .85, cy: 930 }); }

function spikes(size, seed, fill, line) { const r = seeded(seed), n = 17; g.beginPath(); for (let i = 0; i < n * 2; i++) { const a = i / (n * 2) * TAU, d = size * (i % 2 ? .385 + r() * .03 : .5 + r() * .09); g[i ? "lineTo" : "moveTo"](Math.cos(a) * d, Math.sin(a) * d); } g.closePath(); g.fillStyle = fill; g.fill(); if (line) { g.lineJoin = "miter"; g.strokeStyle = line; g.lineWidth = 12; g.stroke(); } }
/** A drawing on a white burst, that crashes on the page. */
function clue(name, x, y, k, t, i, color) {
  if (k <= 0) return; const down = in3(clamp(k / .45)), s = k < .45 ? lerp(3.4, .92, down) : lerp(.92, 1, spring((k - .45) / .55)), tilt = [-.09, .08, -.03][i];
  put(() => { put(() => spikes(520, 11 + i * 5, color), 13, 17, { a: k < .45 ? 0 : 1 }); put(() => spikes(520, 11 + i * 5, "#fff", INK), 0, 0, { r: Math.floor(t * 8) % 2 * .012, a: k < .45 ? .0 : 1 }); g.save(); g.shadowColor = "rgba(0,0,0,.38)"; g.shadowBlur = 16; g.shadowOffsetY = 12; pic(name, 0, 0, 280, { r: tilt + Math.sin(t * 2.4 + i * 2) * .04 }); g.restore(); }, x, y, { s, a: clamp(k * 6) });
}
function label(text, x, y, size, { back = INK, ink = "#fff", line, font = FUN, k = 1, r = 0, pad = 46, max = 860 } = {}) { const w = Math.min(max, wide(text, size, font)) + pad * 2, h = size * 1.3; put(() => { g.save(); g.transform(1, 0, -.18, 1, 0, 0); g.fillStyle = back; g.fillRect(-w / 2, -h / 2, w, h); if (line) { g.strokeStyle = line; g.lineWidth = 8; g.strokeRect(-w / 2, -h / 2, w, h); } g.restore(); words(text, 0, size * .36, size, { font, fill: ink, max }); }, x, y, { s: k, r }); return w; }

function hook(t) {
  const q = quiz[0]; night(t, "#ff3b30", "#3a0a10"); const s = 1 + .07 * (1 - out3(seg(t, 0, .22))), beat = 1 + .025 * Math.max(0, Math.cos(t * TAU * 2)) ** 6;
  put(() => { words("GUESS THE", 0, 0, 200, { font: FUN, line: INK, lw: 30, max: 860 }); words("HERO", 0, 268, 300, { font: BIG, fill: fade([[0, "#fff36b"], [1, "#ff9d1c"]], 0, 40, 0, 270), line: INK, lw: 40, max: 810, glow: "rgba(255,80,40,.8)", blur: 50 }); words("WITH 3 EMOJIS", 0, 425, 138, { font: FUN, line: INK, lw: 24, max: 820 }); }, W / 2, 500, { s: s * beat, r: -.03 });
  q.clues.forEach((c, i) => put(() => { put(() => spikes(350, 31 + i, "#fff", INK), 0, 0, { r: Math.floor(t * 8) % 2 * .015 }); pic(c, 0, 0, 178, { r: Math.sin(t * 5 + i) * .08 }); }, 220 + i * 320, 1180 + Math.sin(t * TAU + i * 1.2) * 12, { s: 1 }));
  label("ONLY TRUE FANS GET LEVEL 3", W / 2, 1470, 84, { back: "#ff3b30", k: back(seg(t, .5, .8)), r: -.03, max: 760 });
}

function round(q, n, t) {
  const [level, tone] = LEVELS[n], shown = t >= SHOW, u = t - SHOW; (shown ? blaze : night)(t + n * 10, q.color, q.deep);
  if (!shown) put(() => words("だれ？", 0, 0, 420, { font: BIG, fill: "rgba(255,255,255,.055)", max: 1300 }), W / 2, 1010, { r: -.12 });
  const k = back(seg(t, 0, .28)), w = wide(`LEVEL ${n + 1}`, 92, FUN), v = wide(level, 92, FUN), sum = w + v + 150;
  put(() => { g.save(); g.transform(1, 0, -.18, 1, 0, 0); g.fillStyle = "#fff"; g.fillRect(-sum / 2, -62, w + 75, 124); g.fillStyle = tone; g.fillRect(-sum / 2 + w + 75, -62, v + 75, 124); g.strokeStyle = INK; g.lineWidth = 9; g.strokeRect(-sum / 2, -62, sum, 124); g.restore(); words(`LEVEL ${n + 1}`, -sum / 2 + 38, 34, 92, { font: FUN, fill: INK, align: "left" }); words(level, sum / 2 - 38, 34, 92, { font: FUN, fill: INK, align: "right" }); }, W / 2, 268, { s: k, r: -.025 });
  if (!shown) {
    q.clues.forEach((c, i) => { const at = DROP[i] - .16; clue(c, ...SPOT[i], seg(t, at, at + .36), t, i, q.color); });
    const h = seg(t, HINT, HINT + .24); put(() => words("WHO AM I?", 0, 0, 138, { font: FUN, line: INK, lw: 26, max: 800 }), W / 2 - out3(h) * 1000, 466, { a: seg(t, .15, .35), r: -.02 }); if (h > 0) label(`HINT: ${q.from}`, W / 2 + (1 - out3(h)) * 1000, 424, 88, { back: q.color, ink: "#fff", line: INK, r: -.02, max: 760 });
    if (t >= ASK - .1) { const left = SHOW - t, d = Math.min(3, Math.ceil(left)), f = d - left, hot = d === 1 ? "#ff4b4b" : d === 2 ? "#ffc531" : "#38e07b", p = back(seg(t, ASK - .1, ASK + .15));
      put(() => { g.save(); g.transform(1, 0, -.5, 1, 0, 0); g.fillStyle = INK; g.fillRect(-396, -32, 792, 64); g.strokeStyle = "#fff"; g.lineWidth = 6; g.strokeRect(-396, -32, 792, 64); g.fillStyle = hot; g.fillRect(-386, -22, 772 * clamp(left / 3), 44); g.restore(); }, W / 2, 1530, { s: p });
      put(() => { spikes(250, 71 + d, hot, INK); words(String(d), 0, 46, 130, { font: BIG, fill: "#fff", line: INK, lw: 20 }); }, W / 2, 1530, { s: p * (1 + .3 * (1 - out3(clamp(f * 4)))) }); }
    return;
  }
  const r = seeded(300 + n); q.clues.forEach((c, i) => { const m = out3(seg(u, .05, .4)); put(() => spikes(300, 31 + i, "#fff", INK), 260 + i * 280, 520, { s: back(seg(u, .2, .45)) }); pic(c, lerp(SPOT[i][0], 260 + i * 280, m), lerp(SPOT[i][1], 520, m), lerp(280, 168, m), { r: Math.sin(u * 5 + i) * .07 }); });
  const m = seg(u, .1, .34), x = 1 + 1.7 * (1 - out3(m)); put(() => { words(q.name, 12, 16, 400, { font: BIG, fill: INK, line: INK, lw: 62, max: 850 }); words(q.name, 0, 0, 400, { font: BIG, fill: fade([[0, "#fff"], [.5, "#fff"], [1, q.color]], 0, -260, 0, 30), line: INK, lw: 44, max: 850 }); }, W / 2, 1010, { s: x * (1 + .02 * Math.sin(u * 9)), a: m, r: -.05, skew: -.1 });
  label(q.from, W / 2, 1200, 116, { back: INK, line: "#fff", k: back(seg(u, .42, .68)), r: -.05, max: 720 });
  const st = seg(u, .7, .86); if (st > 0) put(() => { g.beginPath(); g.arc(0, 0, 132, 0, TAU); g.fillStyle = "#e5121d"; g.fill(); g.lineWidth = 9; g.strokeStyle = "#fff"; g.stroke(); g.beginPath(); g.arc(0, 0, 114, 0, TAU); g.lineWidth = 4; g.stroke(); words("正解!", 0, 32, 92, { font: BIG, max: 200 }); }, 800, 1392, { s: lerp(2.6, 1, out3(st)), a: st, r: .2 });
  if (u < .5) for (let i = 0; i < 3; i++) { const a = seg(u, i * .06, i * .06 + .12), b = 1 - seg(u, .22 + i * .06, .48); if (a > 0 && b > 0) put(() => { g.fillStyle = "#fff"; g.shadowColor = q.color; g.shadowBlur = 50; g.beginPath(); g.moveTo(-1000, 0); g.lineTo(-1000 + 2000 * a, -34 * b); g.lineTo(-1000 + 2000 * a, 34 * b); g.fill(); }, W / 2, 760 + i * 190, { r: -.42 }); }
  g.save(); for (let i = 0; i < 70; i++) { const px = r() * W, sp = 300 + r() * 900, py = H + 60 - ((u * sp + r() * H) % (H + 200)), z = 5 + r() * 15; g.globalAlpha = .9; g.fillStyle = r() < .5 ? "#fff" : INK; g.save(); g.translate(px + Math.sin(u * 4 + i) * 30, py); g.rotate(i + u * 3); g.fillRect(-z / 2, -z / 2, z, z); g.restore(); } g.restore();
  flash(t, SHOW, .3);
}

function last(t) {
  night(t, "#ff3b30", "#3a0a10"); const rows = [["0/3", "NPC", "#a9b3c1"], ["1/3", "SIDE CHARACTER", "#38e07b"], ["2/3", "RIVAL", "#ffc531"], ["3/3", "MAIN CHARACTER", "#ff4b4b"]];
  put(() => { words("WHAT'S", 0, 0, 150, { font: FUN, line: INK, lw: 24 }); words("YOUR RANK?", 0, 170, 160, { font: BIG, fill: fade([[0, "#fff36b"], [1, "#ff9d1c"]], 0, 30, 0, 170), line: INK, lw: 32, max: 860 }); }, W / 2, 420, { s: back(seg(t, 0, .3)), r: -.03 });
  rows.forEach(([n, name, color], i) => { const k = seg(t, .45 + i * .25, .72 + i * .25); if (k > 0) put(() => { const up = i === 3 ? 1 + .03 * Math.max(0, Math.sin(t * TAU)) : 1; g.scale(up, up); g.save(); g.transform(1, 0, -.14, 1, 0, 0); g.fillStyle = color; g.fillRect(-388, -58, 800, 140); g.fillStyle = INK; g.fillRect(-400, -70, 800, 140); g.strokeStyle = "#fff"; g.lineWidth = 6; g.strokeRect(-400, -70, 800, 140); g.restore(); words(n, -352, 38, 108, { font: FUN, align: "left", fill: color }); words(name, 356, 36, 96, { font: FUN, align: "right", max: 500 }); if (i === 3) pic("crown", 372, -84, 118, { r: .28 }); }, W / 2 + (i % 2 ? 1 : -1) * 900 * (1 - out3(k)), 742 + i * 172); });
  put(() => { words("COMMENT IT", -60, 40, 124, { font: FUN, line: INK, lw: 22, max: 600 }); pic("point", 262, 4 + Math.sin(t * TAU * 2) * 13, 118); }, W / 2, 1470, { s: back(seg(t, 1.6, 1.9)) });
}

const quiz = window.QUIZ, stop = T0 + ROUND * quiz.length, LEN = stop + END, starts = quiz.map((_, i) => T0 + i * ROUND);
const hits = [[0, .8], ...starts.flatMap(s => [[s, .4], ...DROP.map(d => [s + d, 1.1]), [s + SHOW, 2], [s + SHOW + .8, .8]]), [stop, .7]];
const wipe = (t, at) => { const k = seg(t, at - .2, at + .24); if (k <= 0 || k >= 1) return; g.save(); g.transform(1, 0, -.4, 1, 0, 0); const x = lerp(-W * 2, W * 2.4, k); g.fillStyle = "#fff"; g.fillRect(x - 60, -60, W + 120, H + 120); g.fillStyle = INK; g.fillRect(x, -60, W, H + 120); g.restore(); };
const events = [{ t: 0, k: "gong" }, { t: .5, k: "pop" }, ...starts.flatMap((s, i) => [{ t: s - .2, k: "slash" }, ...DROP.map((d, j) => ({ t: s + d, k: "slam", n: j })), ...[0, 1, 2].map(j => ({ t: s + ASK + j, k: "tick", n: j })), ...[0, 1, 2].map(j => ({ t: s + ASK + j + .5, k: "tock", n: j })), { t: s + HINT, k: "pop" }, { t: s + SHOW - 1.4, k: "riser" }, { t: s + SHOW, k: "answer", n: i }, { t: s + SHOW + .8, k: "stamp" }]), { t: stop - .2, k: "slash" }, ...[0, 1, 2, 3].map(i => ({ t: stop + .45 + i * .25, k: "slam", n: i % 3 })), { t: stop + 1.6, k: "pop" }];
start(window.PICS, { length: LEN, events, marks: { first: T0, round: ROUND, ask: ASK, show: SHOW, rounds: quiz.length }, draw(t) {
  const [dx, dy] = shake(t, hits, 26), n = Math.floor((t - T0) / ROUND); g.translate(dx, dy);
  if (t < T0) hook(t); else if (t < stop) round(quiz[n], n, t - T0 - n * ROUND); else last(t - stop);
  [...starts, stop].forEach(at => wipe(t, at));
} });
