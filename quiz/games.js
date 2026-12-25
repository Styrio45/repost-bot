// The games. Each one is a round of `long` seconds: the countdown runs from `ask` to `show`, then the answer.
// They draw with the skin (foot.js, anime.js), so every game exists in both worlds and in every look.
/** The name on the left, as large as it can be, and its number on the right: they never touch. */
const named = (S, o, x, w, { ink, tone, value = String(o.value), a = 1, b = 1 }) => {
  const z = Math.min(170, wide(String(o.value), 90, S.font)); S.say(o.text, x, 0, { align: "left", size: 84, max: w / 2 - x - z - 66, high: 124, most: 2, fill: ink || "#fff", a });
  words(value, w / 2 - 34, 33, 90, { font: S.font, align: "right", fill: tone, max: 170, a: b });
};
const pop = (t, at, len = .24) => out3(seg(t, at, at + len)), glow = (t, at) => (t < at ? 0 : 1 - seg(t, at + .06, at + .4)), slideIn = (k, i) => (i % 2 ? 1 : -1) * 900 * (1 - k);

/** Four answers. With a picture for each one they stand in a square. `odd`: the answer is the one that does not fit. */
GAMES.choice = {
  long: 7, ask: 2, show: 5, at: i => .45 + i * .2,
  events(q) { return q.options.map((_, i) => ({ t: this.at(i), k: "show", n: i })); },
  draw(q, n, of, t, S) {
    const u = t - this.show, done = u >= 0, grid = q.options.every(o => o.pic), pics = q.pics || [], top = pics.length ? 830 : 770, h = pics.length ? 132 : 150, gap = h + 24;
    S.back(t, u, S.yes, q); S.badge(n, of, t); S.ask(q.ask, pics.length ? 452 : 505, pics.length ? 180 : 250, t);
    pics.forEach((p, i) => S.pic(p, W / 2 + (i - (pics.length - 1) / 2) * 300, 655, 206, { s: back(seg(t, .3 + i * .12, .55 + i * .12)) })); if (pics.length === 2) words(q.sign || "+", W / 2, 698, 110, { a: seg(t, .5, .6), font: S.font, line: S.ink, lw: 16 });
    q.options.forEach((o, i) => {
      const k = pop(t, this.at(i)); if (k <= 0) return; const right = i === q.right, on = done ? (right ? 1 : -1) : 0, s = done && right ? 1 + .07 * spring(seg(u, 0, .6)) : 1, a = done && !right ? lerp(1, q.odd ? .75 : .36, seg(u, 0, .25)) : 1, more = { on, a, s, hot: glow(t, this.at(i) + .1) };
      if (grid) S.card(W / 2 + (i % 2 ? 207 : -207) + slideIn(k, i), 850 + Math.floor(i / 2) * 358, 388, 334, { ...more, r: done && right ? Math.sin(u * 9) * .02 : 0 }, (w, h, ink) => { S.pic(o.pic, 0, -44, 178, { r: done && right ? Math.sin(u * 8) * .06 : 0 }); S.say(o.text, 0, 108, { size: 74, max: w - 50, high: 92, most: 2, fill: ink || "#fff" }); if (!done) S.chip("ABCD"[i], -w / 2 + 52, -h / 2 + 52, 70, S.letters[i]); else if (right) put(() => (q.odd ? cross : tick)(0, 0, 92, q.odd ? S.no : "#0a8f4c"), w / 2 - 56, -h / 2 + 56, { s: back(seg(u, .1, .35)) }); else if (q.odd) tick(w / 2 - 50, -h / 2 + 52, 62, S.yes); });
      else S.card(W / 2 + slideIn(k, i), top + i * gap, 800, h, more, (w, h, ink) => { S.chip("ABCD"[i], -w / 2 + 84, 0, 92, done && !right ? "#5b6270" : S.letters[i]); words(o.text, -w / 2 + 156, S.font === "Anton" ? 34 : 36, S.font === "Anton" ? 88 : 100, { font: S.font, align: "left", max: w - 156 - 140, fill: ink || "#fff" }); if (done && right) put(() => tick(0, 0, 92, S.id === "anime" ? "#075c34" : S.yes), w / 2 - 70, 0, { s: back(seg(u, .1, .35)) }); else if (o.flag) S.pic("flag:" + o.flag, w / 2 - 70, 0, 74); });
    });
    if (done) { S.party(u, n); if (q.fact) S.tag(q.fact, 1530, back(seg(u, .3, .55)), S.yes); }
    S.timer(t, this.ask, this.show);
  },
};

/** Two of them face to face: which one has more, which one came first? */
GAMES.duel = {
  long: 6, ask: 1.5, show: 4.5,
  events: () => [{ t: .4, k: "show", n: 0 }, { t: .75, k: "show", n: 1 }, { t: 1.05, k: "pop" }],
  draw(q, n, of, t, S) {
    const u = t - this.show, done = u >= 0, tone = S.tone(n, of); S.back(t, u, S.yes, q); S.badge(n, of, t); S.ask(q.ask, 490, 220, t);
    q.sides.forEach((o, i) => {
      const at = .4 + i * .35, k = pop(t, at); if (k <= 0) return; const right = i === q.right, on = done ? (right ? 1 : -1) : 0, s = done ? (right ? 1 + .05 * spring(seg(u, 0, .6)) : lerp(1, .93, seg(u, 0, .3))) : 1, y = 800 + i * 430;
      S.card(W / 2 + slideIn(k, i), y, 820, 350, { on, s, a: done && !right ? lerp(1, .55, seg(u, 0, .3)) : 1, hot: glow(t, at + .1), edge: true, tone: S.letters[i] }, (w, h, ink) => {
        const x = o.pic ? 138 : 0, room = o.pic ? 440 : 720; if (o.pic) S.pic(o.pic, -w / 2 + 175, 0, 232, { r: Math.sin(t * 2.4 + i * 2) * .04 });
        const up = done ? out3(seg(u, 0, .3)) : 0; S.say(o.text, x, lerp(i ? 14 : -10, -66, up), { size: 128, max: room, high: lerp(230, 150, up), most: 2, fill: ink || "#fff" });
        if (done) { const m = String(o.value).match(/^(\d+)(.*)$/), k2 = out3(seg(u, .05, .55)), whole = m && !q.plain ? Math.round(Number(m[1]) * k2) + m[2] : String(o.value); words(whole, x, 128, 120, { font: S.font, max: room, a: seg(u, 0, .12), fill: ink ? (right ? "#075c34" : ink) : right ? S.title : "#cfd6dd" }); }
      });
      if (done && right) S.crown(W / 2 + (o.pic ? -243 : 372), y - 156, 138, back(seg(u, .2, .5)));
    });
    put(() => { if (S.id === "anime") { S.spikes(196, 91, S.no, S.ink); words("VS", 0, 34, 92, { font: S.font, line: S.ink, lw: 14 }); } else { g.beginPath(); g.arc(0, 0, 78, 0, TAU); g.fillStyle = S.no; g.fill(); g.strokeStyle = "#fff"; g.lineWidth = 9; g.stroke(); words("VS", 0, 32, 88); } }, W / 2, 1015, { s: back(seg(t, 1, 1.25)) * (done ? 1 - seg(u, 0, .2) : 1 + .05 * Math.sin(t * 7)) });
    if (done) { S.party(u, n); if (q.fact) S.tag(q.fact, 1530, back(seg(u, .4, .65)), S.yes); }
    S.timer(t, this.ask, this.show);
  },
};

GAMES.truth = {
  long: 6, ask: 1.5, show: 4.5,
  events: () => [{ t: .35, k: "show", n: 0 }, { t: .8, k: "pop" }, { t: .95, k: "pop" }, { t: 4.62, k: "stamp" }],
  draw(q, n, of, t, S) {
    const u = t - this.show, done = u >= 0, k = pop(t, .3, .28); S.back(t, u, q.right ? S.yes : S.no, q); S.badge(n, of, t);
    put(() => words("TRUE OR FALSE?", 0, 0, 104, { font: S.font, line: S.ink, lw: 18, fill: S.title, max: 860 }), W / 2, 462, { s: back(seg(t, .1, .35)) });
    if (k > 0) S.card(W / 2, 830, 850, 470, { s: lerp(.6, 1, back(seg(t, .3, .55), 1.3)), a: k, edge: true, tone: S.tone(n, of), hot: glow(t, .4) }, (w, h, ink) => S.say(q.say, 0, q.pic ? 58 : 0, { size: 112, max: w - 130, high: q.pic ? 300 : 390, most: 4, fill: ink || "#fff" }));
    if (q.pic) S.pic(q.pic, W / 2, 602, 190, { s: back(seg(t, .45, .72)), r: Math.sin(t * 3) * .05 });
    ["TRUE", "FALSE"].forEach((s, i) => { const at = .8 + i * .15, c = i ? S.no : S.yes; if (t < at) return;
      S.card(W / 2 + (i ? 214 : -214) * (done ? 1 - .8 * seg(u, 0, .1) : 1), 1240, 400, 190, { s: back(seg(t, at, at + .25)), a: done ? 1 - seg(u, .02, .12) : 1, edge: true, tone: c }, (w, h, ink) => { (i ? cross : tick)(-w / 2 + 84, 0, 96, c); words(s, 46, 38, 104, { font: S.font, max: 230, fill: ink || "#fff" }); }); });
    if (done) { S.party(u, n); S.stamp(q.right, W / 2, 1250, seg(u, .02, .16)); if (q.fact) S.tag(q.fact, 1520, back(seg(u, .4, .65)), q.right ? S.yes : S.no); }
    S.timer(t, this.ask, this.show);
  },
};

/** A name on tiles: one more letter every second. open: the letters shown from the start, then one by one. */
GAMES.letters = {
  long: 8, ask: 3, show: 6,
  rows(q) { const w = q.name.split(" "), out = []; for (const x of w) { const l = out.at(-1); if (l && l.length + 1 + x.length <= 9) out[out.length - 1] = l + " " + x; else out.push(x); } return out; },
  events: () => [{ t: .4, k: "show", n: 0 }, ...[1.2, 2.1, 3.5, 4.5].map((t, n) => ({ t, k: "flip", n }))],
  draw(q, n, of, t, S) {
    const u = t - this.show, done = u >= 0; if (done && u > .75) { S.back(t, u, S.tone(n, of), q); S.badge(n, of, 1); return S.reveal(q, u - .75, n, S.tone(n, of)); }
    S.back(t, -1, S.yes, q); S.badge(n, of, t); S.ask(q.ask, 470, 180, t);
    (q.hints || []).forEach((x, i) => S.tag(x.text, 650 + i * 132, back(seg(t, .7 + i * .3, .95 + i * .3)), S.letters[i], x.pic));
    const rows = this.rows(q), most = Math.max(...rows.map(r => r.length)), z = Math.min(132, 900 / most - 10), h = z * 1.24, y0 = 1120 - (rows.length - 1) * (h + 18) / 2, shown = (q.open || []).slice(0, q.start + [1.2, 2.1, 3.5, 4.5].filter(at => t >= at).length); let c = -1;
    rows.forEach((row, j) => [...row].forEach((l, i) => { if (l === " ") { c++; return; } c++; const free = !/[\p{L}\d]/u.test(l), at = done ? c * .035 : 0, was = free || shown.includes(c), open = was || u > at + .06, turn = done && !was ? Math.abs(Math.cos(seg(u, at, at + .14) * Math.PI)) : 1, x = W / 2 + (i - (row.length - 1) / 2) * (z + 10), y = y0 + j * (h + 18), k = back(seg(t, .35 + c * .03, .6 + c * .03));
      put(() => { if (free) return void words(l, 0, z * .36, z, { font: S.font, line: S.ink, lw: 10 }); const newest = was && c === shown.at(-1) && t > 1.2 && !done;
        if (S.id === "anime") S.slant(z, h, open ? (newest ? "#ffe14d" : "#fff") : "rgba(7,6,11,.86)", open ? S.INK : "#fff", 5); else box(-z / 2, -h / 2, z, h, z * .16, open ? (newest ? "#ffe45c" : "#fff") : "rgba(0,0,0,.62)", open ? "rgba(0,0,0,.35)" : "rgba(255,255,255,.55)", 5);
        if (open) words(l, 0, z * .38, z * .98, { font: "Anton", fill: S.id === "anime" ? S.INK : "#111", max: z * .82 }); }, x, y, { sx: k * Math.max(.05, turn), sy: k }); }));
    if (done) flash(t, this.show, .25, "#fff", .5);
    S.timer(t, this.ask, this.show);
  },
};

/** A number that rolls until it stops: goals, episodes, a year. */
const digits = (text, x, y, size, t, u, S) => { const n = [...text], w = size * .8, step = w + size * .1; n.forEach((d, i) => { const at = .08 + i * .16, stop = u >= at, roll = u >= 0 && !stop; put(() => { if (S.id === "anime") S.slant(w, size * 1.16, "#fff", S.INK, 9); else { box(-w / 2, -size * .58, w, size * 1.16, 26, fade([[0, "#fdfdfd"], [.5, "#e6e9ec"], [.51, "#fff"], [1, "#d9dde2"]], 0, -size * .58, 0, size * .58), "rgba(0,0,0,.5)", 6); }
  words(u < 0 ? "?" : roll ? String(Math.floor(t * 37 + i * 3) % 10) : d, 0, size * .37, size * .98, { font: "Anton", fill: u < 0 ? "#9aa3ad" : stop ? "#0c8a49" : "#333", max: w * .8 }); if (S.id !== "anime") { g.fillStyle = "rgba(0,0,0,.22)"; g.fillRect(-w / 2, -2, w, 4); } }, x + (i - (n.length - 1) / 2) * step, y, { s: u < 0 ? back(seg(t, .6 + i * .1, .85 + i * .1)) : stop ? 1 + .18 * (1 - out3(seg(u, at, at + .25))) : 1 }); }); };
GAMES.number = {
  long: 7, ask: 2, show: 5,
  events: () => [{ t: .35, k: "pop" }, { t: .7, k: "show", n: 1 }],
  draw(q, n, of, t, S) {
    const u = t - this.show; S.back(t, u, S.yes, q); S.badge(n, of, t); S.ask(q.ask, 500, 250, t);
    const p = q.pics || [], z = p.length > 1 ? 250 : 330; p.forEach((x, i) => S.id === "anime" ? S.star(x, W / 2 + (i - (p.length - 1) / 2) * 310, 850, p.length > 1 ? 330 : 400, t, i, { s: back(seg(t, .35 + i * .1, .62 + i * .1)) }) : S.pic(x, W / 2 + (i - (p.length - 1) / 2) * 310, 825, z, { s: back(seg(t, .35 + i * .1, .62 + i * .1)), r: Math.sin(t * 2.6 + i) * .05 }));
    const low = S.id === "anime" ? 26 : 0; digits(q.value, W / 2, 1160 + low, 226, t, u, S); if (q.unit) words(q.unit, W / 2, 1382 + low, 84, { font: S.font, line: S.ink, lw: 16, a: seg(t, .8, 1), fill: S.title, max: 760 });
    if (u >= 0) { S.party(u, n); if (q.fact) S.tag(q.fact, 1540, back(seg(u, .55, .8)), S.yes); } S.timer(t, this.ask, this.show);
  },
};

/** A match everybody remembers: what was the score? */
GAMES.score = {
  long: 7, ask: 2, show: 5,
  events: () => [{ t: .4, k: "show", n: 0 }, { t: .65, k: "show", n: 1 }, { t: .9, k: "pop" }],
  draw(q, n, of, t, S) {
    const u = t - this.show; S.back(t, u, S.yes, q); S.badge(n, of, t); S.ask(q.ask, 480, 210, t);
    S.card(W / 2, 960, 880, 640, { s: back(seg(t, .2, .45), 1.2), a: seg(t, .2, .3) });
    q.teams.forEach((x, i) => { const k = pop(t, .4 + i * .25), s = i ? 1 : -1; if (k > 0) { S.pic(x.pic, W / 2 + s * 220 + s * 700 * (1 - k), 820, 240, { r: Math.sin(t * 2 + i * 2) * .04 }); S.say(x.text, W / 2 + s * 220 + s * 700 * (1 - k), 1004, { size: 84, max: 400, high: 110, most: 2, fill: "#fff" }); } });
    q.score.forEach((x, i) => digits(String(x), W / 2 + (i ? 190 : -190), 1160, 178, t, u < 0 ? u : u - i * .22, S)); words("-", W / 2, 1205, 150, { font: "Anton", a: seg(t, .8, .95) });
    if (u >= 0) { S.party(u, n); if (q.fact) S.tag(q.fact, 1500, back(seg(u, .55, .8)), S.yes); } S.timer(t, this.ask, this.show);
  },
};

/** Three hints, from the hardest to the easiest: the sooner you know, the more points. */
GAMES.clues = {
  long: 9, ask: 4, show: 7, at: [.5, 1.7, 2.9],
  events() { return this.at.map((t, n) => ({ t, k: "show", n })); },
  draw(q, n, of, t, S) {
    const u = t - this.show, tone = S.tone(n, of); S.back(t, u, tone, q); S.badge(n, of, t); if (u >= 0) return S.reveal(q, u, n, tone);
    S.ask(q.ask, 465, 170, t);
    q.clues.forEach((c, i) => { const k = pop(t, this.at[i]); if (k > 0) S.card(W / 2 + slideIn(k, i), 720 + i * 250, 840, 214, { hot: glow(t, this.at[i] + .1), edge: true, tone: S.letters[i] }, (w, h, ink) => { const x0 = c.pic ? 66 : 0; if (c.pic) S.pic(c.pic, -w / 2 + 118, 12, 150); S.say(c.text, x0 + 6, 14, { size: 92, max: w - (c.pic ? 270 : 110), high: 158, most: 2, fill: ink || "#fff" }); S.tagline(`${3 - i} PT${i < 2 ? "S" : ""}`, w / 2 - 84, -h / 2 + 2, S.letters[i]); }); });
    S.timer(t, this.ask, this.show);
  },
};

/** Five names to find before they appear, from the fifth to the first. */
GAMES.top = {
  long: 22, at: [4.5, 8, 11.5, 15, 18.5], show: 18.5,
  events() { return [...Array.from({ length: 5 }, (_, i) => ({ t: .5 + i * .12, k: "show", n: i % 4 })), ...this.at.slice(0, 4).map((t, n) => ({ t, k: "ding", n }))]; },
  beats() { return this.at.map(t => [t - 2, t]); },
  draw(q, n, of, t, S) {
    const u = t - this.show; S.back(t, u, S.yes, q); S.badge(0, 1, t); S.ask(q.ask, 462, 200, t);
    q.rows.forEach((o, i) => { const at = this.at[4 - i], k = pop(t, .5 + (4 - i) * .12), v = t - at, open = v >= 0, now = t >= at - 2 && !open, y = 648 + i * 157; if (k <= 0) return;
      S.card(W / 2 + slideIn(k, i), y, 850, 138, { on: open && i === 0 ? 1 : 0, edge: now || open, tone: now ? "#ffc531" : S.letters[i % 4], s: (now ? 1 + .02 * Math.sin(t * 12) : 1) * (open ? 1 + .06 * (1 - seg(v, 0, .3)) : 1), hot: open ? glow(v, 0) : 0 }, (w, h, ink) => {
        words(String(i + 1), -w / 2 + 66, 42, 116, { font: S.font, fill: i ? (S.id === "anime" && !ink ? "#fff" : S.title) : ink && open ? ink : S.title, max: 90 });
        if (!open) return void words("? ? ? ? ?", 40, 34, 92, { font: S.font, fill: "rgba(160,170,182,.75)", max: 560 }); if (o.pic) S.pic(o.pic, -w / 2 + 170, 0, 92, { s: back(seg(v, 0, .25)) });
        named(S, o, -w / 2 + (o.pic ? 234 : 128), w, { ink, tone: ink && !i ? ink : S.title, a: seg(v, 0, .12), b: seg(v, .05, .2) }); }); });
    this.at.forEach(at => S.timer(t, at - 2, at)); if (u >= 0) { S.party(u, 1); if (q.fact) S.tag(q.fact, 1540, back(seg(u, .4, .65)), S.yes); }
  },
};

/** Five cards in the wrong order. rows: the right order; mix: the place where each of them waits. They go home from the last to the first. */
GAMES.rank = {
  ...GAMES.top,
  draw(q, n, of, t, S) {
    const u = t - this.show, y = i => 648 + i * 157; S.back(t, u, S.yes, q); S.badge(0, 1, t); S.ask(q.ask, 462, 200, t);
    let now = [...q.mix], was = now, moved = 1, last = -1;   // now[i]: the place of the card i
    this.at.forEach((at, k) => { if (t < at) return; const i = 4 - k, other = now.indexOf(i); was = now; now = [...now]; now[other] = now[i]; now[i] = i; moved = out3(seg(t, at, at + .5)); last = i; });
    for (let i = 0; i < 5; i++) { const k = back(seg(t, .4 + i * .1, .65 + i * .1)), wait = t >= this.at[4 - i] - 2 && t < this.at[4 - i]; if (k > 0) put(() => words(String(i + 1), 0, 42, 122, { font: S.font, fill: wait ? "#ffc531" : i <= last || last < 0 ? "#fff" : S.yes, line: S.ink, lw: 16, max: 90 }), W / 2 - 385, y(i), { s: k * (wait ? 1.1 + .06 * Math.sin(t * 12) : 1) }); }
    [0, 1, 2, 3, 4].sort((a, b) => (a === last) - (b === last)).forEach(i => { const o = q.rows[i], from = q.mix[i], k = pop(t, .5 + from * .12), at = this.at[4 - i], v = t - at, open = v >= 0; if (k <= 0) return;
      S.card(W / 2 + 58 + slideIn(k, from), lerp(y(was[i]), y(now[i]), moved), 724, 138, { on: open && u >= 0 && i === 0 ? 1 : 0, edge: open, tone: S.yes, s: i === last && moved < 1 ? 1 + .1 * Math.sin(moved * Math.PI) : 1, hot: open ? glow(v, 0) : 0 }, (w, h, ink) => {
        if (o.pic) S.pic(o.pic, -w / 2 + 82, 0, 96); named(S, o, -w / 2 + (o.pic ? 146 : 40), w, { ink, value: open ? String(o.value) : "?", tone: open ? (ink && !i ? ink : S.title) : "rgba(160,170,182,.85)" }); }); });
    this.at.forEach(at => S.timer(t, at - 2, at)); if (u >= 0) { S.party(u, 1); if (q.fact) S.tag(q.fact, 1540, back(seg(u, .4, .65)), S.yes); }
  },
};

/** The clubs of a player, shirt after shirt. */
GAMES.clubs = {
  long: 8, ask: 3, show: 6, at: (i, n) => .5 + i * Math.min(.5, 2.2 / n),
  events(q) { return q.clubs.map((_, i) => ({ t: this.at(i, q.clubs.length), k: "show", n: i })); },
  draw(q, n, of, t, S) {
    const tone = S.tone(n, of), N = q.clubs.length, gap = Math.min(222, 950 / N), h = gap - 20, y0 = 472 + (950 - gap * N) / 2, u = t - this.show, done = u >= 0; S.back(t, u, tone, q); S.badge(n, of, t);
    if (!done) words(q.ask || "WHO PLAYED HERE?", W / 2, 432, 62, { a: seg(t, .2, .4), fill: "rgba(255,255,255,.92)", line: S.ink, lw: 12 });
    q.clubs.forEach(({ text, kit, flag }, i) => { const at = this.at(i, N), k = pop(t, at, .26); if (k <= 0) return; const y = y0 + i * gap, a = done ? .3 * (1 - seg(u, 0, .4)) : 1;
      S.card(W / 2 + slideIn(k, i + 1), y + h / 2, 800, h, { a, hot: glow(t, at) }, () => { box(-400, -h / 2, 16, h, 6, tone); S.pic("kit:" + kit, -286, 2, h * .985); const z = Math.min(108, h * .56), x0 = -260 + h * .56; words(text, x0, z * .37, z, { align: "left", max: 266 - x0 }); if (flag) S.pic("flag:" + flag, 330, 0, Math.min(84, h * .5)); });
      if (i) put(() => { g.fillStyle = tone; path([-22, -11], [22, -11], [0, 13]); g.fill(); }, W / 2 - 286, y - 9, { s: back(seg(t, at + .16, at + .34)), a }); });
    if (done) S.reveal(q, u, n, tone); S.timer(t, this.ask, this.show);
  },
};

/** Three drawings, one name. */
GAMES.emoji = {
  long: 8, ask: 3, show: 6, drop: [.5, 1, 1.5], hint: 4.5, spot: [[286, 762], [794, 762], [540, 1140]],
  events() { return [...this.drop.map((t, n) => ({ t, k: "slam", n })), { t: this.hint, k: "pop" }, { t: this.show + .8, k: "stamp" }]; },
  draw(q, n, of, t, S) {
    const u = t - this.show, tone = S.tone(n, of); S.back(t, u, tone, q); S.badge(n, of, t); if (u >= 0) return S.reveal(q, u, n, tone);
    q.clues.forEach((c, i) => { const k = seg(t, this.drop[i] - .16, this.drop[i] + .2); if (k <= 0) return; const s = k < .45 ? lerp(3.4, .92, in3(k / .45)) : lerp(.92, 1, spring((k - .45) / .55)), [x, y] = this.spot[i], tilt = [-.09, .08, -.03][i] + Math.sin(t * 2.4 + i * 2) * .04;
      if (S.id === "anime") put(() => { if (k >= .45) { put(() => S.spikes(520, 11 + i * 5, q.color || S.title), 13, 17); put(() => S.spikes(520, 11 + i * 5, "#fff", S.INK), 0, 0, { r: Math.floor(t * 8) % 2 * .012 }); } S.pic(c, 0, 0, 280, { r: tilt }); }, x, y, { s, a: clamp(k * 6) });
      else S.card(x, y, 410, 350, { s, a: clamp(k * 6), edge: true, tone: S.letters[i], hot: glow(t, this.drop[i]), r: tilt * .4 }, () => S.pic(c, 0, 0, 262, { r: tilt })); });
    const h = seg(t, this.hint, this.hint + .24); S.ask(q.ask || "WHO AM I?", 440, 150, t, { a: 1 - h }); if (h > 0) S.tag(q.hint, 440, back(h), q.color || S.no);
    S.timer(t, this.ask, this.show);
  },
};

// ---------- a line of our own over the video of somebody else, and their name ----------
function note(show) {
  const S = SKINS[show.theme](show);
  return { clear: true, draw(t) {
    g.clearRect(0, 0, W, H); if (!t) return S.tag(show.note, 330, 1.1, S.title === "#fff" ? "#ffc531" : S.title);
    const w = wide(show.credit, 50, "Anton") + 64; put(() => { box(-w / 2, -40, w, 80, 40, "rgba(0,0,0,.55)"); words(show.credit, 0, 18, 50, { fill: "#fff" }); }, W / 2, 1510);
  } };
}

// ---------- the video: two seconds of hook, the rounds, the score ----------
function play(show) {
  if (show.note) return note(show);
  const S = SKINS[show.theme](show), G = GAMES[show.game]; if (show.levels) S.levels[show.levels.length] = show.levels; show.rounds.forEach(q => G.ready?.(q, S));
  const T0 = 2, END = 4, of = show.rounds.length, stop = T0 + G.long * of, starts = show.rounds.map((_, i) => T0 + i * G.long);
  const beats = G.beats ? G.beats() : [[G.ask, G.show]], at = (t, k, n) => ({ t, k: S.sound[k] || k, ...(n === undefined ? {} : { n }) });
  const events = [at(0, "open"), at(.5, "pop"), ...starts.flatMap((s, i) => [at(s - .2, "cut"), ...(G.events?.(show.rounds[i]) || []).map(e => at(s + e.t, e.k, e.n)),
    ...beats.flatMap(([a, b]) => { const c = Math.round(b - a); return Array.from({ length: c }, (_, j) => [at(s + a + j, "tick", j + 3 - c), at(s + a + j + .5, "tock", j + 3 - c)]).flat(); }), at(s + G.show - 1.4, "riser"), at(s + G.show, "answer", i)]),
    at(stop - .2, "cut"), ...[0, 1, 2, 3].map(i => at(stop + .45 + i * .25, "last", i % 3)), at(stop + 1.6, "pop")];
  const force = { slam: 1.1, card: .3, stamp: .8, answer: 1.8, ding: .5 }, hits = [[0, .8], [stop, .7], ...starts.map(s => [s, .45]), ...events.filter(e => force[e.k]).map(e => [e.t, force[e.k]])];
  return { length: stop + END, game: show.game, rounds: of, events, marks: { calm: starts.flatMap(s => beats.map(([a, b]) => [s + a, s + b - .01])) }, draw(t) {
    const [dx, dy] = shake(t, hits), n = Math.floor((t - T0) / G.long); g.translate(dx, dy);
    if (t < T0) S.hook(t); else if (t < stop) { const u = t - T0 - n * G.long; G.draw(show.rounds[n], n, of, u, S); flash(u, G.show, .32); } else S.last(t - stop);
    [...starts, stop].forEach(x => S.wipe(t, x));
  } };
}
