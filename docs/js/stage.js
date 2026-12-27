// A small three.js stage: renders only when visible, ~30 fps when idle, capped pixel ratio,
// drag / tap / hover handling. Nothing is loaded if the device has no WebGL 2.
import { reducedMotion } from "./util.js";

let library;
export const loadThree = () => (library ||= import("../vendor/three-0.188.0.min.js"));

// One WebGL context for the whole app: its canvas moves to the 3D view you are looking at.
// With one per view, Android mixed them up: a view came back cut to the size of another one.
let gpu = null;                              // {canvas, context, renderer, view}

export function webglAvailable() {
  if (!gpu) {
    gpu = { canvas: document.createElement("canvas") };
    try { gpu.context = gpu.canvas.getContext("webgl2", { antialias: true, powerPreference: "low-power" }); } catch { /* none */ }
  }
  return !!gpu.context;
}

function sharedRenderer(T) {
  if (!gpu.renderer) {
    gpu.renderer = new T.WebGLRenderer({ canvas: gpu.canvas, context: gpu.context, antialias: true, alpha: true });
    const coarse = matchMedia("(pointer: coarse)").matches;
    gpu.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, coarse ? 1.5 : 2));
  }
  return gpu.renderer;
}

/** onFrame(seconds, dt) returns true while something still needs to move.
 *  continuous() keeps the loop running (ambient animation); it is ignored with reduced motion. */
export function createStage(T, host, { onFrame, onResize, onTap, onHover, drag, continuous = () => false }) {
  const renderer = sharedRenderer(T), { canvas } = gpu;
  const surface = document.createElement("div");           // your finger is followed here
  surface.className = "gl";
  surface.setAttribute("aria-hidden", "true");
  host.prepend(surface);
  const scene = new T.Scene();
  const camera = new T.PerspectiveCamera(32, 1, 0.1, 500);

  let width = 0, height = 0, onScreen = true, active = true, lost = false;
  let raf = 0, last = 0, dirty = true, busy = false;

  const running = () => active && onScreen && !document.hidden && !lost && width > 0;
  const wake = () => { if (running() && !raf) raf = requestAnimationFrame(loop); };
  const invalidate = () => { dirty = true; wake(); };

  function fill() {                          // the canvas is here, at the size of this view
    renderer.setSize(width, height, false);
    renderer.setScissor(0, 0, width, height);
  }

  function loop(t) {
    raf = 0;
    if (!running()) return;
    if (gpu.view !== host) { gpu.view = host; surface.append(canvas); fill(); dirty = true; }
    if (!dirty && !busy && t - last < 30) { raf = requestAnimationFrame(loop); return; }
    const dt = last ? Math.min(0.1, (t - last) / 1000) : 1 / 60;
    last = t;
    dirty = false;
    busy = !!onFrame?.(t / 1000, dt);
    renderer.render(scene, camera);
    host.dataset.frames = String((+host.dataset.frames || 0) + 1);
    // through wake(): onFrame may have asked already, and two requests a picture become four, eight… thousands
    if (busy || dirty || (continuous() && !reducedMotion())) wake();
  }

  function resize() {
    const w = host.clientWidth, h = host.clientHeight;
    if (!w || !h || (w === width && h === height)) return wake();
    width = w; height = h;
    if (gpu.view === host) fill();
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
    const r = surface.getBoundingClientRect();
    return { x: ((e.clientX - r.left) / r.width) * 2 - 1, y: -((e.clientY - r.top) / r.height) * 2 + 1 };
  };
  surface.addEventListener("pointerdown", e => {
    if (e.button > 0) return;
    press = { x: e.clientX, y: e.clientY, lx: e.clientX, ly: e.clientY, moved: false };
    try { surface.setPointerCapture(e.pointerId); } catch { /* synthetic events */ }
    drag?.start?.();
  });
  surface.addEventListener("pointermove", e => {
    if (!press) { if (e.pointerType === "mouse") onHover?.(ndc(e)); return; }
    const dx = e.clientX - press.lx, dy = e.clientY - press.ly;
    press.lx = e.clientX; press.ly = e.clientY;
    if (Math.hypot(e.clientX - press.x, e.clientY - press.y) > 6) press.moved = true;
    if (press.moved) { drag?.move?.(dx, e.pointerType === "mouse" ? dy : 0); surface.classList.add("dragging"); invalidate(); }
  });
  const release = e => {
    if (!press) return;
    if (!press.moved && e.type === "pointerup") onTap?.(ndc(e));
    press = null;
    surface.classList.remove("dragging");
    drag?.end?.();
    invalidate();
  };
  surface.addEventListener("pointerup", release);
  surface.addEventListener("pointercancel", release);
  surface.addEventListener("pointerleave", () => { if (!press) onHover?.(null); });

  const vector = new T.Vector3();
  return {
    surface, scene, camera, invalidate,
    get width() { return width; },
    get height() { return height; },
    project(point) {
      vector.copy(point).project(camera);
      return { x: (vector.x + 1) / 2 * width, y: (1 - vector.y) / 2 * height, z: vector.z };
    },
    setActive(value) { active = value; if (value) { resize(); invalidate(); } },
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
