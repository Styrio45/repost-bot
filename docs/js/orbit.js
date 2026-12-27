// "Orbite du jour": the day as a 24 h dial around the logo. Each posting slot is a satellite
// with its status colour and its own shape. Drag to turn it, tap a satellite, tap the coin.
import { h, paris, fmtTime, cleanTitle, reducedMotion } from "./util.js";
import { icon } from "./icons.js";
import { STATES, TONE_HEX } from "./slots.js";
import { Camera, createStage, picture, glow, ball, lamp, mix, fade } from "./stage.js";

const TURN = Math.PI * 2, R = 3, BODY = 0.7, COIN = 1.08, FACE = 0.98, LOOK = 0.55;
const WHITE = "#ffffff", BLUE = "#9ec8f7";
const angleOf = date => { const p = paris(date); return ((p.h + p.min / 60) / 24) * TURN; };
const minuteOf = date => Math.floor(date / 60_000);
const describe = sl => `${fmtTime(sl.at)}, ${STATES[sl.state].label}${cleanTitle(sl.title) ? ", " + cleanTitle(sl.title) : ""}`;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

const ARC = 96, cos = [], sin = [];                         // the dial, a quarter of an hour at a time
for (let i = 0; i <= ARC; i++) { cos.push(Math.cos((i / ARC) * TURN)); sin.push(Math.sin((i / ARC) * TURN)); }

const SHAPES = {                                             // the others are a plain ball
  pending: "clock", scheduled: "clock", working: "ringed", due: "ringed", handed: "ringed", confirming: "moons", checking: "moons", sending: "moons",
  retrying: "diamond", failed: "cube", missed: "cube", skipped: "wire", sent: "wire", unknown: "wire", empty: "wire",
};
/* ---------- the solids: their corners and their faces (seen from outside) ---------- */
const CUBE = { size: 0.16, points: [[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]],
  faces: [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [0, 4, 7, 3]] };
const DIAMOND = { size: 0.26, points: [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]],
  faces: [[0, 2, 4], [4, 2, 1], [1, 2, 5], [5, 2, 0], [4, 3, 0], [1, 3, 4], [5, 3, 1], [0, 3, 5]] };
const WIRE = { size: 0.11, points: [], edges: [] };         // an icosahedron
for (const a of [-1, 1]) for (const b of [-1.618, 1.618]) WIRE.points.push([a, b, 0], [0, a, b], [b, 0, a]);
WIRE.points.forEach((p, i) => WIRE.points.forEach((q, k) => { if (k > i && Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]) < 2.1) WIRE.edges.push([i, k]); }));

export function createOrbit(host, { onSelect }) {
  const cam = new Camera(32), view = { az: 0, target: 0, el: 0.6, vel: 0, far: 12, free: 0, placed: false };
  const coin = { coin: true, d: 0, flip: 0, x: 0, y: 0, r: 0, size: 0, parts: {} };
  const labelBox = h("div", { class: "orbit-labels" });
  let items = [], order = [coin], selected = null, next = null, ready = false, minute = 0, nowAngle = 0, back = 0;

  const stage = createStage(host, {
    draw, scenery: dial, quiet: true, onResize: (w, height) => { cam.size(w, height); fit(); },
    onTap({ x, y }) {
      const near = items.map(it => [Math.hypot(it.x - x, it.y - y), it]).filter(([d, it]) => d < Math.max(26, it.s * 0.42)).sort((a, b) => a[0] - b[0])[0];
      if (near) onSelect(near[1].slot.key);
      else if (Math.hypot(coin.x - x, coin.y - y) < coin.r) coin.flip = reducedMotion() ? 0 : 1;      // a little fun: the coin turns over
      else onSelect(null);
    },
    drag: {
      start() { view.vel = 0; view.free = performance.now() + 9000; },
      move(dx, dy) {
        view.az -= dx * 0.0065;
        view.vel = -dx * 0.0065 * 30;
        view.free = performance.now() + 9000;
        if (dy) { view.el = clamp(view.el + dy * 0.004, 0.22, 1.25); fit(); }
      },
      end() { clearTimeout(back); back = setTimeout(stage.invalidate, 9100); },          // then it turns back by itself
    },
  });
  host.append(labelBox);

  const logo = new Image();
  logo.src = "app-icon-512.png";
  logo.decode().then(() => { ready = true; stage.invalidate(); }, () => {});
  /** The face of the coin at its size on this screen: the logo cut round, a metal edge, or its reflection. */
  function coinPart(name) {
    const size = Math.max(16, Math.ceil(coin.r * 2 * stage.ratio));
    if (coin.size !== size) { coin.size = size; coin.parts = {}; }
    return coin.parts[name] ||= picture(size, (g, n) => {
      const disc = r => { g.beginPath(); g.arc(n / 2, n / 2, r, 0, TURN); };
      if (name === "edge" || name === "face") {
        const metal = g.createLinearGradient(0, 0, 0, n);
        [[0, "#f4f6fa"], [0.45, "#9aa4b5"], [1, "#434b5a"]].forEach(([at, color]) => metal.addColorStop(at, color));
        g.fillStyle = metal;
        disc(n / 2 - 0.5);
        g.fill();
      }
      disc(n * 0.49);
      g.clip();
      if (name === "face") {
        g.imageSmoothingQuality = "high";
        g.drawImage(logo, 0, 0, n, n);
      }
      if (name === "shine") {
        const light = g.createLinearGradient(n * 0.1, n * 0.2, n * 0.9, n * 0.8);
        [[0.2, 0], [0.5, 0.26], [0.8, 0]].forEach(([at, alpha]) => light.addColorStop(at, `rgba(214,230,255,${alpha})`));
        g.fillStyle = light;
        g.fillRect(0, 0, n, n);
      }
    });
  }

  const stars = [[], [], []];                               // a fixed sky, always the same: faint, medium, bright
  for (let i = 0, seed = 7; i < 72; i++) {
    const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    stars[i % 3].push([rand(), rand(), 0.5 + rand() * 0.8]);
  }

  /** Back off until the whole dial fits, whatever the screen. The lights are the background of the page: they cost nothing.
   *  Three colours at most in a gradient of the page: with four, the graphics of Android's emulator crashed. */
  function fit() {
    if (!stage.width) return;
    const upright = (Math.sin(view.el) * (R + 0.3) + 1.25) / cam.half + R * Math.cos(view.el) * 0.35;
    view.far = Math.max((R + 0.42) / Math.sin(Math.atan(cam.wide)), upright) * 1.02;
    cam.aim(0, view.el, view.far, LOOK);
    const top = cam.at(0, 0, -R).Y, low = cam.at(0, 0, R).Y, wide = 4.9 * cam.at(0, 0, 0).S, high = 4.9 / R * (low - top) / 2;
    const { X, Y, S } = cam.at(0, COIN, 0), light = (rgb, k) => [[k, 0], [k * 0.3, 42], [0, 100]].map(([a, at]) => `rgba(${rgb},${a.toFixed(3)}) ${at}%`).join();
    host.style.background = `radial-gradient(${1.9 * S}px ${1.9 * S}px at ${X}px ${Y}px, ${light("106,168,245", 0.26)}), radial-gradient(${wide}px ${high}px at ${X}px ${(top + low) / 2}px, ${light("90,155,245", 0.34)})`;
    stage.changed();
  }

  /* ---------- one picture: what moves by itself ---------- */
  function draw(ctx, t, dt, life) {
    const still = reducedMotion(), was = view.az;
    let moving = false;
    if (performance.now() > view.free) {                    // back to the slot that matters
      const delta = Math.atan2(Math.sin(view.target - view.az), Math.cos(view.target - view.az));
      moving = !still && Math.abs(delta) > 0.004;
      view.az = moving ? view.az + delta * Math.min(1, dt * 2.2) : view.target;
      view.vel = 0;
    } else if (Math.abs(view.vel) > 0.02 && !still && !stage.held) {
      view.az += view.vel * dt;
      view.vel *= Math.pow(0.02, dt);
      moving = true;
    } else if (!stage.held) view.vel = 0;
    if (coin.flip > 0) { coin.flip = Math.max(0, coin.flip - dt / 1.2); moving = true; }
    const now = Date.now();
    if (minuteOf(now) !== minute) { minute = minuteOf(now); nowAngle = angleOf(new Date(now)); stage.changed(); }
    if (view.az !== was) stage.changed();
    cam.aim(view.az, view.el, view.far, LOOK);

    if (next && life > 0) {                                  // the next post: a wave on the floor
      const k = (t * 0.65) % 1;
      ctx.beginPath();
      lying(ctx, next.wx, next.wz, 0.3 * (1 + k * 1.3));
      ctx.strokeStyle = `rgba(255,255,255,${((1 - k) * 0.7 * life).toFixed(2)})`;
      ctx.lineWidth = Math.max(1, (0.045 * cam.f) / view.far);
      ctx.stroke();
    }
    for (const it of items) {
      it.up = BODY + Math.sin(t * 1.2 + it.phase) * 0.04 * life;
      it.spin += dt * (STATES[it.slot.state].blink ? 2.6 : 0.6) * life;
      cam.at(it.wx, 0, it.wz);
      it.footX = cam.X; it.footY = cam.Y;
      cam.at(it.wx, it.up, it.wz);
      it.x = cam.X; it.y = cam.Y; it.d = cam.D; it.s = cam.S;
    }
    cam.at(0, COIN, 0);
    coin.d = cam.D; coin.s = cam.S; coin.r = FACE * cam.S; coin.x = cam.X;
    coin.y = cam.Y + Math.sin(t * 0.9) * 0.04 * coin.s * life;
    const pulse = 1 - life * (0.5 - 0.5 * Math.cos((t * TURN) / 1.15));      // the slots that blink
    order.sort((a, b) => b.d - a.d);                        // the far ones first
    for (const it of order) {
      if (it.coin) medal(ctx, Math.sin(t * 0.55) * 0.2 * life);
      else satellite(ctx, it, STATES[it.slot.state].blink ? pulse : 1);
    }
    return placeLabels(dt) || moving;
  }

  /* ---------- the dial: drawn again only when it turns, and every minute ---------- */
  /** The path of a circle on the floor, or a part of it: from and to in quarters of an hour. */
  function along(ctx, r, from = 0, to = ARC) {
    const point = i => { const k = Math.floor(i), a = (i / ARC) * TURN; return k === i ? cam.at(sin[k] * r, 0, -cos[k] * r) : cam.at(Math.sin(a) * r, 0, -Math.cos(a) * r); };
    point(from);
    ctx.moveTo(cam.X, cam.Y);
    for (let i = Math.floor(from) + 1; i < to; i++) { point(i); ctx.lineTo(cam.X, cam.Y); }
    point(to);
    ctx.lineTo(cam.X, cam.Y);
  }

  /** An ellipse: a small circle lying on the floor around (x, z). */
  function lying(ctx, x, z, r) {
    const top = cam.at(x - cam.sinA * r, 0, z - cam.cosA * r).Y, low = cam.at(x + cam.sinA * r, 0, z + cam.cosA * r).Y;
    cam.at(x, 0, z);
    ctx.ellipse(cam.X, (top + low) / 2, r * cam.S, Math.max(0.1, (low - top) / 2), 0, 0, TURN);
  }

  function dial(ctx) {
    const { width, height } = stage, unit = cam.f / view.far;
    stars.forEach((list, i) => {
      ctx.fillStyle = `rgba(170,182,204,${0.2 + i * 0.2})`;
      ctx.beginPath();
      for (const [x, y, r] of list) ctx.rect(((((x + view.az / 14) % 1) + 1) % 1) * width, y * height, r, r);
      ctx.fill();
    });
    // the ring, the quarters of an hour and the inner circle, dimmer at the back
    const top = cam.at(-cam.sinA * R, 0, -cam.cosA * R).Y, low = cam.at(cam.sinA * R, 0, cam.cosA * R).Y;
    const q = (R * cam.cosE) / (view.far + LOOK * cam.sinE), wide = (cam.f * R) / (view.far + LOOK * cam.sinE) / Math.sqrt(1 - q * q);
    ctx.lineWidth = Math.max(1, unit * 0.022);
    [[0, 0.24], [0.02, 0.13], [0.6, 0.1]].forEach(([from, alpha]) => {      // thin layers: more of them in front
      ctx.strokeStyle = `rgba(255,255,255,${alpha})`;
      ctx.beginPath();
      if (from) ctx.ellipse(cam.midX, (top + low) / 2, wide, (low - top) / 2, 0, from, Math.PI - from);
      else ctx.ellipse(cam.midX, (top + low) / 2, wide, (low - top) / 2, 0, 0, TURN);
      ctx.stroke();
    });
    const front = Math.round(((Math.PI - view.az) / TURN) * ARC);           // the quarter of an hour in front of you
    for (let part = 0; part < 4; part++) {
      ctx.strokeStyle = `rgba(255,255,255,${0.5 - part * 0.1})`;
      ctx.beginPath();
      for (let n = part * 12; n < part * 12 + 12; n++) for (const side of [n, -n - 1]) {
        const i = (((front + side) % ARC) + ARC) % ARC, inner = R - (i % 4 ? 0.09 : 0.2);
        cam.at(sin[i] * inner, 0, -cos[i] * inner); ctx.moveTo(cam.X, cam.Y);
        cam.at(sin[i] * (R - 0.03), 0, -cos[i] * (R - 0.03)); ctx.lineTo(cam.X, cam.Y);
        if (i % 4 === 3) continue;                          // the gap between two dashes
        cam.at(sin[i] * 2.12, 0, -cos[i] * 2.12); ctx.moveTo(cam.X, cam.Y);
        cam.at(sin[i + 1] * 2.12, 0, -cos[i + 1] * 2.12); ctx.lineTo(cam.X, cam.Y);
      }
      ctx.stroke();
    }

    ctx.font = '11px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "rgba(255,255,255,.5)";
    for (let hour = 0; hour < 24; hour += 6) {
      const a = (hour / 24) * TURN;
      cam.at(Math.sin(a) * (R + 0.4), 0, -Math.cos(a) * (R + 0.4));
      ctx.fillText(`${hour} h`, cam.X, cam.Y);
    }

    // the part of the day that is over, and where we are now
    const now = Math.max(0.05, (nowAngle / TURN) * ARC), sx = Math.sin(nowAngle), sz = -Math.cos(nowAngle);
    ctx.lineCap = ctx.lineJoin = "round";
    ctx.beginPath();
    along(ctx, R, 0, now);
    ctx.strokeStyle = fade(BLUE, 0.16);
    ctx.lineWidth = unit * 0.2;
    ctx.stroke();
    ctx.strokeStyle = BLUE;
    ctx.lineWidth = unit * 0.066;
    ctx.stroke();
    ctx.beginPath();
    cam.at(sx * 1.15, 0, sz * 1.15); ctx.moveTo(cam.X, cam.Y);
    cam.at(sx * (R - 0.1), 0, sz * (R - 0.1)); ctx.lineTo(cam.X, cam.Y);
    ctx.strokeStyle = "rgba(255,255,255,.5)";
    ctx.lineWidth = 1;
    ctx.stroke();
    const dot = cam.at(sx * R, 0, sz * R), shine = 0.42 * dot.S;
    ctx.globalAlpha = 0.6;
    ctx.drawImage(glow(WHITE), dot.X - shine, dot.Y - shine, shine * 2, shine * 2);
    ctx.globalAlpha = 1;
    ctx.fillStyle = WHITE;
    ctx.beginPath();
    ctx.arc(dot.X, dot.Y, 0.095 * dot.S, 0, TURN);
    ctx.fill();

    ctx.lineWidth = unit * 0.055;                            // the foot of each satellite
    for (const it of items) {
      ctx.beginPath();
      lying(ctx, it.wx, it.wz, 0.2);
      ctx.strokeStyle = fade(it.tone, 0.85);
      ctx.stroke();
    }
  }

  /* ---------- a satellite ---------- */
  const HOOP = 26, hx = new Float32Array(HOOP + 1), hy = new Float32Array(HOOP + 1), hd = new Float32Array(HOOP + 1);
  /** A ring in the air around (it.wx, it.up, it.wz), leaning by `lean` and turned by `spin`. */
  function hoop(it, r, lean, spin) {
    const cl = Math.cos(lean), sl = Math.sin(lean), cs = Math.cos(spin), ss = Math.sin(spin);
    for (let i = 0; i <= HOOP; i++) {
      const a = (i / HOOP) * TURN, x = r * Math.cos(a), s = r * Math.sin(a), z = s * sl;
      cam.at(it.wx + x * cs + z * ss, it.up + s * cl, it.wz - x * ss + z * cs);
      hx[i] = cam.X; hy[i] = cam.Y; hd[i] = cam.D;
    }
  }
  /** Its half behind the middle, or in front: the ball goes between the two. */
  function half(ctx, it, front, thick) {
    ctx.beginPath();
    for (let i = 0, pen = false; i < HOOP; i++) {
      const here = (hd[i] + hd[i + 1]) / 2 < it.d === front;
      if (here && !pen) ctx.moveTo(hx[i], hy[i]);
      if (here) ctx.lineTo(hx[i + 1], hy[i + 1]);
      pen = here;
    }
    ctx.strokeStyle = mix(it.tone, "#000000", front ? 0.3 : 0.5);
    ctx.lineWidth = thick;
    ctx.stroke();
    ctx.strokeStyle = mix(it.tone, WHITE, front ? 0.4 : 0.1);
    ctx.lineWidth = thick * 0.45;
    ctx.stroke();
  }
  const sphere = (ctx, it, x, y, r) => ctx.drawImage(ball(it.tone), x - r, y - r, r * 2, r * 2);

  /** The corners of a solid on the canvas, turned by `spin` and leaning by `lean`. */
  function corners(it, solid, lean, spin) {
    const cl = Math.cos(lean), sl = Math.sin(lean), cs = Math.cos(spin), ss = Math.sin(spin), k = solid.size;
    return solid.points.map(([x, y, z]) => {
      const y1 = y * cl - z * sl, z1 = y * sl + z * cl, x2 = x * cs + z1 * ss, z2 = -x * ss + z1 * cs;
      cam.at(it.wx + x2 * k, it.up + y1 * k, it.wz + z2 * k);
      return { X: cam.X, Y: cam.Y, x: x2, y: y1, z: z2 };
    });
  }
  function solid(ctx, it, shape, lean, spin) {
    const c = corners(it, shape, lean, spin);
    for (const f of shape.faces) {
      const [a, b, d] = f.map(i => c[i]);
      if ((b.X - a.X) * (d.Y - a.Y) - (b.Y - a.Y) * (d.X - a.X) >= 0) continue;          // turned away
      let x = 0, y = 0, z = 0;
      for (const i of f) { x += c[i].x; y += c[i].y; z += c[i].z; }
      const long = Math.hypot(x, y, z), side = x * cam.cosA - z * cam.sinA, toward = x * cam.sinA + z * cam.cosA;
      const light = Math.max(0, (side * 0.36 + y * 0.72 + toward * 0.6) / long);         // the sun is behind your shoulder
      ctx.beginPath();
      f.forEach((i, n) => (n ? ctx.lineTo(c[i].X, c[i].Y) : ctx.moveTo(c[i].X, c[i].Y)));
      ctx.closePath();
      ctx.fillStyle = ctx.strokeStyle = light > 0.6 ? mix(it.tone, WHITE, (light - 0.6) * 0.9) : mix(it.tone, "#000000", (0.6 - light) * 0.85);
      ctx.lineWidth = 0.7;                                   // closes the hairline between two faces
      ctx.fill();
      ctx.stroke();
    }
  }

  function satellite(ctx, it, pulse) {
    const { x, y, s, tone, slot } = it, halo = 0.62 * s, thick = 0.07 * s, grow = 0.9 + pulse * 0.1, shape = SHAPES[slot.state];
    ctx.beginPath();
    ctx.moveTo(it.footX, it.footY);
    ctx.lineTo(x, y);
    ctx.strokeStyle = fade(tone, 0.55);
    ctx.lineWidth = Math.max(1, 0.026 * s);
    ctx.stroke();
    if (!shape) ctx.drawImage(lamp(tone), x - halo, y - halo, halo * 2, halo * 2);
    else {
      ctx.globalAlpha = 0.12 + 0.4 * pulse;
      ctx.drawImage(glow(tone), x - halo, y - halo, halo * 2, halo * 2);
      ctx.globalAlpha = 0.45 + 0.55 * pulse;
      if (shape === "clock" || shape === "ringed") {
        const wide = shape === "ringed";
        hoop(it, wide ? 0.3 : 0.21, wide ? 1.1 : 0, it.spin);
        half(ctx, it, false, thick);
        sphere(ctx, it, x, y, wide ? 0.17 * s * grow : 0.08 * s);
        half(ctx, it, true, thick);
      } else if (shape === "moons") {
        const moon = k => { cam.at(it.wx + Math.cos(it.spin) * 0.31 * k, it.up, it.wz - Math.sin(it.spin) * 0.31 * k); return [cam.X, cam.Y, 0.065 * cam.S, cam.D]; };
        const [far, near] = [moon(-1), moon(1)].sort((a, b) => b[3] - a[3]);
        sphere(ctx, it, far[0], far[1], far[2]);
        sphere(ctx, it, x, y, 0.17 * s * grow);
        sphere(ctx, it, near[0], near[1], near[2]);
      } else if (shape === "diamond") solid(ctx, it, DIAMOND, 0, it.spin);
      else if (shape === "cube") solid(ctx, it, CUBE, 0.5, 0.6 + it.spin * 0.4);
      else {
        const c = corners(it, WIRE, 0.3, it.spin * 0.5);
        ctx.beginPath();
        for (const [a, b] of WIRE.edges) { ctx.moveTo(c[a].X, c[a].Y); ctx.lineTo(c[b].X, c[b].Y); }
        ctx.strokeStyle = tone;
        ctx.lineWidth = 1.1;
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
    if (slot.key !== selected) return;
    ctx.beginPath();
    ctx.arc(x, y, 0.42 * s, 0, TURN);
    ctx.strokeStyle = WHITE;
    ctx.lineWidth = Math.max(1.2, 0.028 * s);
    ctx.stroke();
  }

  /* ---------- the logo, a coin that always faces you ---------- */
  function medal(ctx, sway) {
    const { x, y, r, s } = coin, k = coin.flip, turn = sway + clamp(view.vel * 0.12, -0.5, 0.5) + (k > 0 ? k * k * (3 - 2 * k) * TURN : 0);
    const c = Math.cos(turn), half = Math.max(0.6, Math.abs(c) * r), off = Math.sin(turn) * Math.sign(c || 1) * 0.08 * s;
    ctx.drawImage(coinPart("edge"), x - off - half, y - r, half * 2, r * 2);
    if (Math.abs(off) > 1.5) { ctx.fillStyle = "#8d97a8"; ctx.fillRect(x - Math.abs(off), y - r, Math.abs(off) * 2, r * 2); }      // seen from the side
    if (!ready) return;
    ctx.drawImage(coinPart("face"), x + off - half, y - r, half * 2, r * 2);
    ctx.globalAlpha = clamp(0.55 + turn * 1.6, 0.1, 1);     // a reflection that comes and goes as it turns
    ctx.drawImage(coinPart("shine"), x + off - half, y - r, half * 2, r * 2);
    ctx.globalAlpha = 1;
  }

  /* ---------- the times: real buttons above the satellites ---------- */
  function label(sl) {
    const st = STATES[sl.state];
    return h("button", {
      type: "button", class: `orbit-label tone-${st.tone}${st.blink ? " blinking" : ""}${sl.key === selected ? " selected" : ""}`,
      "aria-label": describe(sl), onclick: () => onSelect(sl.key),
    }, icon(st.icon), h("b", null, fmtTime(sl.at)), h("span", null, st.short));
  }
  const cover = (x, y, w, high, b) => Math.max(0, (w + b.w) / 2 - Math.abs(x - b.x)) * Math.max(0, (high + b.h) / 2 - Math.abs(y - b.y));
  /** Each time stands above its ball, under its foot, beside it or higher: where it hides the least.
   *  Returns true while one of them changes place. */
  function placeLabels(dt) {
    const { width, height } = stage, taken = items.map(it => ({ it, x: it.x, y: it.y, w: it.s * 0.5, h: it.s * 0.5, cost: 2 }));
    taken.push({ x: coin.x, y: coin.y, w: coin.r * 1.4, h: coin.r * 1.4, cost: 0.3 });
    let moving = false;
    for (const it of [...items].sort((a, b) => a.d - b.d)) {      // the nearest one chooses first
      const w = it.w || (it.w = it.label.offsetWidth), high = it.h || (it.h = it.label.offsetHeight);
      const x = clamp(it.x, w / 2 + 4, Math.max(w / 2 + 4, width - w / 2 - 4)), above = it.y - 0.34 * it.s - high / 2;
      const places = [[x, above], [x, it.footY + 0.16 * it.s + high / 2], [it.x + (0.3 * it.s + w / 2) * (it.x < width / 2 ? 1 : -1), it.y], [x, above - high * 1.1]];
      const costs = places.map(([px, py], n) => n * 40 - (n === it.place ? 60 : 0) + (py < high / 2 || py > height - high / 2 ? 1e5 : 0)
        + taken.reduce((sum, b) => (b.it === it ? sum : sum + b.cost * cover(px, py, w, high, b)), 0));
      const k = it.place < 0 || reducedMotion() ? 1 : Math.min(1, dt * 9);
      it.place = costs.indexOf(Math.min(...costs));
      const dx = places[it.place][0] - it.x, dy = places[it.place][1] - it.y;
      it.dx += (dx - it.dx) * k;
      it.dy += (dy - it.dy) * k;
      if (Math.abs(dx - it.dx) + Math.abs(dy - it.dy) > 0.5) moving = true;
      const X = it.x + it.dx, Y = it.y + it.dy, z = 100 - Math.round(it.d * 4);
      taken.push({ x: X, y: Y, w, h: high, cost: 3 });
      if (Math.abs(X - it.lx) > 0.25 || Math.abs(Y - it.ly) > 0.25) {      // the page is only touched when it shows
        it.lx = X; it.ly = Y;
        it.label.style.transform = `translate(-50%, -50%) translate(${X.toFixed(1)}px, ${Y.toFixed(1)}px)`;
      }
      if (z !== it.z) it.label.style.zIndex = String(it.z = z);
    }
    return moving;
  }

  function show(slots, refocus) {
    const now = Date.now(), spins = new Map(items.map(it => [it.slot.key, it.spin]));
    items = slots.map(slot => {
      const a = angleOf(slot.at);
      return { slot, tone: TONE_HEX[STATES[slot.state].tone], label: label(slot), wx: Math.sin(a) * R, wz: -Math.cos(a) * R,
        phase: Math.sin(a) * R, spin: spins.get(slot.key) || 0, up: BODY, x: 0, y: 0, d: 0, s: 1, lx: -1e9, ly: -1e9, z: 0, place: -1, dx: 0, dy: 0 };
    });
    order = [...items, coin];
    labelBox.replaceChildren(...items.map(it => it.label));
    next = items.find(it => it.slot.at > now && ["pending", "scheduled", "auto"].includes(it.slot.state)) || null;
    const focus = items.find(it => it.slot.key === selected) || items.find(it => STATES[it.slot.state].blink) || next;
    // the focused slot (or the current time) comes to the front, a little to the right
    view.target = Math.PI - angleOf(focus ? focus.slot.at : new Date()) - 0.32;
    if (refocus) view.free = 0;
    if (!view.placed && slots.length) { view.az = view.target; view.placed = true; }
    stage.changed();
    stage.wake();
  }

  let shown = [];
  return {
    update(slots) { shown = slots; show(slots); },
    select(key) { selected = key; show(shown, true); },
    tick(now) { if (minuteOf(now) !== minute) stage.invalidate(); },      // the hand moves even when the rest sleeps
    setActive: stage.setActive,
  };
}
