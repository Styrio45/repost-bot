// A small three.js stage: renders only when visible, ~30 fps when idle, capped pixel ratio,
// drag / tap / hover handling. Nothing is loaded if the device has no WebGL 2.
import { reducedMotion } from "./util.js";

let library;
export const loadThree = () => (library ||= import("../vendor/three-0.188.0.min.js"));

export function webglAvailable() {
  try {
    const gl = document.createElement("canvas").getContext("webgl2");
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
    return !!gl;
  } catch { return false; }
}

/** onFrame(seconds, dt) returns true while something still needs to move.
 *  continuous() keeps the loop running (ambient animation); it is ignored with reduced motion. */
export function createStage(T, host, { onFrame, onResize, onTap, onHover, drag, continuous = () => false }) {
  const canvas = document.createElement("canvas");
  canvas.className = "gl";
  canvas.setAttribute("aria-hidden", "true");
  host.prepend(canvas);
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  const coarse = matchMedia("(pointer: coarse)").matches;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, coarse ? 1.5 : 2));
  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(32, 1, 0.1, 500);

  let width = 0, height = 0, onScreen = true, active = true, lost = false;
  let raf = 0, last = 0, dirty = true, busy = false;

  const running = () => active && onScreen && !document.hidden && !lost && width > 0;
  const wake = () => { if (running() && !raf) raf = requestAnimationFrame(loop); };
  const invalidate = () => { dirty = true; wake(); };

  function loop(t) {
    raf = 0;
    if (!running()) return;
    if (!dirty && !busy && t - last < 30) { raf = requestAnimationFrame(loop); return; }
    const dt = last ? Math.min(0.1, (t - last) / 1000) : 1 / 60;
    last = t;
    dirty = false;
    busy = !!onFrame?.(t / 1000, dt);
    renderer.render(scene, camera);
    host.dataset.frames = String((+host.dataset.frames || 0) + 1);
    if (busy || dirty || (continuous() && !reducedMotion())) raf = requestAnimationFrame(loop);
  }

  function resize() {
    const w = host.clientWidth, h = host.clientHeight;
    if (!w || !h || (w === width && h === height)) return wake();
    width = w; height = h;
    renderer.setSize(w, h, false);
    renderer.setScissor(0, 0, w, h);         // Android clips to this box after a stay in the background
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    onResize?.(w, h);
    invalidate();
  }
  new ResizeObserver(resize).observe(host);
  new IntersectionObserver(([e]) => { onScreen = e.isIntersecting; wake(); }).observe(host);
  document.addEventListener("visibilitychange", wake);
  canvas.addEventListener("webglcontextlost", e => { e.preventDefault(); lost = true; });
  canvas.addEventListener("webglcontextrestored", () => { lost = false; invalidate(); });

  // pointer: horizontal drag turns the model, vertical touch swipes keep scrolling the page
  let press = null;
  const ndc = e => {
    const r = canvas.getBoundingClientRect();
    return { x: ((e.clientX - r.left) / r.width) * 2 - 1, y: -((e.clientY - r.top) / r.height) * 2 + 1 };
  };
  canvas.addEventListener("pointerdown", e => {
    if (e.button > 0) return;
    press = { x: e.clientX, y: e.clientY, lx: e.clientX, ly: e.clientY, moved: false };
    try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic events */ }
    drag?.start?.();
  });
  canvas.addEventListener("pointermove", e => {
    if (!press) { if (e.pointerType === "mouse") onHover?.(ndc(e)); return; }
    const dx = e.clientX - press.lx, dy = e.clientY - press.ly;
    press.lx = e.clientX; press.ly = e.clientY;
    if (Math.hypot(e.clientX - press.x, e.clientY - press.y) > 6) press.moved = true;
    if (press.moved) { drag?.move?.(dx, e.pointerType === "mouse" ? dy : 0); canvas.classList.add("dragging"); invalidate(); }
  });
  const release = e => {
    if (!press) return;
    if (!press.moved && e.type === "pointerup") onTap?.(ndc(e));
    press = null;
    canvas.classList.remove("dragging");
    drag?.end?.();
    invalidate();
  };
  canvas.addEventListener("pointerup", release);
  canvas.addEventListener("pointercancel", release);
  canvas.addEventListener("pointerleave", () => { if (!press) onHover?.(null); });

  const vector = new T.Vector3();
  return {
    canvas, renderer, scene, camera, invalidate, ndc,
    get width() { return width; },
    get height() { return height; },
    project(point) {
      vector.copy(point).project(camera);
      return { x: (vector.x + 1) / 2 * width, y: (1 - vector.y) / 2 * height, z: vector.z };
    },
    setActive(value) { active = value; if (value) { resize(); invalidate(); } },
    resize,
  };
}

/** A soft round gradient, used for glows and the floor light. */
export function radialTexture(T, stops) {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d"), grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  for (const [at, color] of stops) grad.addColorStop(at, color);
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  const texture = new T.CanvasTexture(c);
  texture.colorSpace = T.SRGBColorSpace;
  return texture;
}

/** Keep labels from covering each other: later ones move up. items: [{x, y, w, h}] */
export function spread(items) {
  const placed = [];
  for (const it of [...items].sort((a, b) => b.y - a.y)) {
    let guard = 0;
    while (guard++ < 8 && placed.some(p => Math.abs(p.x - it.x) < (p.w + it.w) / 2 && Math.abs(p.y - it.y) < (p.h + it.h) / 2 + 2)) it.y -= it.h * 0.6;
    placed.push(it);
  }
  return items;
}
