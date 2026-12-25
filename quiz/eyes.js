// Games for the eyes: nothing to know, only to watch. They are drawn at random (bot/quiz.py), so there is always a new one.
const stamps = {};
/** Something drawn once, before the video starts: a hundred of them then cost nothing. */
const stamp = (key, size, draw) => stamps[key] ||= (() => { const c = document.createElement("canvas"); c.width = c.height = Math.ceil(size); g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.clearRect(0, 0, size + 2, size + 2); g.translate(size / 2, size / 2); draw(); c.getContext("2d").drawImage(cv, 0, 0); g.restore(); return c; })();
const press = (S, what, z, o = {}) => stamp([what, Math.round(z), o.r, o.sx].join(), z * 1.5, () => S.pic(what, 0, 0, z, o));
const lay = (c, x, y, o) => put(() => g.drawImage(c, -c.width / 2, -c.height / 2), x, y, o);
/** The table everything is laid on: straight, even where the cards lean. */
const table = (S, t, y, w, h) => put(() => S.id === "anime" ? S.slant(w, h, "rgba(7,6,11,.9)", "#fff", 7, 0, 0, 0) : box(-w / 2, -h / 2, w, h, 34, "rgba(4,10,20,.8)", "rgba(255,255,255,.2)", 4), W / 2, y, { a: seg(t, .15, .3), s: lerp(.9, 1, back(seg(t, .15, .4))) });

/** A crowd of the same picture, and one that is not like the others. */
GAMES.odd = {
  long: 7, ask: 2, show: 5, cell: q => Math.min(920 / q.cols, 785 / q.rows),
  ready(q, S) { const z = this.cell(q) * .84; press(S, q.same, z); this.other(q, S); },
  other(q, S) { return press(S, q.other || q.same, this.cell(q) * .84, q.other ? {} : { sx: -1, sy: 1 }); },
  events: () => [.3, .45, .6, .75].map((t, n) => ({ t, k: "flip", n })),
  draw(q, n, of, t, S) {
    const u = t - this.show, done = u >= 0, c = this.cell(q), at = i => [W / 2 + (i % q.cols - (q.cols - 1) / 2) * c, 985 + (Math.floor(i / q.cols) - (q.rows - 1) / 2) * c]; S.back(t, u, S.yes, q); S.badge(n, of, t); S.ask(q.ask, 466, 176, t, { a: 1 - seg(u, 0, .15) });
    table(S, t, 985, q.cols * c + 40, q.rows * c + 40);
    for (let i = 0; i < q.cols * q.rows; i++) { const k = back(seg(t, .25 + (i % q.cols + Math.floor(i / q.cols)) * .035, .48 + (i % q.cols + Math.floor(i / q.cols)) * .035)); if (k > 0 && !(done && i === q.at)) lay(i === q.at ? this.other(q, S) : press(S, q.same, c * .84), ...at(i), { s: k, a: done ? lerp(1, .15, seg(u, 0, .25)) : 1 }); }
    if (done) {
      const [x, y] = at(q.at), s = 1 + (Math.max(1.7, 250 / c) - 1) * spring(seg(u, 0, .7)), r = c * .62 * s; S.party(u, n);
      [0, .35].forEach(d => { const k = (u - d) / .8 % 1; if (u > d) put(() => { g.beginPath(); g.arc(0, 0, r * (1 + k * .8), 0, TAU); g.strokeStyle = S.yes; g.lineWidth = 12 * (1 - k) + 2; g.stroke(); }, x, y, { a: 1 - k }); });
      put(() => { g.beginPath(); g.arc(0, 0, r, 0, TAU); g.fillStyle = "rgba(6,12,10,.82)"; g.fill(); g.strokeStyle = S.yes; g.lineWidth = 12; g.stroke(); }, x, y, { s: back(seg(u, 0, .25)) }); lay(this.other(q, S), x, y, { s }); if (q.fact) S.tag(q.fact, 1545, back(seg(u, .35, .6)), S.yes);
    }
    S.timer(t, this.ask, this.show);
  },
};

/** A cup upside down that stands on y = 0, about 250 wide. */
function goblet(S, [main, light, dark]) {
  const edge = () => { g.beginPath(); g.moveTo(-82, -286); g.quadraticCurveTo(0, -308, 82, -286); g.lineTo(122, -12); g.quadraticCurveTo(0, 22, -122, -12); g.closePath(); }, anime = S.id === "anime";
  const ring = (y, h, color) => { const k = 82 + (y + 286) / 274 * 40; g.fillStyle = color; g.beginPath(); g.moveTo(-k - 9, y); g.quadraticCurveTo(0, y + 26, k + 9, y); g.lineTo(k + 14, y + h); g.quadraticCurveTo(0, y + h + 28, -k - 14, y + h); g.closePath(); g.fill(); };
  edge(); g.fillStyle = fade(anime ? [[0, main], [.62, main], [.63, dark], [1, dark]] : [[0, dark], [.26, light], [.5, main], [1, dark]], -122, 0, 122, 0); g.fill();
  g.save(); edge(); g.clip(); ring(-262, 16, "rgba(255,255,255,.55)"); ring(-196, 118, "rgba(255,255,255,.95)"); ring(-46, 60, dark); if (!anime) { g.fillStyle = fade([[0, "rgba(0,0,0,.34)"], [.2, "rgba(0,0,0,0)"], [.7, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,.4)"]], -122, 0, 122, 0); g.fillRect(-140, -320, 280, 360); } g.restore();
  words("?", 0, -92, 118, { font: "Anton", fill: dark }); edge(); g.lineJoin = "round"; g.strokeStyle = anime ? S.INK : "rgba(255,255,255,.35)"; g.lineWidth = anime ? 12 : 4; g.stroke();
}
/** Something hides under a cup, then the cups move. start: its place; swaps: the two places that change, one after the other. */
GAMES.under = {
  long: 9, ask: 5, show: 7, from: 1.75, to: 4.8, size: q => (q.cups > 3 ? .8 : 1),
  ready(q, S) { press(S, q.pic, 168); this.cup(q, S); }, cup: (q, S) => stamp("cup" + q.paint, 700, () => { g.translate(0, 150); goblet(S, q.paint); }),
  /** The place of each cup, and the two that move now. */
  places(q, t) { const at = Array.from({ length: q.cups }, (_, i) => i), d = (this.to - this.from) / q.swaps.length; let move = null; q.swaps.forEach(([a, b], i) => { const k = seg(t, this.from + i * d, this.from + (i + 1) * d), one = at.indexOf(a), two = at.indexOf(b); if (k >= 1) { at[one] = b; at[two] = a; } else if (k > 0) move = { k, [one]: [a, b, 1], [two]: [b, a, -1] }; }); return { at, move }; },
  events(q) { const d = (this.to - this.from) / q.swaps.length; return [{ t: .4, k: "show", n: 0 }, { t: 1.42, k: "pop" }, ...q.swaps.map((_, i) => ({ t: this.from + i * d, k: "flip", n: i % 6 })), { t: this.show + .4, k: "pop" }]; },
  draw(q, n, of, t, S) {
    const u = t - this.show, done = u >= 0, z = this.size(q), X = p => W / 2 + (p - (q.cups - 1) / 2) * (q.cups > 3 ? 232 : 300), Y = 1215, { at, move } = this.places(q, t), guess = t >= this.ask - .1; S.back(t, u, S.yes, q); S.badge(n, of, t);
    S.ask(guess ? q.ask : q.watch, 480, 190, guess ? t - this.ask + .2 : t); table(S, t, 1005, 980, 720);
    const cups = at.map((p, c) => { const m = move?.[c], e = m ? move.k ** 2 * (3 - 2 * move.k) : 0; return { c, x: m ? lerp(X(m[0]), X(m[1]), e) : X(p), z: m ? m[2] * Math.sin(move.k * Math.PI) : 0, up: c === q.start ? Math.max(1 - in3(seg(t, 1.2, 1.45)), back(seg(u, 0, .3), 1.2)) : .72 * out3(seg(u, .38, .65)) }; });
    cups.sort((a, b) => a.z - b.z).forEach(({ c, x, z: deep, up }) => {
      const k = back(seg(t, .3 + c * .08, .55 + c * .08)); if (k <= 0) return; put(() => { g.beginPath(); g.ellipse(0, 0, 138, 26, 0, 0, TAU); g.fillStyle = "rgba(0,0,0,.45)"; g.fill(); }, x, Y + 10 + deep * 34, { s: z * k });
      if (c === q.start && up > .01) lay(press(S, q.pic, 168), x, Y - 76 * z - (done ? Math.abs(Math.sin(u * 6)) * 46 * Math.exp(-u * 1.1) : 0), { s: z * k * (done ? 1.12 : 1), r: done ? Math.sin(u * 7) * .1 : 0 });
      put(() => lay(this.cup(q, S), 0, -150), x, Y + deep * 34 - up * 248 * z, { s: z * k * (1 + deep * .09), r: -up * .2, a: done && c !== q.start ? lerp(1, .5, seg(u, .38, .7)) : 1 });
    });
    if (guess) for (let p = 0; p < q.cups; p++) { const right = done && p === at[q.start]; S.chip("ABCD"[p], X(p), Y + 92, 88 * back(seg(t, this.ask - .1 + p * .06, this.ask + .12 + p * .06)) * (right ? 1.25 : 1) || 1, right ? "#12a86b" : done ? "#5b6270" : S.letters[p]); }
    if (done) { S.party(u, n); S.tag(q.fact, 1545, back(seg(u, .4, .65)), S.yes); } S.timer(t, this.ask, this.show);
  },
};

/** Things fly past, and only some of them count. flock: [picture, when, lane, how long, turns]. */
GAMES.count = {
  long: 9, ask: 5, show: 7, ready(q, S) { q.pics.forEach(p => press(S, p, q.size)); },
  events: () => [{ t: .35, k: "pop" }, { t: 4.95, k: "pop" }],
  draw(q, n, of, t, S) {
    const u = t - this.show, done = u >= 0, guess = t >= this.ask - .1; S.back(t, u, S.yes, q); S.badge(n, of, t); S.ask(guess ? q.ask : q.watch, 470, 180, guess ? t - this.ask + .2 : t); if (!guess) S.tag("ONLY THESE", 622, back(seg(t, .3, .55)), S.title, q.pics[0]);
    q.flock.forEach(([what, at, lane, long, turns]) => { const k = (t - at) / long; if (k > 0 && k < 1) lay(press(S, what, q.size), lerp(-q.size, W + q.size, lane % 2 ? 1 - k : k), 800 + lane * 158 - Math.abs(Math.sin(k * 9 + at * 5)) * 34, { r: turns ? (lane % 2 ? -1 : 1) * turns * k * TAU : Math.sin(k * 9 + at * 5) * .12 }); });
    if (guess) { put(() => digits(done ? q.value : "0", 0, 0, 300, 9, u, S), W / 2, 960, { s: back(seg(t, this.ask - .1, this.ask + .15)) }); if (done) [0, 1].forEach(i => lay(press(S, q.pics[0], q.size), W / 2 + (i ? 390 : -390), 960, { s: 200 / q.size * back(seg(u, .3, .55)), r: Math.sin(t * 4 + i) * .1 })); }
    if (done) { S.party(u, n); S.tag(q.fact, 1330, back(seg(u, .5, .75)), S.yes); } S.timer(t, this.ask, this.show);
  },
};

/** Look well: then one of them is not there any more. after: the new place of each. */
GAMES.gone = {
  long: 10, ask: 5, show: 8, shut: 4.25, beats: () => [[1, 4], [5, 8]],
  events() { return [{ t: .35, k: "show", n: 0 }, { t: .6, k: "show", n: 1 }, { t: this.shut - .2, k: "cut" }, { t: this.shut + .25, k: "pop" }]; },
  draw(q, n, of, t, S) {
    const u = t - this.show, done = u >= 0, late = t >= this.shut, rows = Math.ceil(q.things.length / 3), cw = 318, ch = Math.min(330, 800 / rows); S.back(t, u, S.yes, q); S.badge(n, of, t); S.ask(late ? q.ask : q.watch, 465, 160, late ? t - this.shut : t);
    q.things.map((o, i) => ({ o, p: late ? q.after[i] : i, hole: late && i === q.gone })).sort((a, b) => a.hole - b.hole).forEach(({ o, p, hole }) => {
      const k = late ? 1 : pop(t, .3 + p * .04); if (k <= 0) return; const s = hole && done ? 1 + .16 * spring(seg(u, 0, .6)) : late ? 1 : lerp(.6, 1, back(k));
      S.card(W / 2 + (p % 3 - 1) * cw, 980 + (Math.floor(p / 3) - (rows - 1) / 2) * ch, cw - 24, ch - 22, { s, a: k * (done && !hole ? lerp(1, .4, seg(u, 0, .25)) : 1), on: hole && done ? 1 : 0, edge: hole, tone: "#ffc531" }, (w, h, ink) => {
        if (hole && !done) return void words("?", 0, h * .3, h * .82, { font: "Anton", fill: "#ffc531", a: .75 + .25 * Math.sin(t * 9) });
        S.pic(o.pic, 0, -h * .13, h * .6); S.say(o.text, 0, h * .345, { size: 46, max: w - 34, high: 52, most: 1, fill: ink || "#fff" }); }); });
    const k = t < this.shut ? in3(seg(t, this.shut - .22, this.shut)) : 1 - out3(seg(t, this.shut + .05, this.shut + .32)); if (k > 0) { g.fillStyle = S.id === "anime" ? S.INK : "#05070c"; g.fillRect(-60, 560, W + 120, 440 * k); g.fillRect(-60, 1440 - 440 * k, W + 120, 440 * k); g.fillStyle = S.title; g.fillRect(-60, 560 + 440 * k - 9, W + 120, 9); g.fillRect(-60, 1440 - 440 * k, W + 120, 9); }
    if (done) { S.party(u, n); S.tag(q.fact, 1545, back(seg(u, .35, .6)), S.yes); } this.beats().forEach(([a, b]) => S.timer(t, a, b));
  },
};
