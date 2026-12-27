// "Relief": values as 3D towers (days as a calendar, or one tower per video).
// Drag to turn, tap a tower for details, arrow keys to walk from one to the next.
import { compact, reducedMotion } from "./util.js";
import { Camera, createStage } from "./stage.js";

const RAMP = [[28, 92, 171], [35, 112, 205], [51, 140, 237], [106, 171, 241], [182, 213, 248]];    // one hue, more = lighter
const LEVELS = 24, HALF = 0.37, LOOK = 0.75;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const between = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);

/* every colour of a tower is written once: base colour, then how much light a face gets */
const WHITE = { rgb: [255, 255, 255], lit: [] }, NOTHING = { rgb: [42, 49, 64], lit: [] };
const levels = Array.from({ length: LEVELS + 1 }, (_, n) => {
  const x = (n / LEVELS) * (RAMP.length - 1), i = Math.min(RAMP.length - 2, Math.floor(x));
  return { rgb: between(RAMP[i], RAMP[i + 1], x - i), lit: [] };
});
const pointed = levels.map(l => ({ rgb: between(l.rgb, WHITE.rgb, 0.35), lit: [] }));
const lit = (base, light) => { const k = Math.round(light * 32); return base.lit[k] ||= `rgb(${base.rgb.map(v => Math.round(Math.min(255, (v * k) / 32)))})`; };

/** model: {cells:[{v, col, row, title, short}], cols, rows, colLabels, rowLabels, unit, label} */
export function createSkyline(host, { onSelect }) {
  const cam = new Camera(32), view = { az: 0.48, el: 0.66, vel: 0, far: 30 };
  let model = null, towers = [], selected = -1, hovered = -1, progress = 1, max = 1, peak = -1, HEIGHT = 3.4;

  const stage = createStage(host, {
    draw, onResize(w, height) { cam.size(w, height); grow(); },
    onTap(p) { const i = pick(p); if (i >= 0) choose(i); },
    onHover(p) {
      const i = p ? pick(p) : -1;
      if (i === hovered) return;
      hovered = i;
      stage.surface.style.cursor = i >= 0 ? "pointer" : "";
      stage.invalidate();
    },
    drag: {
      start() { view.vel = 0; },
      move(dx, dy) {
        view.az -= dx * 0.008;
        view.vel = -dx * 0.008 * 30;
        view.el = clamp(view.el + dy * 0.005, 0.25, 1.45);
        fit();
      },
    },
  });

  const tall = v => (v > 0 ? 0.14 + (v / max) * HEIGHT : 0.05);

  function setData(next) {
    model = next;
    selected = hovered = peak = -1;
    max = Math.max(1, ...model.cells.map(c => c.v || 0));
    model.cells.forEach((c, i) => { if (c.v > 0 && (peak < 0 || c.v > model.cells[peak].v)) peak = i; });
    towers = model.cells.map((c, i) => ({
      i, x: c.col - (model.cols - 1) / 2, z: c.row - (model.rows - 1) / 2, wait: (c.col / Math.max(1, model.cols)) * 0.5, d: 0,
      level: c.v > 0 ? Math.round((c.v / max) * LEVELS) : -1, sideX: false, sideZ: false,
      low: new Float32Array(6), top: new Float32Array(8),        // its corners on the canvas
    }));
    progress = reducedMotion() ? 1 : 0;
    grow();
    stage.wake();
  }

  /** Towers as tall as the place allows without looking at them from further away. */
  function grow() {
    if (!model || !stage.width) return;
    const far = [3.4, 4, 4.7, 5.5, 6.4].map(high => { HEIGHT = high; fit(); return view.far; });
    HEIGHT = [3.4, 4, 4.7, 5.5, 6.4][far.findLastIndex?.(f => f <= far[0] * 1.02) ?? 0];
    fit();
  }

  /** Back off until the whole model fits, whatever the angle and the screen. */
  function fit() {
    if (!model || !stage.width) return;
    const hx = model.cols / 2 + 0.9, hz = model.rows / 2 + 0.9;
    let far = 30;
    for (let i = 0; i < 4; i++) {
      cam.aim(view.az, view.el, far, LOOK * (HEIGHT / 3.4));
      let extent = 0.01;
      for (const x of [-hx, hx]) for (const y of [0, HEIGHT + 0.5]) for (const z of [-hz, hz]) {
        cam.at(x, y, z);
        extent = Math.max(extent, Math.abs(cam.X - cam.midX) / (cam.midX * 0.94), Math.abs(cam.Y - cam.midY) / (cam.midY * 0.88));
      }
      far *= extent;
    }
    view.far = far;
  }

  function draw(ctx, t, dt) {
    let moving = false;
    if (progress < 1) { progress = Math.min(1, progress + dt / 0.9); moving = true; }
    if (Math.abs(view.vel) > 0.03 && !reducedMotion() && !stage.held) {
      view.az += view.vel * dt;
      view.vel *= Math.pow(0.03, dt);
      fit();
      moving = true;
    }
    if (!model?.cells.length) return false;
    cam.aim(view.az, view.el, view.far, LOOK * (HEIGHT / 3.4));
    floor(ctx);
    const eyeX = cam.sinA * cam.cosE * view.far, eyeZ = cam.cosA * cam.cosE * view.far;
    // the light turns with you: the face on your left is the bright one
    const light = angle => 0.66 + 0.25 * Math.max(0, Math.cos(angle - view.az + 0.5));
    const lightX = light(eyeX > 0 ? Math.PI / 2 : -Math.PI / 2), lightZ = light(eyeZ > 0 ? 0 : Math.PI);
    for (const w of towers) w.d = Math.hypot(w.x - eyeX, w.z - eyeZ);
    for (const w of [...towers].sort((a, b) => b.d - a.d)) tower(ctx, w, eyeX, eyeZ, lightX, lightZ);
    labels(ctx);
    return moving;
  }

  function floor(ctx) {
    const w = (model.cols + 0.5) / 2, d = (model.rows + 0.5) / 2;
    ctx.beginPath();
    for (const [x, z] of [[-w, -d], [w, -d], [w, d], [-w, d]]) { cam.at(x, 0, z); ctx.lineTo(cam.X, cam.Y); }
    ctx.closePath();
    ctx.fillStyle = "rgba(143,180,232,.07)";
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,.2)";
    ctx.lineWidth = 1;
    ctx.stroke();
  }

  /** The two sides turned to you, then the roof. Corners: 0 and 2 are the ends, 1 the edge between the sides, 3 behind. */
  function tower(ctx, w, eyeX, eyeZ, lightX, lightZ) {
    const k = clamp(progress * 1.5 - w.wait, 0, 1), y = Math.max(0.03, tall(model.cells[w.i].v || 0) * (1 - Math.pow(1 - k, 3)));
    const nearX = eyeX > w.x ? HALF : -HALF, nearZ = eyeZ > w.z ? HALF : -HALF, { low, top } = w;
    w.sideX = Math.abs(eyeX - w.x) > HALF; w.sideZ = Math.abs(eyeZ - w.z) > HALF;
    const at = [w.x + nearX, w.z - nearZ, w.x + nearX, w.z + nearZ, w.x - nearX, w.z + nearZ, w.x - nearX, w.z - nearZ];
    for (let n = 0; n < 8; n += 2) {
      cam.at(at[n], y, at[n + 1]); top[n] = cam.X; top[n + 1] = cam.Y;
      if (n < 6) { cam.at(at[n], 0, at[n + 1]); low[n] = cam.X; low[n + 1] = cam.Y; }
    }
    const base = w.i === selected ? WHITE : w.level < 0 ? NOTHING : (w.i === hovered ? pointed : levels)[w.level];
    const over = low[4] > low[2] ? 0.5 : -0.5;               // each face goes half a point under the next: no hairline
    if (w.sideX) {
      ctx.fillStyle = lit(base, lightX);
      ctx.beginPath();
      ctx.moveTo(low[0], low[1]); ctx.lineTo(low[2] + over, low[3]); ctx.lineTo(top[2] + over, top[3] - 0.5); ctx.lineTo(top[0], top[1] - 0.5);
      ctx.fill();
    }
    if (w.sideZ) {
      ctx.fillStyle = lit(base, lightZ);
      ctx.beginPath();
      ctx.moveTo(low[2], low[3]); ctx.lineTo(low[4], low[5]); ctx.lineTo(top[4], top[5] - 0.5); ctx.lineTo(top[2], top[3] - 0.5);
      ctx.fill();
    }
    ctx.fillStyle = lit(base, 1.06);
    ctx.beginPath();
    ctx.moveTo(top[0], top[1]); ctx.lineTo(top[2], top[3]); ctx.lineTo(top[4], top[5]); ctx.lineTo(top[6], top[7]);
    ctx.fill();
  }

  function labels(ctx) {
    const FONT = 'px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif', placed = [];
    const front = Math.cos(view.az) >= 0 ? 1 : -1, side = Math.sin(view.az) >= 0 ? 1 : -1;
    const write = (text, X, Y, paint) => {
      const w = text.length * 6.5 + 8;
      if (placed.some(p => Math.abs(p.X - X) < (p.w + w) / 2 && Math.abs(p.Y - Y) < 14)) return;
      placed.push({ X, Y, w });
      paint(X, Y, w);
    };
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";
    ctx.font = "700 12" + FONT;
    for (const i of new Set([selected, peak])) {
      if (i < 0 || !model.cells[i].v) continue;
      const text = compact(model.cells[i].v), { top } = towers[i];
      write(text, (top[0] + top[4]) / 2, Math.min(top[1], top[3], top[5], top[7]) - 11, (X, Y) => {      // just above the roof
        ctx.strokeStyle = "rgba(9,12,18,.6)";
        ctx.lineWidth = i === selected ? 7 : 3;
        ctx.strokeText(text, X, Y);
        ctx.fillStyle = "#f4f5f7";
        ctx.fillText(text, X, Y);
      });
    }
    ctx.font = "11" + FONT;
    ctx.fillStyle = "#9aa2b0";
    const onFloor = (text, x, z) => { cam.at(x, 0, z); write(text, cam.X, cam.Y, (X, Y) => ctx.fillText(text, X, Y)); };
    for (const l of model.rowLabels) onFloor(l.text, side * (model.cols / 2 + 0.75), l.row - (model.rows - 1) / 2);
    for (const l of model.colLabels) onFloor(l.text, l.col - (model.cols - 1) / 2, front * (model.rows / 2 + 0.75));
  }

  /* ---------- choosing a tower ---------- */
  function inside(p, ...c) {
    let sign = 0;
    for (let n = 0; n < c.length; n += 2) {
      const m = (n + 2) % c.length, cross = (c[m] - c[n]) * (p.y - c[n + 1]) - (c[m + 1] - c[n + 1]) * (p.x - c[n]);
      if (cross * sign < 0) return false;
      if (cross) sign = cross;
    }
    return true;
  }
  /** The nearest tower under this point, or -1. */
  function pick(p) {
    for (const w of [...towers].sort((a, b) => a.d - b.d)) {
      const { low: l, top: t } = w;
      if (inside(p, ...t) || (w.sideX && inside(p, l[0], l[1], l[2], l[3], t[2], t[3], t[0], t[1]))
        || (w.sideZ && inside(p, l[2], l[3], l[4], l[5], t[4], t[5], t[2], t[3]))) return w.i;
    }
    return -1;
  }
  function choose(i) {
    selected = i;
    stage.invalidate();
    onSelect(model.cells[i]);
  }

  host.tabIndex = 0;
  host.addEventListener("keydown", e => {
    const move = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!move || !model?.cells.length) return;
    e.preventDefault();
    if (selected < 0) return choose(model.cells.length - 1);
    const from = model.cells[selected];
    let col = from.col, row = from.row;
    for (let step = 0; step < 60; step++) {
      col += move[0]; row += move[1];
      const i = model.cells.findIndex(c => c.col === col && c.row === row);
      if (i >= 0) return choose(i);
    }
  });

  return { setData, setActive: stage.setActive };
}
