// A small 3D stage on a plain 2D canvas: no graphics library and no WebGL, so nothing can hang the graphics
// chip of a phone. It draws only when something moves, and rests a few seconds after you leave it alone.
import { reducedMotion } from "./util.js";

const TOUCH = matchMedia("(pointer: coarse)").matches;
const AWAKE = TOUCH ? 9000 : 30000, SETTLE = 1800;      // quiet movements after you arrive or touch, then they settle (ms)
const quality = { ratio: Math.min(window.devicePixelRatio || 1, 2), quiet: true };      // lowered on a slow phone, for every 3D
const dialogs = document.getElementsByTagName("dialog");
let scrolled = -1e9;
addEventListener("scroll", () => { scrolled = performance.now(); }, { passive: true, capture: true });

/** draw(ctx, seconds, dt, life) draws one picture and returns true while something must still move fast.
 *  life goes from 1 (awake) to 0 (at rest): it is the size of the quiet movements, which exist only if `quiet`.
 *  scenery(ctx) draws what stands still, on a canvas of its own behind: only after stage.changed(). */
export function createStage(host, { draw, scenery, onResize, onTap, onHover, drag, quiet = false }) {
  const surface = document.createElement("div");
  surface.className = "view3d";                            // your finger is followed here
  surface.setAttribute("aria-hidden", "true");
  const layer = () => {
    const canvas = surface.appendChild(document.createElement("canvas"));
    canvas.addEventListener("contextrestored", changed);
    return { canvas, ctx: canvas.getContext("2d") };
  };
  const behind = scenery && layer(), front = layer(), layers = [behind, front].filter(Boolean);
  host.prepend(surface);
  host.frames = 0;                                         // pictures drawn, read by the tests

  let width = 0, height = 0, ratio = 0, onScreen = false, active = true, press = null;
  let raf = 0, last = 0, awake = 0, dirty = true, stale = true, fast = false, counted = 0, late = 0;

  const seen = () => active && onScreen && width > 0 && !document.hidden && ![...dialogs].some(d => d.open);
  // one request at a time, whoever asks: two a picture would become four, eight… and freeze the phone
  const next = () => { if (!raf && seen()) raf = requestAnimationFrame(loop); };
  const invalidate = () => { dirty = true; next(); };
  function changed() { stale = true; invalidate(); }
  const wake = () => { awake = performance.now() + AWAKE; invalidate(); };

  function loop(t) {
    raf = 0;
    if (!seen()) return;
    if (!dirty && !fast && t - scrolled < 150) { last = t; return next(); }              // the page scrolls: it goes first
    const gap = t - last;
    if (!dirty && gap < (fast ? 10 : 30)) return next();     // 60 pictures a second under your finger, 30 for quiet movements
    if (gap < 400) follow(gap);
    if (ratio !== quality.ratio) fill();
    const left = quiet && quality.quiet && !reducedMotion() ? Math.min(1, Math.max(0, (awake - t) / SETTLE)) : 0;
    const life = left * left * (3 - 2 * left);
    last = t;
    dirty = false;
    clear(front.ctx);
    fast = !!draw(front.ctx, t / 1000, gap < 400 ? Math.min(0.1, gap / 1000) : 1 / 60, life);
    if (behind && stale) { clear(behind.ctx); scenery(behind.ctx); }
    stale = false;
    host.frames++;
    if (fast || dirty || life > 0) next();
  }

  /** A phone that cannot follow gets fewer points, then no quiet movements at all. */
  function follow(gap) {
    counted++;
    if (gap > (fast ? 45 : 65)) late++;
    if (counted < 24) return;
    if (late > 12) {
      if (quality.ratio > 1) quality.ratio = Math.max(1, quality.ratio - 0.5);
      else quality.quiet = false;
    }
    counted = late = 0;
  }

  function fill() {
    ratio = quality.ratio;
    stale = true;
    for (const { canvas } of layers) { canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio); }
  }
  function clear(ctx) {
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);
  }

  function resize() {
    const w = host.clientWidth, h = host.clientHeight;
    if (!w || !h || (w === width && h === height)) return;
    width = w; height = h;
    ratio = 0;                                             // filled again with the next picture
    onResize?.(w, h);
    invalidate();
  }
  new ResizeObserver(resize).observe(host);
  new IntersectionObserver(all => { onScreen = all[all.length - 1].isIntersecting; if (onScreen) wake(); }).observe(host);      // the last news counts
  document.addEventListener("visibilitychange", () => { if (!document.hidden) wake(); });
  document.addEventListener("close", wake, true);          // the window over the page is closed

  // your finger: sideways it turns the model, also when it starts on one of the times; up and down it scrolls the page
  const spot = e => { const r = surface.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  const hold = id => { try { host.setPointerCapture(id); } catch { /* synthetic events */ } };
  let turned = false;                                      // the click that ends a turn opens nothing
  host.addEventListener("pointerdown", e => {
    turned = false;
    if (e.button > 0 || !e.isPrimary) return;              // a second finger
    press = { id: e.pointerId, x: e.clientX, y: e.clientY, lx: e.clientX, ly: e.clientY, moved: false, button: !!e.target.closest("button") };
    if (!press.button) hold(e.pointerId);
    drag?.start?.();
    wake();
  });
  host.addEventListener("pointermove", e => {
    if (!press) { if (e.pointerType === "mouse") onHover?.(spot(e)); return; }
    if (e.pointerId !== press.id) return;
    const dx = e.clientX - press.lx, dy = e.clientY - press.ly;
    press.lx = e.clientX; press.ly = e.clientY;
    if (!press.moved && Math.hypot(e.clientX - press.x, e.clientY - press.y) > 6) {
      press.moved = turned = true;
      hold(e.pointerId);
      surface.classList.add("dragging");
    }
    if (press.moved) { drag?.move?.(dx, e.pointerType === "mouse" ? dy : 0); wake(); }
  });
  const release = e => {
    if (e.pointerId !== press?.id) return;
    if (!press.moved && !press.button && e.type === "pointerup") onTap?.(spot(e));
    press = null;
    surface.classList.remove("dragging");
    drag?.end?.();
    wake();
  };
  host.addEventListener("pointerup", release);
  host.addEventListener("pointercancel", release);
  host.addEventListener("pointerleave", () => { if (!press) onHover?.(null); });
  host.addEventListener("click", e => { if (turned) { e.stopPropagation(); e.preventDefault(); } turned = false; }, true);

  return {
    surface, invalidate, changed, wake,
    get ratio() { return ratio; },
    get width() { return width; },
    get height() { return height; },
    get held() { return !!press?.moved; },
    setActive(value) {
      active = value;
      if (value) return wake();
      cancelAnimationFrame(raf);                           // another tab: no work, and the memory is given back
      raf = ratio = 0;
      for (const { canvas } of layers) canvas.width = canvas.height = 0;
    },
  };
}

/** Looks at the point `height` above the middle of the floor, from `far` away: az turns around it, el is how high. */
export class Camera {
  constructor(degrees) { this.half = Math.tan((degrees * Math.PI) / 360); }
  size(width, height) {
    this.midX = width / 2; this.midY = height / 2;
    this.wide = this.half * (width / height);              // half of what is seen one unit away, sideways
    this.f = this.midY / this.half;
  }
  aim(az, el, far, height) {
    this.sinA = Math.sin(az); this.cosA = Math.cos(az);
    this.sinE = Math.sin(el); this.cosE = Math.cos(el);
    this.far = far; this.height = height;
  }
  /** Where a point is on the canvas: X, Y, its distance D and the pixels per unit there S. */
  at(x, y, z) {
    const side = x * this.cosA - z * this.sinA, toward = x * this.sinA + z * this.cosA, up = y - this.height;
    this.D = this.far - toward * this.cosE - up * this.sinE;
    this.S = this.f / this.D;
    this.X = this.midX + side * this.S;
    this.Y = this.midY - (up * this.cosE - toward * this.sinE) * this.S;
    return this;
  }
}

/* ---------- colours, and small pictures drawn once then used many times ---------- */
const parts = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
/** Between two colours (#rrggbb): 0 = the first, 1 = the second. */
export function mix(from, to, k) {
  const a = parts(from), b = parts(to);
  return "#" + a.map((v, i) => Math.round(v + (b[i] - v) * k).toString(16).padStart(2, "0")).join("");
}
export const fade = (hex, alpha) => `rgba(${parts(hex)},${alpha})`;

export function picture(size, paint) {
  const c = document.createElement("canvas");
  c.width = c.height = size;
  paint(c.getContext("2d"), size);
  return c;
}
const sprites = new Map();
const sprite = (name, size, paint) => sprites.get(name) || sprites.set(name, picture(size, paint)).get(name);
function radial(g, n, x, y, r, stops) {
  const grad = g.createRadialGradient(x * n, y * n, 0, x * n, y * n, r * n);
  stops.forEach(([at, color]) => grad.addColorStop(at, color));
  return grad;
}
/** A soft round light. */
export const glow = hex => sprite("glow" + hex, 96, (g, n) => {
  g.fillStyle = radial(g, n, 0.5, 0.5, 0.5, [[0, fade(hex, 1)], [0.3, fade(hex, 0.45)], [0.65, fade(hex, 0.1)], [1, fade(hex, 0)]]);
  g.fillRect(0, 0, n, n);
});
/** A shiny ball. */
export const ball = hex => sprite("ball" + hex, 72, (g, n) => {
  g.fillStyle = radial(g, n, 0.62, 0.32, 0.72, [[0, mix(hex, "#ffffff", 0.72)], [0.16, mix(hex, "#ffffff", 0.3)], [0.5, hex], [1, mix(hex, "#000000", 0.42)]]);
  g.beginPath();
  g.arc(n / 2, n / 2, n / 2 - 1, 0, Math.PI * 2);
  g.fill();
});
/** The same in its light, 3.1 times as wide: one picture instead of two. */
export const lamp = hex => sprite("lamp" + hex, 160, (g, n) => {
  g.globalAlpha = 0.52;
  g.drawImage(glow(hex), 0, 0, n, n);
  g.globalAlpha = 1;
  const r = n / 6.2;
  g.drawImage(ball(hex), n / 2 - r, n / 2 - r, r * 2, r * 2);
});
