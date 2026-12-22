// "Name the legend from his clubs": no photo, no badge, only shirts we draw ourselves.
const LEVELS = [["EASY", "#38e07b"], ["MEDIUM", "#ffc531"], ["EVIL", "#ff4b4b"]];
const T0 = 2, ROUND = 8, ASK = 3, SHOW = 6, END = 4;   // seconds: hook, one round, start of the countdown, answer, last screen

const KITS = {
  red: { base: "#d7263d", trim: "#fff" }, navyV: { base: "#14213d", trim: "#fff", mark: "vee" }, juve: { base: "#f5f5f5", trim: "#111", mark: "stripes", with: "#141414" },
  white: { base: "#fbfbfd", trim: "#8f7ad1" }, blue: { base: "#1746c7", trim: "#fff" }, psv: { base: "#e4252f", trim: "#fff", mark: "stripes", with: "#fff" },
  barca: { base: "#16387f", trim: "#f2c230", mark: "stripes", with: "#a3123f" }, inter: { base: "#101216", trim: "#fff", mark: "stripes", with: "#1466c8" }, milan: { base: "#c8102e", trim: "#fff", mark: "stripes", with: "#121212" },
  corin: { base: "#fafafa", trim: "#111" }, parma: { base: "#f6c915", trim: "#1c3f94", mark: "hoops", with: "#1c3f94" }, psg: { base: "#12224f", trim: "#fff", mark: "band", with: "#d8213b" },
  france: { base: "#1b3fb5", trim: "#fff", ink: "#fff" }, brazil: { base: "#ffdc1c", trim: "#0b8f47", ink: "#0a7a3d" }, keeper: { base: "#e2b23a", trim: "#1a1a1a", ink: "#161616" },
};
function outline(c) {
  c.beginPath(); c.moveTo(-32, -92); c.quadraticCurveTo(0, -68, 32, -92); c.lineTo(60, -84); c.quadraticCurveTo(86, -72, 106, -38); c.lineTo(74, -12); c.lineTo(59, -28);
  c.lineTo(60, 90); c.quadraticCurveTo(0, 102, -60, 90); c.lineTo(-59, -28); c.lineTo(-74, -12); c.lineTo(-106, -38); c.quadraticCurveTo(-86, -72, -60, -84); c.closePath();
}
/** A shirt about 212 wide, centred: plain, stripes, hoops, a band or a V. */
function shirt(kit, { name, number, ask } = {}) {
  const k = KITS[kit]; g.save(); outline(g); g.save(); g.clip(); g.fillStyle = k.base; g.fillRect(-120, -110, 240, 230); g.fillStyle = k.with || k.trim;
  if (k.mark === "stripes") for (let i = -4; i <= 4; i += 2) g.fillRect(i * 15 - 7.5, -110, 15, 230);
  if (k.mark === "hoops") for (let y = -86; y < 110; y += 52) g.fillRect(-120, y, 240, 26);
  if (k.mark === "band") { g.fillStyle = "#fff"; g.fillRect(-23, -110, 46, 230); g.fillStyle = k.with; g.fillRect(-17, -110, 34, 230); }
  if (k.mark === "vee") { g.strokeStyle = "#fff"; g.lineWidth = 15; g.beginPath(); g.moveTo(-70, -58); g.lineTo(0, 4); g.lineTo(70, -58); g.stroke(); }
  g.fillStyle = k.trim; g.beginPath(); g.moveTo(106, -38); g.lineTo(74, -12); g.lineTo(70, -17); g.lineTo(101, -45); g.fill(); g.beginPath(); g.moveTo(-106, -38); g.lineTo(-74, -12); g.lineTo(-70, -17); g.lineTo(-101, -45); g.fill();
  g.fillStyle = fade([[0, "rgba(0,0,0,.42)"], [.22, "rgba(0,0,0,.08)"], [.42, "rgba(255,255,255,.2)"], [.62, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,.45)"]], -104, 0, 104, 0); g.fillRect(-120, -110, 240, 230);
  g.strokeStyle = "rgba(0,0,0,.16)"; g.lineWidth = 2.4; [[-46, 88, -30, 20, -52, -22], [46, 88, 34, 30, 52, -22], [-14, 96, -6, 70, -16, 48]].forEach(q => { g.beginPath(); g.moveTo(q[0], q[1]); g.quadraticCurveTo(q[2], q[3], q[4], q[5]); g.stroke(); });
  g.restore();
  g.strokeStyle = k.trim; g.lineWidth = 7; g.lineCap = "round"; g.beginPath(); g.moveTo(-32, -91); g.quadraticCurveTo(0, name || number ? -78 : -66, 32, -91); g.stroke();
  outline(g); g.strokeStyle = "rgba(255,255,255,.55)"; g.lineWidth = 1.6; g.stroke();
  if (ask) words("?", 0, 58, 128, { fill: k.ink || "#fff", max: 200 });
  if (name) words(name, 0, -32, 25, { fill: k.ink, max: 104 }); if (number) words(number, 0, 68, 104, { fill: k.ink, max: 110 });
  g.restore();
}

function stadium(t) {
  g.fillStyle = fade([[0, "#02100c"], [.35, "#06281b"], [.62, "#0a3b25"], [1, "#04160e"]], 0, 0, 0, H); g.fillRect(-60, -60, W + 120, H + 120);
  g.drawImage(layer("crowd", W + 120, 700, c => { const r = seeded(7); for (let i = 0; i < 5200; i++) { const y = 80 + r() * 600, d = .35 + y / 900; c.fillStyle = `hsla(${110 + r() * 60},${20 + r() * 40}%,${16 + r() * 26}%,${.35 + r() * .4})`; c.beginPath(); c.arc(r() * (W + 120), y, 3.4 * d + r() * 2, 0, TAU); c.fill(); } const f = c.createLinearGradient(0, 0, 0, 700); f.addColorStop(0, "rgba(2,16,12,1)"); f.addColorStop(.35, "rgba(2,16,12,.25)"); f.addColorStop(1, "rgba(4,24,16,.55)"); c.fillStyle = f; c.fillRect(0, 0, W + 120, 700); }), -60, 380 + Math.sin(t * 5) * 3);
  const r = seeded(21 + Math.floor(t * 9)); g.save(); g.globalCompositeOperation = "lighter"; for (let i = 0; i < 16; i++) { const x = r() * W, y = 470 + r() * 560, s = 10 + r() * 26; g.fillStyle = ball([[0, "rgba(255,255,255,.85)"], [.25, "rgba(200,255,225,.35)"], [1, "rgba(0,0,0,0)"]], x, y, s); g.fillRect(x - s, y - s, 2 * s, 2 * s); } g.restore();
  // the grass goes by under us
  const top = 1090, go = (t * .55) % 1; g.save(); g.beginPath(); g.rect(-60, top, W + 120, H - top + 60); g.clip(); g.fillStyle = "#0f6a37"; g.fillRect(-60, top, W + 120, H);
  for (let i = -1; i < 14; i++) { const y = k => top + (H - top + 80) * (k / 12) ** 2.1; const a = Math.max(0, i + go * 2 - 1), b = Math.max(0, i + go * 2); if (i % 2) { g.fillStyle = "#15803f"; g.fillRect(-60, y(a), W + 120, y(b) - y(a)); } }
  g.strokeStyle = "rgba(255,255,255,.5)"; g.lineWidth = 7; g.beginPath(); g.ellipse(W / 2, 1470, 430, 150, 0, 0, TAU); g.stroke(); g.lineWidth = 5; g.beginPath(); g.moveTo(-60, 1470); g.lineTo(W + 60, 1470); g.stroke();
  g.fillStyle = fade([[0, "rgba(3,24,14,.92)"], [.3, "rgba(3,24,14,.25)"], [1, "rgba(2,14,9,.86)"]], 0, top, 0, H); g.fillRect(-60, top, W + 120, H); g.restore();
  g.save(); g.globalCompositeOperation = "lighter";
  for (const s of [-1, 1]) { const x = W / 2 + s * 455, y = 120; for (let i = 0; i < 3; i++) { const a = s * (.5 + i * .19 + .05 * Math.sin(t * 1.1 + i)); g.save(); g.translate(x, y); g.rotate(a); g.fillStyle = fade([[0, "rgba(205,255,226,.21)"], [1, "rgba(205,255,226,0)"]], 0, 0, 0, 1350); g.beginPath(); g.moveTo(-14, 0); g.lineTo(14, 0); g.lineTo(150, 1350); g.lineTo(-150, 1350); g.fill(); g.restore(); }
    g.fillStyle = ball([[0, "rgba(255,255,255,.95)"], [.12, "rgba(222,255,236,.55)"], [1, "rgba(0,0,0,0)"]], x, y, 330); g.fillRect(x - 330, y - 330, 660, 660); }
  const q = seeded(5); for (let i = 0; i < 46; i++) { const x = (q() * W + t * (12 + q() * 26)) % W, y = (q() * H - t * (22 + q() * 40) + 9 * H) % H; g.fillStyle = `rgba(220,255,235,${.1 + q() * .3})`; g.beginPath(); g.arc(x, y, 1.5 + q() * 3, 0, TAU); g.fill(); } g.restore();
  for (const s of [-1, 1]) for (let i = 0; i < 12; i++) { g.fillStyle = "#fffef4"; g.beginPath(); g.arc(W / 2 + s * 455 + (i % 4 - 1.5) * 44, 78 + Math.floor(i / 4) * 42, 14, 0, TAU); g.fill(); }
}
const football = (x, y, size, r, o = {}) => { g.save(); g.shadowColor = "rgba(0,0,0,.55)"; g.shadowBlur = 40; g.shadowOffsetY = 24; pic("ball", x, y, size, { r, ...o }); g.restore(); };

function hook(t) {
  const s = 1 + .16 * (1 - out3(seg(t, 0, .22))), beat = 1 + .025 * Math.max(0, Math.cos(t * TAU * 2)) ** 6;
  put(() => { words("NAME THE", 0, 0, 215, { line: "#04130c", lw: 26, max: 860 }); words("LEGEND", 0, 262, 300, { fill: "#f8e14b", line: "#04130c", lw: 30, max: 900, glow: "rgba(248,225,75,.55)", blur: 60 }); words("FROM HIS CLUBS", 0, 400, 118, { line: "#04130c", lw: 20, max: 760 }); }, W / 2, 560, { s: s * beat });
  const by = 1268 - Math.abs(Math.sin(t * Math.PI * 2)) * 88; football(W / 2, by, 300, t * 3.2);
  const p = back(seg(t, .5, .8)); put(() => { const w = 700; box(-w / 2, -62, w, 124, 62, "#ff4b4b"); words("THE LAST ONE IS EVIL", -34, 30, 76, { max: 520 }); pic("devil", 292, -4, 92); }, W / 2, 1505, { s: p, r: -.035 });
}

function round(q, n, t) {
  const [level, color] = LEVELS[n], N = q.clubs.length, gap = Math.min(222, 950 / N), h = gap - 20, y0 = 472 + (950 - gap * N) / 2, shown = t >= SHOW;
  const dim = shown ? .3 * (1 - seg(t, SHOW, SHOW + .4)) : 1;
  put(() => { const w = 150 + wide(`LEVEL ${n + 1}  ${level}`, 78, "Anton"); box(-w / 2, -60, w, 120, 60, "rgba(3,16,10,.82)", color, 6); words(`LEVEL ${n + 1}`, -w / 2 + 62, 29, 78, { align: "left" }); words(level, w / 2 - 62, 29, 78, { align: "right", fill: color }); }, W / 2, 300, { s: back(seg(t, 0, .28)) });
  if (!shown) words("WHO PLAYED HERE?", W / 2, 432, 62, { a: seg(t, .2, .4), fill: "rgba(255,255,255,.92)", line: "rgba(3,16,10,.7)", lw: 10 });
  q.clubs.forEach(([club, kit, flag], i) => {
    const at = .5 + i * Math.min(.5, 2.2 / N), k = seg(t, at, at + .26); if (k <= 0) return; const y = y0 + i * gap, s = i % 2 ? 1 : -1;
    put(() => {
      box(-400, 0, 800, h, 30, "rgba(4,18,12,.84)", "rgba(255,255,255,.16)", 3); g.fillStyle = color; g.beginPath(); g.roundRect(-400, 0, 16, h, [30, 0, 0, 30]); g.fill();
      put(() => shirt(kit), -286, h / 2 + 2, { s: h / 215 }); const z = Math.min(108, h * .56); const x0 = -260 + h * .56; words(club, x0, h / 2 + z * .37, z, { align: "left", max: 266 - x0 });
      g.save(); g.shadowColor = "rgba(0,0,0,.5)"; g.shadowBlur = 12; pic(flag, 330, h / 2, Math.min(84, h * .5)); g.restore();
      const hot = 1 - seg(t, at + .1, at + .5); if (hot > 0) { g.globalAlpha *= hot * .55; box(-400, 0, 800, h, 30, "#fff"); }
    }, W / 2 + s * 900 * (1 - out3(k)), y, { a: dim });
    if (i) put(() => { g.fillStyle = color; g.beginPath(); g.moveTo(-22, -11); g.lineTo(22, -11); g.lineTo(0, 13); g.fill(); }, W / 2 - 286, y - 9, { s: back(seg(t, at + .16, at + .34)), a: dim });
  });
  if (t >= ASK - .1 && !shown) {   // three seconds to find him
    const left = SHOW - t, d = Math.min(3, Math.ceil(left)), f = d - left, hot = d === 1 ? "#ff4b4b" : d === 2 ? "#ffc531" : "#38e07b", k = back(seg(t, ASK - .1, ASK + .15));
    put(() => { box(-400, -34, 800, 68, 34, "rgba(3,16,10,.85)", "rgba(255,255,255,.25)", 4); const w = 784 * clamp(left / 3); if (w > 30) box(-392, -26, w, 52, 26, hot); }, W / 2, 1552, { s: k });
    put(() => { g.fillStyle = "rgba(3,16,10,.9)"; g.beginPath(); g.arc(0, 0, 84, 0, TAU); g.fill(); g.strokeStyle = hot; g.lineWidth = 12; g.stroke(); words(String(d), 0, 42, 118, {}); }, W / 2, 1552, { s: k * (1 + .28 * (1 - out3(clamp(f * 4)))) });
  }
  if (shown) {
    const u = t - SHOW, r = seeded(90 + n), turn = Math.cos((1 - out3(seg(u, 0, .85))) * Math.PI * 5), grow = lerp(.5, 1, back(seg(u, 0, .5), 1.4)), sway = u > .85 ? Math.sin((u - .85) * 3) * .035 : 0;
    g.save(); g.globalCompositeOperation = "lighter"; g.translate(W / 2, 880); g.rotate(u * .35); for (let i = 0; i < 14; i++) { g.rotate(TAU / 14); g.fillStyle = fade([[0, color + "66"], [1, color + "00"]], 0, 0, 0, 980); g.beginPath(); g.moveTo(-20, 0); g.lineTo(20, 0); g.lineTo(125, 980); g.lineTo(-125, 980); g.fill(); } g.restore();
    g.save(); g.shadowColor = "rgba(0,0,0,.6)"; g.shadowBlur = 70; g.shadowOffsetY = 40; put(() => (turn > 0 ? shirt(q.kit, { name: q.shirt, number: q.number }) : shirt(q.kit, { ask: true })), W / 2, 850, { sx: Math.max(.03, Math.abs(turn)) * grow * 3.75, sy: grow * 3.75, r: sway }); g.restore();
    const k = seg(u, .45, .7); put(() => { words(q.name, 0, 0, 210, { fill: "#fff", line: "#04130c", lw: 30, max: 880, glow: color, blur: 50 }); }, W / 2, 1390, { s: 1 + 1.3 * (1 - out3(k)), a: k });
    const f = back(seg(u, .72, .98)); put(() => { const w = Math.min(880, 190 + wide(q.fact, 60, "Anton")); box(-w / 2, -50, w, 100, 50, "rgba(3,16,10,.88)", color, 5); pic(q.flag, -w / 2 + 64, 0, 62); words(q.fact, 42, 22, 60, { max: w - 190 }); }, W / 2, 1490, { s: f });
    for (let i = 0; i < 110; i++) { const a = r() * TAU, v = 500 + r() * 1250, x = W / 2 + Math.cos(a) * v * out3(clamp(u / 1.5)) * .72, y = 860 + Math.sin(a) * v * out3(clamp(u / 1.5)) * .72 + 620 * u * u * (.35 + r() * .4), sz = 13 + r() * 21; g.save(); g.translate(x, y); g.rotate(u * (r() * 14 - 7)); g.fillStyle = q.confetti[i % q.confetti.length]; g.globalAlpha = 1 - seg(u, 1.45, 2); g.fillRect(-sz / 2, -sz / 4 * Math.abs(Math.cos(u * 8 + i)), sz, sz / 2); g.restore(); }
    flash(t, SHOW, .32);
  }
}

function last(t) {
  const rows = [["0/3", "ON THE BENCH", "#8b98a5"], ["1/3", "SUBSTITUTE", "#38e07b"], ["2/3", "STARTER", "#ffc531"], ["3/3", "CAPTAIN", "#ff4b4b"]];
  put(() => { words("WHAT'S", 0, 0, 130, { line: "#04130c", lw: 20 }); words("YOUR SCORE?", 0, 190, 200, { fill: "#f8e14b", line: "#04130c", lw: 26, max: 860 }); }, W / 2, 410, { s: back(seg(t, 0, .3)) });
  rows.forEach(([n, name, color], i) => { const k = seg(t, .45 + i * .25, .72 + i * .25); if (k > 0) put(() => { const up = i === 3 ? 1 + .03 * Math.max(0, Math.sin(t * TAU)) : 1; g.scale(up, up); box(-400, -72, 800, 144, 36, "rgba(4,18,12,.86)", color, i === 3 ? 7 : 4); words(n, -350, 38, 104, { align: "left", fill: color }); words(name, 350, 34, 90, { align: "right", max: 480 }); }, W / 2 + (i % 2 ? 1 : -1) * 900 * (1 - out3(k)), 740 + i * 170); });
  const k = back(seg(t, 1.6, 1.9)); put(() => { words("COMMENT IT", -60, 36, 104, { line: "#04130c", lw: 18, max: 600 }); pic("point", 250, 4 + Math.sin(t * TAU * 2) * 13, 118); }, W / 2, 1462, { s: k });
}

const quiz = window.QUIZ, LEN = T0 + ROUND * quiz.length + END, starts = quiz.map((_, i) => T0 + i * ROUND);
const hits = [[0, .8], ...starts.flatMap((s, i) => [[s, .5], ...quiz[i].clubs.map((_, j) => [s + .5 + j * Math.min(.5, 2.2 / quiz[i].clubs.length) + .2, .28]), [s + SHOW, 1.7]]), [T0 + ROUND * quiz.length, .7]];
const wipe = (t, at) => { const k = seg(t, at - .2, at + .24); if (k <= 0 || k >= 1) return; g.save(); g.transform(1, 0, -.25, 1, 0, 0); const x = lerp(-W * 1.9, W * 2.1, k); g.fillStyle = "#f8e14b"; g.fillRect(x - 70, -60, W * .9 + 140, H + 120); g.fillStyle = "#06281b"; g.fillRect(x, -60, W * .9, H + 120); g.restore(); };
const events = [{ t: 0, k: "whistle" }, { t: .5, k: "pop" }, ...starts.flatMap((s, i) => { const q = quiz[i], N = q.clubs.length; return [{ t: s - .2, k: "whoosh" }, ...q.clubs.map((_, j) => ({ t: s + .5 + j * Math.min(.5, 2.2 / N), k: "card", n: j })), ...[0, 1, 2].map(j => ({ t: s + ASK + j, k: "tick", n: j })), ...[0, 1, 2].map(j => ({ t: s + ASK + j + .5, k: "tock", n: j })), { t: s + SHOW - 1.4, k: "riser" }, { t: s + SHOW, k: "answer", n: i }]; }), { t: T0 + ROUND * quiz.length - .2, k: "whoosh" }, ...[0, 1, 2, 3].map(i => ({ t: T0 + ROUND * quiz.length + .45 + i * .25, k: "card", n: i })), { t: T0 + ROUND * quiz.length + 1.6, k: "pop" }];
start(window.PICS, { length: LEN, events, marks: { first: T0, round: ROUND, ask: ASK, show: SHOW, rounds: quiz.length }, draw(t) {
  const [dx, dy] = shake(t, hits), n = Math.floor((t - T0) / ROUND), endAt = T0 + ROUND * quiz.length; g.translate(dx, dy); stadium(t);
  if (t < T0) hook(t); else if (t < endAt) round(quiz[n], n, t - T0 - n * ROUND); else last(t - endAt);
  [...starts, endAt].forEach(at => wipe(t, at));
} });
