// "Relief": values as 3D towers (days as a calendar, or one tower per video). Drag to turn,
// tap a tower for details. Without WebGL: a plain column chart.
import { h, clear, compact, reducedMotion } from "./util.js";
import { loadThree, webglAvailable, createStage } from "./stage.js";
import { barChart } from "./charts.js";

const RAMP = ["#1c5cab", "#2370cd", "#338ced", "#6aabf1", "#b6d5f8"];   // one hue, more = lighter

/** model: {cells:[{v, col, row, title, short}], cols, rows, colLabels, rowLabels, unit, label} */
export function createSkyline(host, { onSelect }) {
  let model = null, impl = null, active = true;
  (async () => {
    if (webglAvailable()) {
      try { impl = gl(await loadThree(), host, onSelect); } catch (e) { console.warn("3D indisponible :", e.message); }
    }
    if (!impl) { clear(host); impl = flat(host, onSelect); }
    host.dataset.mode = impl.mode;
    if (model) impl.setData(model);
    impl.setActive(active);
  })();
  return {
    setData(next) { model = next; impl?.setData(next); },
    setActive(value) { active = value; impl?.setActive(value); },
  };
}

function flat(host, onSelect) {
  const box = h("div", { class: "chart" });
  host.append(box);
  return {
    mode: "flat",
    setData(m) {
      barChart(box, {
        bars: m.cells.map(c => ({ x: c.short, title: c.title, v: c.v })), unit: m.unit, label: m.label,
        onPick: i => onSelect(m.cells[i]),
      });
    },
    setActive() {},
  };
}

function gl(T, host, onSelect) {
  const labelBox = h("div", { class: "sky-labels" });
  let model = null, mesh = null, floor = null, lines = null;
  let selected = -1, hovered = -1, progress = 1, max = 1, peak = -1;
  const HEIGHT = 3.4;
  const view = { az: 0.48, el: 0.66, vel: 0 };
  const stage = createStage(T, host, {
    onFrame, onResize: () => fit(), onTap(p) { const i = pick(p); if (i >= 0) choose(i); },
    onHover(p) {
      const i = p ? pick(p) : -1;
      if (i === hovered) return;
      hovered = i;
      stage.surface.style.cursor = i >= 0 ? "pointer" : "";
      paint();
      stage.invalidate();
    },
    drag: {
      start() { view.vel = 0; },
      move(dx, dy) {
        view.az += dx * 0.008;
        view.vel = dx * 0.008 * 30;
        view.el = Math.max(0.25, Math.min(1.45, view.el + dy * 0.005));
        fit();
      },
    },
  });
  host.append(labelBox);
  const { scene, camera } = stage;
  scene.add(new T.AmbientLight(0xffffff, 1.35));
  const sun = new T.DirectionalLight(0xffffff, 1.9);
  sun.position.set(4, 8, 6);
  scene.add(sun);
  const ray = new T.Raycaster();
  const dummy = new T.Object3D();
  const ramp = RAMP.map(c => new T.Color(c));
  const zero = new T.Color("#2a3140"), white = new T.Color("#ffffff");
  const colour = k => {
    if (k <= 0) return zero;
    const x = Math.min(1, k) * (ramp.length - 1), i = Math.min(ramp.length - 2, Math.floor(x));
    return ramp[i].clone().lerp(ramp[i + 1], x - i);
  };

  const spot = c => [c.col - (model.cols - 1) / 2, c.row - (model.rows - 1) / 2];
  const tall = v => (v > 0 ? 0.14 + (v / max) * HEIGHT : 0.05);

  function build() {
    if (!mesh) return;
    model.cells.forEach((c, i) => {
      const delay = (c.col / Math.max(1, model.cols)) * 0.5;
      const k = Math.min(1, Math.max(0, progress * 1.5 - delay)), ease = 1 - Math.pow(1 - k, 3);
      const [x, z] = spot(c);
      dummy.position.set(x, 0, z);
      dummy.scale.set(1, Math.max(0.03, tall(c.v) * ease), 1);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
    mesh.computeBoundingBox();
  }

  function paint() {
    if (!mesh) return;
    model.cells.forEach((c, i) => {
      const base = colour(c.v / max);
      mesh.setColorAt(i, i === selected ? white : i === hovered ? base.clone().lerp(white, 0.35) : base);
    });
    mesh.instanceColor.needsUpdate = true;
  }

  function remove(object) {
    if (!object) return;
    scene.remove(object);
    object.geometry.dispose();
    object.material.dispose();
    object.dispose?.();
  }

  function setData(next) {
    model = next;
    remove(mesh); remove(floor); remove(lines);
    mesh = floor = lines = null;
    selected = hovered = -1;
    labelBox.replaceChildren();
    if (!model.cells.length) { stage.invalidate(); return; }
    max = Math.max(1, ...model.cells.map(c => c.v || 0));
    peak = model.cells.reduce((best, c, i) => ((c.v || 0) > (model.cells[best].v || 0) ? i : best), 0);
    const box = new T.BoxGeometry(0.74, 1, 0.74);
    box.translate(0, 0.5, 0);
    mesh = new T.InstancedMesh(box, new T.MeshLambertMaterial({ color: 0xffffff }), model.cells.length);
    scene.add(mesh);
    floor = new T.Mesh(new T.PlaneGeometry(model.cols + 0.5, model.rows + 0.5),
      new T.MeshBasicMaterial({ color: 0x8fb4e8, transparent: true, opacity: 0.06, depthWrite: false }));
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -0.01;
    scene.add(floor);
    const w = (model.cols + 0.5) / 2, d = (model.rows + 0.5) / 2;
    const edge = [-w, 0, -d, w, 0, -d, w, 0, -d, w, 0, d, w, 0, d, -w, 0, d, -w, 0, d, -w, 0, -d];
    const geo = new T.BufferGeometry();
    geo.setAttribute("position", new T.Float32BufferAttribute(edge, 3));
    lines = new T.LineSegments(geo, new T.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.18 }));
    scene.add(lines);
    progress = reducedMotion() ? 1 : 0;
    build();
    paint();
    fit();
  }

  /** Back the camera off until the whole model fits, whatever the angle and screen. */
  function fit() {
    if (!model || !stage.width) return;
    const hx = model.cols / 2 + 0.9, hz = model.rows / 2 + 0.9;
    const corners = [];
    for (const x of [-hx, hx]) for (const y of [0, HEIGHT + 0.5]) for (const z of [-hz, hz]) corners.push(new T.Vector3(x, y, z));
    const target = new T.Vector3(0, HEIGHT * 0.22, 0);
    let distance = 30;
    const place = () => {
      camera.position.set(Math.cos(view.el) * Math.sin(view.az) * distance, Math.sin(view.el) * distance, Math.cos(view.el) * Math.cos(view.az) * distance).add(target);
      camera.lookAt(target);
      camera.updateMatrixWorld();
    };
    for (let i = 0; i < 4; i++) {
      place();
      let extent = 0.01;
      for (const c of corners) { const p = c.clone().project(camera); extent = Math.max(extent, Math.abs(p.x) / 0.94, Math.abs(p.y) / 0.88); }
      distance *= extent;
    }
    place();
    stage.invalidate();
  }

  function labels() {
    if (!model || !mesh) return;
    const list = [], front = Math.cos(view.az) >= 0 ? 1 : -1, side = Math.sin(view.az) >= 0 ? 1 : -1;
    const add = (key, text, x, y, z, cls) => {
      const p = stage.project(new T.Vector3(x, y, z));
      list.push({ key, text, x: p.x, y: p.y, cls });
    };
    for (const i of new Set([selected, peak])) {
      if (i < 0 || !model.cells[i].v) continue;
      const c = model.cells[i], [x, z] = spot(c);
      add("v" + i, compact(c.v), x, tall(c.v) + 0.45, z, i === selected ? "val selected" : "val");
    }
    for (const l of model.rowLabels) add("r" + l.row, l.text, side * (model.cols / 2 + 0.75), 0, l.row - (model.rows - 1) / 2, "row");
    for (const l of model.colLabels) add("c" + l.col, l.text, l.col - (model.cols - 1) / 2, 0, front * (model.rows / 2 + 0.75), "col");
    const existing = new Map([...labelBox.children].map(n => [n.dataset.key, n]));
    const placed = [];
    for (const it of list) {
      let node = existing.get(it.key);
      if (!node) { node = h("span", { dataset: { key: it.key } }); labelBox.append(node); }
      existing.delete(it.key);
      if (node.textContent !== it.text) node.textContent = it.text;
      node.className = "sky-label " + it.cls;
      const w = it.text.length * 6.5 + 8;
      const clash = placed.some(p => Math.abs(p.x - it.x) < (p.w + w) / 2 && Math.abs(p.y - it.y) < 14);
      node.hidden = clash;
      if (!clash) placed.push({ x: it.x, y: it.y, w });
      node.style.transform = `translate(-50%, -50%) translate(${it.x.toFixed(1)}px, ${it.y.toFixed(1)}px)`;
    }
    for (const node of existing.values()) node.remove();
  }

  function onFrame(t, dt) {
    let moving = false;
    if (model && mesh && progress < 1) { progress = Math.min(1, progress + dt / 0.9); build(); moving = true; }
    if (Math.abs(view.vel) > 0.03 && !reducedMotion() && !stage.surface.classList.contains("dragging")) {
      view.az += view.vel * dt;
      view.vel *= Math.pow(0.03, dt);
      fit();
      moving = true;
    }
    labels();
    return moving;
  }

  function pick(p) {
    if (!mesh) return -1;
    ray.setFromCamera(new T.Vector2(p.x, p.y), camera);
    const hit = ray.intersectObject(mesh, false)[0];
    return hit ? hit.instanceId : -1;
  }
  function choose(i) {
    selected = i;
    paint();
    stage.invalidate();
    onSelect(model.cells[i]);
  }

  // keyboard: arrows walk the towers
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

  return { mode: "webgl", setData, setActive: v => stage.setActive(v) };
}
