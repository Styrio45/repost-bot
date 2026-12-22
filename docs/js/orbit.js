// "Orbite du jour": the day as a 24 h dial around the logo. Each posting slot is a satellite
// with its status colour and its own shape. Falls back to a flat SVG dial without WebGL.
import { h, s, clear, paris, fmtTime, cleanTitle, reducedMotion } from "./util.js";
import { icon } from "./icons.js";
import { STATES, TONE_HEX } from "./slots.js";
import { loadThree, webglAvailable, createStage, radialTexture, spread } from "./stage.js";

const R = 3;
const angleOf = date => { const p = paris(date); return ((p.h + p.min / 60) / 24) * Math.PI * 2; };
const describe = sl => `${fmtTime(sl.at)}, ${STATES[sl.state].label}${cleanTitle(sl.title) ? ", " + cleanTitle(sl.title) : ""}`;

export function createOrbit(host, { onSelect }) {
  let slots = [], selected = null, impl = null, active = true;
  const api = {
    update(next) { slots = next; impl?.update(slots, selected); },
    select(key) { selected = key; impl?.update(slots, selected, true); },
    setActive(value) { active = value; impl?.setActive(value); },
  };
  (async () => {
    if (webglAvailable()) {
      try { impl = gl(await loadThree(), host, onSelect); } catch (e) { console.warn("3D indisponible :", e.message); }
    }
    if (!impl) { clear(host); impl = flat(host, onSelect); }
    host.dataset.mode = impl.mode;
    impl.update(slots, selected);
    impl.setActive(active);
  })();
  return api;
}

/* ================= three.js version ================= */
function gl(T, host, onSelect) {
  const labelBox = h("div", { class: "orbit-labels" });
  let items = [], selectedKey = null, next = null;
  const view = { az: 0, target: 0, el: 0.6, vel: 0, userUntil: 0, snapped: false };
  const stage = createStage(T, host, {
    onFrame, onResize: fit, continuous: () => true,
    onTap(p) {
      ray.setFromCamera(new T.Vector2(p.x, p.y), stage.camera);
      const hit = ray.intersectObjects(items.map(i => i.hit), false)[0];
      onSelect(hit ? hit.object.userData.key : null);
    },
    drag: {
      start() { view.vel = 0; view.userUntil = performance.now() + 9000; },
      move(dx, dy) {
        view.az += dx * 0.0065;
        view.vel = dx * 0.0065 * 30;
        view.el = Math.max(0.22, Math.min(1.25, view.el + dy * 0.004));
        view.userUntil = performance.now() + 9000;
        if (dy) fit();
      },
    },
  });
  host.append(labelBox);
  const { scene, camera } = stage;
  const ray = new T.Raycaster();
  const world = new T.Group();
  scene.add(world);
  scene.add(new T.AmbientLight(0xffffff, 1.2));
  const sun = new T.DirectionalLight(0xffffff, 1.6);
  sun.position.set(3, 6, 5);
  scene.add(sun);

  const glow = radialTexture(T, [[0, "rgba(255,255,255,1)"], [0.3, "rgba(255,255,255,.45)"], [1, "rgba(255,255,255,0)"]]);
  const floor = new T.Mesh(new T.CircleGeometry(4.8, 64), new T.MeshBasicMaterial({
    map: radialTexture(T, [[0, "rgba(90,155,245,.30)"], [0.55, "rgba(70,130,220,.08)"], [1, "rgba(0,0,0,0)"]]),
    transparent: true, depthWrite: false,
  }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.03;
  scene.add(floor);

  const lineMat = (opacity, color = 0xffffff) => new T.LineBasicMaterial({ color, transparent: true, opacity });
  const at = (a, radius = R, y = 0) => new T.Vector3(Math.sin(a) * radius, y, -Math.cos(a) * radius);
  const flatRing = (radius, tube, color, opacity, arc = Math.PI * 2) => {
    const g = new T.TorusGeometry(radius, tube, 6, Math.max(8, Math.round(160 * arc / (Math.PI * 2))), arc);
    g.rotateZ(-Math.PI / 2);
    g.rotateX(Math.PI / 2);                                   // arc starts at 0 h, turns clockwise
    return new T.Mesh(g, new T.MeshBasicMaterial({ color, transparent: true, opacity }));
  };
  world.add(flatRing(R, 0.012, 0xffffff, 0.3));
  const tickPoints = [];
  for (let i = 0; i < 96; i++) {
    const a = (i / 96) * Math.PI * 2, long = i % 4 === 0;
    const p1 = at(a, R - (long ? 0.19 : 0.08)), p2 = at(a, R - 0.03);
    tickPoints.push(p1.x, p1.y, p1.z, p2.x, p2.y, p2.z);
  }
  const tickGeo = new T.BufferGeometry();
  tickGeo.setAttribute("position", new T.Float32BufferAttribute(tickPoints, 3));
  world.add(new T.LineSegments(tickGeo, lineMat(0.32)));
  const dashPoints = [];
  for (let i = 0; i <= 128; i++) { const p = at((i / 128) * Math.PI * 2, 2.12); dashPoints.push(p.x, 0, p.z); }
  const dashGeo = new T.BufferGeometry();
  dashGeo.setAttribute("position", new T.Float32BufferAttribute(dashPoints, 3));
  const dashed = new T.Line(dashGeo, new T.LineDashedMaterial({ color: 0xffffff, dashSize: 0.42, gapSize: 0.16, transparent: true, opacity: 0.35 }));
  dashed.computeLineDistances();
  world.add(dashed);

  // "now": the elapsed part of the day, and a marker on the dial
  let elapsed = null, nowMinute = -1;
  const nowDot = new T.Mesh(new T.SphereGeometry(0.085, 16, 12), new T.MeshBasicMaterial({ color: 0xffffff }));
  const nowGlow = new T.Sprite(new T.SpriteMaterial({ map: glow, color: 0xffffff, transparent: true, opacity: 0.7, depthWrite: false, blending: T.AdditiveBlending }));
  nowGlow.scale.setScalar(0.6);
  const handGeo = new T.BufferGeometry();
  handGeo.setAttribute("position", new T.Float32BufferAttribute([0, 0, 0, 0, 0, 0], 3));
  const hand = new T.Line(handGeo, lineMat(0.5));
  world.add(nowDot, nowGlow, hand);
  function drawNow() {
    const now = new Date(), p = paris(now);
    if (p.h * 60 + p.min === nowMinute) return;
    nowMinute = p.h * 60 + p.min;
    const a = angleOf(now);
    if (elapsed) { world.remove(elapsed); elapsed.geometry.dispose(); }
    elapsed = flatRing(R, 0.035, 0x9ec8f7, 0.95, Math.max(0.01, a));
    world.add(elapsed);
    nowDot.position.copy(at(a));
    nowGlow.position.copy(nowDot.position);
    const from = at(a, 1.15), to = at(a, R - 0.1);
    hand.geometry.attributes.position.array.set([from.x, 0, from.z, to.x, 0, to.z]);
    hand.geometry.attributes.position.needsUpdate = true;
    hand.geometry.computeBoundingSphere();
  }

  // the logo medallion, always turned towards the viewer
  const medal = new T.Group();
  medal.position.y = 1.08;
  scene.add(medal);
  const rim = new T.Mesh(new T.CylinderGeometry(0.98, 0.98, 0.16, 72, 1, true),
    new T.MeshStandardMaterial({ color: 0xc9ced8, metalness: 0.55, roughness: 0.35 }));
  rim.rotation.x = Math.PI / 2;
  const faceMat = new T.MeshBasicMaterial({ color: 0x000000 });
  const face = new T.Mesh(new T.CircleGeometry(0.98, 72), faceMat);
  face.position.z = 0.081;
  const back = new T.Mesh(new T.CircleGeometry(0.98, 72), new T.MeshStandardMaterial({ color: 0x20252f }));
  back.rotation.y = Math.PI;
  back.position.z = -0.081;
  medal.add(rim, face, back);
  new T.TextureLoader().load("app-icon-512.png", texture => {
    texture.colorSpace = T.SRGBColorSpace;
    texture.anisotropy = 4;
    faceMat.map = texture;
    faceMat.color.set(0xffffff);
    faceMat.needsUpdate = true;
    stage.invalidate();
  });
  const aura = new T.Sprite(new T.SpriteMaterial({ map: glow, color: 0x6aa8f5, transparent: true, opacity: 0.22, depthWrite: false, blending: T.AdditiveBlending }));
  aura.scale.setScalar(3.6);
  aura.position.set(0, 1.08, -0.4);
  scene.add(aura);

  // stars
  const starPoints = [];
  let seed = 7;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 380; i++) {
    const u = rand() * 2 - 1, a = rand() * Math.PI * 2, r = 24 + rand() * 14, q = Math.sqrt(1 - u * u);
    starPoints.push(r * q * Math.cos(a), r * u, r * q * Math.sin(a));
  }
  const starGeo = new T.BufferGeometry();
  starGeo.setAttribute("position", new T.Float32BufferAttribute(starPoints, 3));
  const stars = new T.Points(starGeo, new T.PointsMaterial({ color: 0xaab6cc, size: 0.11, transparent: true, opacity: 0.75 }));
  scene.add(stars);

  // next post: a ring that expands on the ground
  const beacon = new T.Mesh(new T.RingGeometry(0.3, 0.36, 48), new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.6, depthWrite: false }));
  beacon.rotation.x = -Math.PI / 2;
  beacon.visible = false;
  world.add(beacon);

  function satellite(sl) {
    const tone = TONE_HEX[STATES[sl.state].tone];
    const group = new T.Group();
    group.position.copy(at(angleOf(sl.at)));
    const stem = new T.Mesh(new T.CylinderGeometry(0.012, 0.012, 0.55, 6), new T.MeshBasicMaterial({ color: tone, transparent: true, opacity: 0.5 }));
    stem.position.y = 0.28;
    const foot = new T.Mesh(new T.RingGeometry(0.17, 0.23, 32), new T.MeshBasicMaterial({ color: tone, transparent: true, opacity: 0.8 }));
    foot.rotation.x = -Math.PI / 2;
    const body = new T.Group();
    body.position.y = 0.7;
    const mat = new T.MeshStandardMaterial({ color: tone, emissive: tone, emissiveIntensity: 0.55, roughness: 0.35, metalness: 0.2 });
    const mesh = geometry => new T.Mesh(geometry, mat);
    let spin = null;
    switch (sl.state) {
      case "pending": case "scheduled": {
        const ring = mesh(new T.TorusGeometry(0.21, 0.035, 8, 40));
        body.add(ring, mesh(new T.SphereGeometry(0.075, 16, 12)));
        spin = ring;
        break;
      }
      case "working": case "due": case "handed": {
        spin = mesh(new T.TorusGeometry(0.3, 0.028, 8, 48));
        body.add(mesh(new T.SphereGeometry(0.17, 24, 16)), spin);
        break;
      }
      case "confirming": case "checking": {
        spin = new T.Group();
        for (const x of [-0.31, 0.31]) { const moon = mesh(new T.SphereGeometry(0.065, 12, 8)); moon.position.x = x; spin.add(moon); }
        body.add(mesh(new T.SphereGeometry(0.17, 24, 16)), spin);
        break;
      }
      case "retrying": spin = mesh(new T.OctahedronGeometry(0.25)); body.add(spin); break;
      case "failed": case "missed": { const cube = mesh(new T.BoxGeometry(0.3, 0.3, 0.3)); cube.rotation.set(0.5, 0.6, 0); body.add(cube); break; }
      case "skipped": case "sent": case "unknown": case "empty":
        body.add(new T.LineSegments(new T.EdgesGeometry(new T.IcosahedronGeometry(0.2)), lineMat(0.9, tone))); break;
      default: body.add(mesh(new T.SphereGeometry(0.2, 32, 20)));
    }
    const halo = new T.Sprite(new T.SpriteMaterial({ map: glow, color: tone, transparent: true, opacity: 0.5, depthWrite: false, blending: T.AdditiveBlending }));
    halo.scale.setScalar(1.15);
    body.add(halo);
    let outline = null;
    if (sl.key === selectedKey) {
      outline = new T.Mesh(new T.TorusGeometry(0.42, 0.012, 6, 48), new T.MeshBasicMaterial({ color: 0xffffff }));
      body.add(outline);
    }
    const hit = new T.Mesh(new T.SphereGeometry(0.42, 8, 6), new T.MeshBasicMaterial({ visible: false }));
    hit.position.y = 0.7;
    hit.userData.key = sl.key;
    group.add(stem, foot, body, hit);
    return { group, body, mat, halo, spin, outline, hit };
  }

  const dispose = object => object.traverse(o => {
    if (o.isSprite) { o.material.dispose(); return; }
    o.geometry?.dispose();
    for (const m of [].concat(o.material || [])) m.dispose();
  });

  function label(sl) {
    const st = STATES[sl.state];
    return h("button", {
      type: "button", class: `orbit-label tone-${st.tone}${st.blink ? " blinking" : ""}${sl.key === selectedKey ? " selected" : ""}`,
      "aria-label": describe(sl), onclick: () => onSelect(sl.key),
    }, icon(st.icon), h("b", null, fmtTime(sl.at)), h("span", null, st.short));
  }
  const hourLabels = [0, 6, 12, 18].map(hour => ({ hour, node: h("span", { class: "orbit-hour" }, `${hour} h`) }));
  const logoTop = new T.Vector3();

  function update(slots, selected, refocus) {
    selectedKey = selected;
    for (const it of items) { world.remove(it.group); dispose(it.group); }
    const now = Date.now();
    next = slots.find(sl => sl.at > now && ["pending", "scheduled"].includes(sl.state)) || null;
    items = slots.map(sl => {
      const it = satellite(sl);
      world.add(it.group);
      return { ...it, slot: sl, label: label(sl) };
    });
    labelBox.replaceChildren(...hourLabels.map(l => l.node), ...items.map(i => i.label));
    for (const it of items) { it.w = it.label.offsetWidth; it.h = it.label.offsetHeight; }
    beacon.visible = !!next;
    if (next) beacon.position.copy(at(angleOf(next.at), R, 0.01));
    const focus = slots.find(sl => sl.key === selected) || slots.find(sl => STATES[sl.state].blink) || next;
    // the focused slot (or the current time) comes to the front, a little to the right
    view.target = angleOf(focus ? focus.at : new Date()) - Math.PI + 0.32;
    if (refocus) view.userUntil = 0;
    if (!view.snapped && slots.length) { view.az = view.target; view.snapped = true; }
    nowMinute = -1;
    fit();
  }

  function fit() {
    if (!stage.width) return;
    const vHalf = (camera.fov * Math.PI) / 360, hHalf = Math.atan(Math.tan(vHalf) * camera.aspect);
    const sideways = (R + 0.42) / Math.tan(hHalf);
    const upright = (Math.sin(view.el) * (R + 0.3) + 1.25) / Math.tan(vHalf) + R * Math.cos(view.el) * 0.35;
    const distance = Math.max(sideways, upright) * 1.02;
    const lookY = 0.55;
    camera.position.set(0, Math.sin(view.el) * distance + lookY, Math.cos(view.el) * distance);
    camera.lookAt(0, lookY, 0);
    camera.updateMatrixWorld();
    stage.invalidate();
  }

  function placeLabels() {
    const placed = [], wp = new T.Vector3();
    for (const it of items) {
      it.body.getWorldPosition(wp);
      wp.y += 0.34;
      const p = stage.project(wp);
      const w = it.w || (it.w = it.label.offsetWidth), height = it.h || (it.h = it.label.offsetHeight);
      placed.push({ it, x: Math.max(w / 2 + 4, Math.min(stage.width - w / 2 - 4, p.x)), y: p.y - height / 2, w, h: height, depth: wp.distanceTo(camera.position) });
    }
    spread(placed);
    for (const p of placed) {
      p.it.label.style.transform = `translate(-50%, -50%) translate(${p.x.toFixed(1)}px, ${Math.max(p.h / 2 + 2, p.y).toFixed(1)}px)`;
      p.it.label.style.zIndex = String(100 - Math.round(p.depth * 4));
    }
    const c = stage.project(medal.position);
    const edge = stage.project(wp.setFromMatrixColumn(camera.matrixWorld, 0).multiplyScalar(0.98).add(medal.position));
    const radius = Math.hypot(edge.x - c.x, edge.y - c.y) + 8, depth = camera.position.distanceTo(medal.position);
    for (const l of hourLabels) {
      const a = (l.hour / 24) * Math.PI * 2;
      wp.copy(at(a, R + 0.36)).applyEuler(world.rotation);
      const behind = wp.distanceTo(camera.position) > depth;
      const q = stage.project(wp);
      l.node.style.visibility = behind && Math.hypot(q.x - c.x, q.y - c.y) < radius ? "hidden" : "";
      l.node.style.transform = `translate(-50%, -50%) translate(${q.x.toFixed(1)}px, ${q.y.toFixed(1)}px)`;
    }
  }

  function onFrame(t, dt) {
    const still = reducedMotion();
    let moving = false;
    if (performance.now() > view.userUntil) {
      const delta = Math.atan2(Math.sin(view.target - view.az), Math.cos(view.target - view.az));
      if (still) view.az = view.target;
      else { view.az += delta * Math.min(1, dt * 2.2); moving = Math.abs(delta) > 0.004; }
    } else if (Math.abs(view.vel) > 0.02 && !still) {
      view.az += view.vel * dt;
      view.vel *= Math.pow(0.02, dt);
      moving = true;
    }
    world.rotation.y = view.az + (still ? 0 : Math.sin(t * 0.3) * 0.045);
    drawNow();
    const pulse = still ? 1 : 0.5 + 0.5 * Math.cos((t * Math.PI * 2) / 1.15);
    for (const it of items) {
      const st = STATES[it.slot.state];
      if (st.blink) {
        it.mat.emissiveIntensity = 0.05 + pulse * 0.85;
        it.halo.material.opacity = 0.08 + pulse * 0.72;
        it.body.scale.setScalar(0.9 + pulse * 0.14);
      }
      if (it.spin && !still) {
        it.spin.rotation.y += dt * (st.blink ? 2.6 : 0.6);
        it.spin.rotation.x = it.slot.state === "working" || it.slot.state === "due" ? 1.1 : it.spin.rotation.x;
      }
      if (!still) it.body.position.y = 0.7 + Math.sin(t * 1.2 + it.group.position.x) * 0.04;
      it.outline?.lookAt(camera.position);
    }
    if (beacon.visible) {
      const k = still ? 0.3 : (t * 0.65) % 1;
      beacon.scale.setScalar(1 + k * 1.5);
      beacon.material.opacity = (1 - k) * 0.7;
    }
    medal.lookAt(camera.position);
    if (!still) {
      medal.rotateY(Math.sin(t * 0.55) * 0.2);
      medal.position.y = 1.08 + Math.sin(t * 0.9) * 0.04;
      stars.rotation.y = t * 0.006;
      dashed.rotation.y = -t * 0.05;
    }
    scene.updateMatrixWorld();
    camera.updateMatrixWorld();
    placeLabels();
    logoTop.copy(medal.position);
    return moving;
  }

  return { mode: "webgl", update, setActive: v => stage.setActive(v) };
}

/* ================= flat SVG version (no WebGL) ================= */
function flat(host, onSelect) {
  let timer = 0, last = [[], null];
  const polar = (a, r) => [Math.sin(a) * r, -Math.cos(a) * r];
  function update(slots, selected) {
    last = [slots, selected];
    const svg = s("svg", { viewBox: "-120 -112 240 224", class: "dial", role: "group", "aria-label": "Créneaux du jour sur 24 heures" });
    svg.append(s("circle", { r: 82, class: "dial-ring" }), s("circle", { r: 56, class: "dial-dash" }));
    for (let i = 0; i < 24; i++) {
      const a = (i / 24) * Math.PI * 2, [x1, y1] = polar(a, i % 6 ? 77 : 74), [x2, y2] = polar(a, 81);
      svg.append(s("line", { x1, y1, x2, y2, class: "dial-tick" }));
    }
    for (const hour of [0, 6, 12, 18]) {
      const [x, y] = polar((hour / 24) * Math.PI * 2, 66);
      svg.append(s("text", { x, y: y + 3, class: "dial-hour", "text-anchor": "middle" }, `${hour} h`));
    }
    const now = angleOf(new Date()), [ex, ey] = polar(now, 82);
    svg.append(s("path", { d: `M0,-82 A82,82 0 ${now > Math.PI ? 1 : 0} 1 ${ex},${ey}`, class: "dial-elapsed" }),
      s("line", { x1: polar(now, 44)[0], y1: polar(now, 44)[1], x2: ex, y2: ey, class: "dial-now" }),
      s("circle", { cx: ex, cy: ey, r: 3, class: "dial-now-dot" }),
      s("clipPath", { id: "dial-logo" }, s("circle", { r: 40 })),
      s("image", { href: "app-icon-512.png", x: -40, y: -40, width: 80, height: 80, "clip-path": "url(#dial-logo)" }),
      s("circle", { r: 40, class: "dial-ring" }));
    for (const sl of slots) {
      const st = STATES[sl.state], a = angleOf(sl.at), [x, y] = polar(a, 82), [tx, ty] = polar(a, 103);
      const glyph = icon(st.icon, "dial-ico");
      glyph.setAttribute("x", x - 7); glyph.setAttribute("y", y - 7); glyph.setAttribute("width", 14); glyph.setAttribute("height", 14);
      const g = s("g", {
        class: `dial-slot tone-${st.tone}${st.blink ? " blinking" : ""}${sl.key === selected ? " selected" : ""}`,
        tabindex: "0", role: "button", "aria-label": describe(sl),
        onclick: () => onSelect(sl.key), onkeydown: e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(sl.key); } },
      }, s("circle", { cx: x, cy: y, r: 11.5 }), glyph, s("text", { x: tx, y: ty + 3.5, "text-anchor": "middle" }, fmtTime(sl.at)));
      svg.append(g);
    }
    host.replaceChildren(svg);
  }
  return {
    mode: "flat", update,
    setActive(value) {
      clearInterval(timer);
      if (value) timer = setInterval(() => { if (!document.hidden) update(...last); }, 60_000);
    },
  };
}
