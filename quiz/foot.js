// The football side: stadiums, a street, a tactics board, a beach and shirts, all drawn here. No photo, no badge.
SKINS.foot = show => {
  const STAND = {   // the same stadium on another evening
    night: { sky: ["#02100c", "#06281b", "#0a3b25", "#04160e"], hue: 110, dim: "2,16,12", spark: "200,255,225", grass: ["#0f6a37", "#15803f"], veil: "3,24,14", beam: "205,255,226", ink: "#04130c", panel: "4,18,12", title: "#f8e14b", wipe: ["#f8e14b", "#06281b"] },
    gold: { sky: ["#0e0803", "#2b1a07", "#543510", "#170d04"], hue: 24, dim: "16,9,3", spark: "255,224,150", grass: ["#31521c", "#3f6726"], veil: "24,14,4", beam: "255,214,130", ink: "#150c02", panel: "22,13,4", title: "#ffd45a", wipe: ["#ffd45a", "#2b1a07"], falls: "gold" },
    ice: { sky: ["#030a1f", "#0a2557", "#17478f", "#071633"], hue: 200, dim: "4,14,38", spark: "210,235,255", grass: ["#5d8fc4", "#79a8d6"], veil: "6,22,54", beam: "200,228,255", ink: "#030d22", panel: "5,17,42", title: "#8fe3ff", wipe: ["#8fe3ff", "#0a2557"], falls: "snow" },
    flare: { sky: ["#16040a", "#450a18", "#75142a", "#1f060c"], hue: 340, dim: "22,5,10", spark: "255,205,190", grass: ["#14582f", "#1a6d3a"], veil: "28,6,12", beam: "255,170,160", ink: "#1a0409", panel: "26,6,13", title: "#ffb35c", wipe: ["#ff5a4a", "#2c0710"], falls: "smoke" },
  };
  const OTHER = {
    street: { draw: street, ink: "#130b07", panel: "16,11,9", title: "#ff9d2e", wipe: ["#ff9d2e", "#1b1310"], font: "Bungee" },
    board: { draw: board, ink: "#0d2117", panel: "10,30,21", title: "#ffe27a", wipe: ["#f4f1e6", "#17392a"], font: "Permanent Marker" },
    beach: { draw: beach, ink: "#2a0c33", panel: "42,12,51", title: "#ffe66b", wipe: ["#ffe66b", "#4b1657"] },
    arcade: { draw: arcade, ink: "#0b0220", panel: "14,4,38", title: "#38f2ff", wipe: ["#ff3fb4", "#12052e"], font: "Bungee" },
  };
  const look = STAND[show.look] ? { draw: t => stadium(t, STAND[show.look]), ...STAND[show.look] } : OTHER[show.look] || OTHER.street, big = look.font || "Anton", tall = look.font ? .74 : 1;
  const glass = a => `rgba(${look.panel},${a})`, haze = `${look.ink}`;

  function falls(t, kind) {
    const q = seeded(9);
    if (kind === "snow") for (let i = 0; i < 130; i++) { const d = .4 + q(), x = (q() * (W + 200) + Math.sin(t * (.6 + q()) + i) * 40) % (W + 200) - 60, y = (q() * H + t * 190 * d) % (H + 80) - 40; g.fillStyle = `rgba(255,255,255,${.35 + q() * .5})`; g.beginPath(); g.arc(x, y, 2.5 + 4.5 * d * q(), 0, TAU); g.fill(); }
    if (kind === "gold") for (let i = 0; i < 80; i++) { const x = q() * W + Math.sin(t * 1.4 + i) * 34, y = (q() * H + t * (110 + q() * 150)) % (H + 80) - 40, z = 8 + q() * 13; g.save(); g.translate(x, y); g.rotate(t * (q() * 5 - 2.5) + i); g.fillStyle = ["#ffd45a", "#fff2c2", "#d99a22"][i % 3]; g.globalAlpha = .55 + q() * .4; g.fillRect(-z / 2, -z / 4 * Math.abs(Math.cos(t * 5 + i)), z, z / 2); g.restore(); }
    if (kind === "smoke") for (let i = 0; i < 12; i++) { const k = (q() + t * .055 * (1 + q())) % 1, x = q() * W + Math.sin(t * .5 + i) * 60, y = 1080 - k * 800, r = 170 + k * 320; g.fillStyle = ball([[0, `rgba(255,${80 + q() * 60},70,${.2 * (1 - k)})`], [1, "rgba(255,80,70,0)"]], x, y, r); g.fillRect(x - r, y - r, 2 * r, 2 * r); }
  }
  function stadium(t, p) {
    all(fade([[0, p.sky[0]], [.35, p.sky[1]], [.62, p.sky[2]], [1, p.sky[3]]], 0, 0, 0, H));
    g.drawImage(layer("crowd", W + 120, 700, c => { const r = seeded(7); for (let i = 0; i < 5200; i++) { const y = 80 + r() * 600, d = .35 + y / 900; c.fillStyle = `hsla(${p.hue + r() * 60},${20 + r() * 40}%,${16 + r() * 26}%,${.35 + r() * .4})`; c.beginPath(); c.arc(r() * (W + 120), y, 3.4 * d + r() * 2, 0, TAU); c.fill(); }
      const f = c.createLinearGradient(0, 0, 0, 700); f.addColorStop(0, `rgba(${p.dim},1)`); f.addColorStop(.35, `rgba(${p.dim},.25)`); f.addColorStop(1, `rgba(${p.dim},.55)`); c.fillStyle = f; c.fillRect(0, 0, W + 120, 700); }), -60, 380 + Math.sin(t * 5) * 3);
    const r = seeded(21 + Math.floor(t * 9)); g.save(); g.globalCompositeOperation = "lighter"; for (let i = 0; i < 16; i++) { const x = r() * W, y = 470 + r() * 560, s = 10 + r() * 26; g.fillStyle = ball([[0, "rgba(255,255,255,.85)"], [.25, `rgba(${p.spark},.35)`], [1, "rgba(0,0,0,0)"]], x, y, s); g.fillRect(x - s, y - s, 2 * s, 2 * s); } g.restore();
    // the grass goes by under us
    const top = 1090, go = (t * .55) % 1; g.save(); g.beginPath(); g.rect(-60, top, W + 120, H - top + 60); g.clip(); g.fillStyle = p.grass[0]; g.fillRect(-60, top, W + 120, H);
    for (let i = -1; i < 14; i++) { const y = k => top + (H - top + 80) * (k / 12) ** 2.1, a = Math.max(0, i + go * 2 - 1), b = Math.max(0, i + go * 2); if (i % 2) { g.fillStyle = p.grass[1]; g.fillRect(-60, y(a), W + 120, y(b) - y(a)); } }
    g.strokeStyle = "rgba(255,255,255,.5)"; g.lineWidth = 7; g.beginPath(); g.ellipse(W / 2, 1470, 430, 150, 0, 0, TAU); g.stroke(); g.lineWidth = 5; g.beginPath(); g.moveTo(-60, 1470); g.lineTo(W + 60, 1470); g.stroke();
    g.fillStyle = fade([[0, `rgba(${p.veil},.92)`], [.3, `rgba(${p.veil},.3)`], [1, `rgba(${p.veil},.88)`]], 0, top, 0, H); g.fillRect(-60, top, W + 120, H); g.restore();
    g.save(); g.globalCompositeOperation = "lighter";
    for (const s of [-1, 1]) { const x = W / 2 + s * 455, y = 120; for (let i = 0; i < 3; i++) { const a = s * (.5 + i * .19 + .05 * Math.sin(t * 1.1 + i)); g.save(); g.translate(x, y); g.rotate(a); g.fillStyle = fade([[0, `rgba(${p.beam},.21)`], [1, `rgba(${p.beam},0)`]], 0, 0, 0, 1350); path([-14, 0], [14, 0], [150, 1350], [-150, 1350]); g.fill(); g.restore(); }
      g.fillStyle = ball([[0, "rgba(255,255,255,.95)"], [.12, `rgba(${p.beam},.55)`], [1, "rgba(0,0,0,0)"]], x, y, 330); g.fillRect(x - 330, y - 330, 660, 660); }
    const q = seeded(5); for (let i = 0; i < 46; i++) { const x = (q() * W + t * (12 + q() * 26)) % W, y = (q() * H - t * (22 + q() * 40) + 9 * H) % H; g.fillStyle = `rgba(${p.spark},${.1 + q() * .3})`; g.beginPath(); g.arc(x, y, 1.5 + q() * 3, 0, TAU); g.fill(); } g.restore();
    falls(t, p.falls);
    for (const s of [-1, 1]) for (let i = 0; i < 12; i++) { g.fillStyle = "#fffef4"; g.beginPath(); g.arc(W / 2 + s * 455 + (i % 4 - 1.5) * 44, 78 + Math.floor(i / 4) * 42, 14, 0, TAU); g.fill(); }
  }
  /** A goal painted on a brick wall, under a street lamp. */
  function street(t) {
    g.drawImage(layer("wall", W + 120, H + 120, c => {
      const r = seeded(3), h = 50, w = 132; c.fillStyle = "#1d1410"; c.fillRect(0, 0, W + 120, H + 120);
      for (let y = 0, k = 0; y < 1330; y += h, k++) for (let x = k % 2 ? -w / 2 : 0; x < W + 120; x += w) { c.fillStyle = `hsl(${10 + r() * 10},${34 + r() * 16}%,${17 + r() * 10}%)`; c.fillRect(x + 3, y + 3, w - 6, h - 6); c.fillStyle = "rgba(255,255,255,.05)"; c.fillRect(x + 3, y + 3, w - 6, 5); }
      c.strokeStyle = "rgba(240,238,230,.62)"; c.lineWidth = 22; c.lineJoin = "round"; c.beginPath(); c.moveTo(150, 1330); c.lineTo(150, 300); c.lineTo(1050, 300); c.lineTo(1050, 1330); c.stroke();          // the painted goal, worn by the shots
      for (let i = 0; i < 2600; i++) { c.fillStyle = `hsla(12,38%,${14 + r() * 8}%,${.3 + r() * .5})`; const side_ = r() * 3; const [x, y] = side_ < 1 ? [138 + r() * 26, 300 + r() * 1030] : side_ < 2 ? [1038 + r() * 26, 300 + r() * 1030] : [150 + r() * 900, 288 + r() * 26]; c.fillRect(x, y, 2 + r() * 8, 2 + r() * 7); }
      c.fillStyle = "#26272b"; c.fillRect(0, 1330, W + 120, 800); for (let i = 0; i < 9000; i++) { const v = 30 + r() * 46; c.fillStyle = `rgba(${v},${v},${v + 5},.7)`; c.fillRect(r() * (W + 120), 1332 + r() * 710, 2 + r() * 4, 2 + r() * 2); }
      c.fillStyle = "rgba(0,0,0,.55)"; c.fillRect(0, 1318, W + 120, 14); c.strokeStyle = "rgba(255,210,90,.75)"; c.lineWidth = 16; c.beginPath(); c.moveTo(-20, 1560); c.lineTo(W + 140, 1560); c.stroke();
      const v = c.createRadialGradient(600, 820, 260, 600, 900, 1250); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(5,3,8,.9)"); c.fillStyle = v; c.fillRect(0, 0, W + 120, H + 120);
    }), -60, -60);
    const blink = Math.sin(t * 7) > .97 ? .6 : 1; g.save(); g.globalCompositeOperation = "lighter"; g.globalAlpha = blink; g.fillStyle = fade([[0, "rgba(255,198,110,.42)"], [.7, "rgba(255,190,100,.1)"], [1, "rgba(255,190,100,0)"]], 0, -40, 0, 1500); path([W / 2 - 60, -60], [W / 2 + 60, -60], [W + 180, 1560], [-180, 1560]); g.fill();
    g.fillStyle = ball([[0, "rgba(255,236,190,.95)"], [.2, "rgba(255,200,120,.4)"], [1, "rgba(0,0,0,0)"]], W / 2, -30, 420); g.fillRect(0, -60, W, 480);
    const q = seeded(4); for (let i = 0; i < 40; i++) { const x = (q() * W + t * (8 + q() * 24)) % W, y = (q() * 1500 - t * (10 + q() * 20) + 9000) % 1500; g.fillStyle = `rgba(255,220,160,${.12 + q() * .3})`; g.beginPath(); g.arc(x, y, 1.5 + q() * 3, 0, TAU); g.fill(); } g.restore();
  }
  /** The coach's board: the run is drawn while you think. */
  function board(t) {
    g.drawImage(layer("board", W + 120, H + 120, c => {
      const r = seeded(6); c.fillStyle = "#1c4231"; c.fillRect(0, 0, W + 120, H + 120);
      for (let i = 0; i < 46; i++) { const x = r() * W, y = r() * H, z = 160 + r() * 420, f = c.createRadialGradient(x, y, 0, x, y, z); f.addColorStop(0, `rgba(235,245,235,${.02 + r() * .035})`); f.addColorStop(1, "rgba(235,245,235,0)"); c.fillStyle = f; c.fillRect(x - z, y - z, 2 * z, 2 * z); }
      const chalk = (w, draw) => { for (let k = 0; k < 3; k++) { c.save(); c.translate(r() * 3 - 1.5, r() * 3 - 1.5); c.strokeStyle = `rgba(245,245,235,${.2 + k * .06})`; c.lineWidth = w - k; c.setLineDash([26 + r() * 30, 2 + r() * 3, 60, 1]); c.beginPath(); draw(); c.stroke(); c.restore(); } };
      chalk(8, () => c.rect(105, 180, 990, 1680)); chalk(8, () => { c.moveTo(105, 1020); c.lineTo(1095, 1020); }); chalk(8, () => c.arc(600, 1020, 170, 0, TAU)); chalk(7, () => c.rect(330, 180, 540, 230)); chalk(7, () => c.rect(330, 1630, 540, 230)); chalk(7, () => c.rect(465, 180, 270, 90)); chalk(7, () => c.rect(465, 1770, 270, 90));
      const v = c.createRadialGradient(600, 980, 420, 600, 980, 1300); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(3,14,9,.82)"); c.fillStyle = v; c.fillRect(0, 0, W + 120, H + 120);
    }), -60, -60);
    g.save(); g.lineCap = "round"; g.globalAlpha = .55;
    [[120, 1290], [900, 1330], [250, 260], [800, 250], [930, 760]].forEach(([x, y], i) => { const b = 1 + .06 * Math.sin(t * 3 + i); if (i % 2) { g.strokeStyle = "#ff8f8f"; g.lineWidth = 11; g.beginPath(); g.moveTo(x - 24 * b, y - 24 * b); g.lineTo(x + 24 * b, y + 24 * b); g.moveTo(x + 24 * b, y - 24 * b); g.lineTo(x - 24 * b, y + 24 * b); g.stroke(); } else { g.strokeStyle = "#ffe27a"; g.lineWidth = 10; g.beginPath(); g.arc(x, y, 27 * b, 0, TAU); g.stroke(); } });
    const k = (t % 4) / 2.6, at = p => [lerp(lerp(120, 60, p), lerp(60, 380, p), p), lerp(lerp(1290, 640, p), lerp(640, 330, p), p)]; g.strokeStyle = "#ffe27a"; g.lineWidth = 9; g.setLineDash([24, 20]); g.beginPath(); for (let p = 0; p <= Math.min(1, k); p += .02) g[p ? "lineTo" : "moveTo"](...at(p)); g.stroke(); g.setLineDash([]);
    if (k > .06) { const p = Math.min(1, k), [x, y] = at(p), [a, b] = at(p - .03), d = Math.atan2(y - b, x - a); g.translate(x, y); g.rotate(d); g.fillStyle = "#ffe27a"; path([28, 0], [-14, -20], [-14, 20]); g.fill(); } g.restore();
  }
  /** Sunset on the beach, where so many started. */
  function beach(t) {
    all(fade([[0, "#2d1456"], [.2, "#8b2a72"], [.4, "#f2606a"], [.53, "#ffb35e"], [.56, "#e58a52"], [1, "#6b2f3e"]], 0, 0, 0, H));
    g.save(); g.shadowColor = "rgba(255,220,130,.9)"; g.shadowBlur = 90; g.beginPath(); g.arc(W / 2, 860, 270, 0, TAU); g.fillStyle = fade([[0, "#fff3a8"], [1, "#ff8a4f"]], 0, 590, 0, 1100); g.fill(); g.restore();
    for (let i = 0; i < 6; i++) { g.fillStyle = `rgba(242,110,104,${.35 + i * .1})`; g.fillRect(W / 2 - 290, 850 + i * 36 + (t * 7) % 36, 580, 5 + i * 2.6); }
    g.fillStyle = fade([[0, "#c4506a"], [1, "#5b2358"]], 0, 1050, 0, 1230); g.fillRect(-60, 1050, W + 120, 190); g.save(); g.globalCompositeOperation = "lighter"; const q = seeded(12); for (let i = 0; i < 70; i++) { const y = 1056 + q() * 170, w = 20 + q() * 120, x = W / 2 + (q() - .5) * (300 + (y - 1050) * 4) + Math.sin(t * 2 + i) * 16; g.fillStyle = `rgba(255,214,140,${(.12 + q() * .4) * (.6 + .4 * Math.sin(t * 4 + i * 1.7))})`; g.fillRect(x - w / 2, y, w, 4); } g.restore();
    g.fillStyle = fade([[0, "#d98a5a"], [.3, "#a65a4c"], [1, "#451c33"]], 0, 1225, 0, H); g.beginPath(); g.moveTo(-60, 1240); g.quadraticCurveTo(300, 1205 + Math.sin(t * 1.2) * 6, 640, 1232); g.quadraticCurveTo(900, 1250, W + 60, 1222); g.lineTo(W + 60, H + 60); g.lineTo(-60, H + 60); g.fill();
    for (const s of [-1, 1]) { const x0 = W / 2 + s * 590, sway = Math.sin(t * 1.1 + s) * 14; g.strokeStyle = "#1c0a26"; g.lineCap = "round"; g.lineWidth = 34; g.beginPath(); g.moveTo(x0, 1420); g.quadraticCurveTo(x0 - s * 20, 900, x0 - s * 110 + sway * .5, 470); g.stroke(); const cx = x0 - s * 110 + sway * .5, cy = 470; g.fillStyle = "#1c0a26"; for (let i = 0; i < 9; i++) { const a = -Math.PI / 2 + (i - 4) * .52 + sway * .003, l = 330 - Math.abs(i - 4) * 16, ex = cx + Math.cos(a) * l, ey = cy + Math.sin(a) * l * .62 + 120 + Math.abs(i - 4) * 14, mx = cx + Math.cos(a) * l * .55, my = cy + Math.sin(a) * l * .75 - 34; g.beginPath(); g.moveTo(cx, cy); g.quadraticCurveTo(mx, my - 24, ex, ey); g.quadraticCurveTo(mx, my + 44, cx, cy + 14); g.fill(); } }
    g.fillStyle = "rgba(30,8,40,.32)"; g.fillRect(-60, -60, W + 120, H + 120);
  }
  /** An arcade machine: a grid that never stops. */
  function arcade(t) {
    all(fade([[0, "#0b0220"], [.45, "#2a0a5c"], [.56, "#7a1a86"], [.57, "#12032e"], [1, "#070116"]], 0, 0, 0, H)); const q = seeded(8), top = 1090;
    for (let i = 0; i < 120; i++) { g.fillStyle = `rgba(255,255,255,${(.2 + q() * .7) * (.55 + .45 * Math.sin(t * 3 + i))})`; g.fillRect(q() * W, q() * 1000, 2 + q() * 4, 2 + q() * 4); }
    g.save(); g.shadowBlur = 26; g.lineWidth = 9; g.strokeStyle = "#38f2ff"; g.shadowColor = "#38f2ff"; g.strokeRect(215, 640, 650, 450); g.lineWidth = 2.5; g.globalAlpha = .45; for (let i = 1; i < 13; i++) { g.beginPath(); g.moveTo(215 + i * 50, 640); g.lineTo(215 + i * 50, 1090); g.stroke(); } for (let i = 1; i < 9; i++) { g.beginPath(); g.moveTo(215, 640 + i * 50); g.lineTo(865, 640 + i * 50); g.stroke(); } g.restore();
    g.save(); g.beginPath(); g.rect(-60, top, W + 120, H); g.clip(); g.strokeStyle = "#ff3fb4"; g.shadowColor = "#ff3fb4"; g.shadowBlur = 16; g.lineWidth = 5; for (let i = -14; i <= 14; i++) { g.beginPath(); g.moveTo(W / 2 + i * 46, top); g.lineTo(W / 2 + i * 330, H + 60); g.stroke(); } for (let i = 0; i < 14; i++) { const k = ((i + t * 1.6 % 1) / 14) ** 2.4, y = top + k * (H - top + 60); g.globalAlpha = .25 + k; g.beginPath(); g.moveTo(-60, y); g.lineTo(W + 60, y); g.stroke(); } g.restore();
    g.fillStyle = fade([[0, "rgba(7,1,22,.1)"], [.5, "rgba(7,1,22,.42)"], [1, "rgba(7,1,22,.74)"]], 0, 0, 0, H); g.fillRect(-60, -60, W + 120, H + 120);
  }

  // ---------- shirts ----------
  function outline(c) {
    c.beginPath(); c.moveTo(-32, -92); c.quadraticCurveTo(0, -68, 32, -92); c.lineTo(60, -84); c.quadraticCurveTo(86, -72, 106, -38); c.lineTo(74, -12); c.lineTo(59, -28);
    c.lineTo(60, 90); c.quadraticCurveTo(0, 102, -60, 90); c.lineTo(-59, -28); c.lineTo(-74, -12); c.lineTo(-106, -38); c.quadraticCurveTo(-86, -72, -60, -84); c.closePath();
  }
  /** A shirt about 212 wide, centred. mark: stripes, thin, hoops, band, wide, chest, vee, sash, half, checks or sleeves, in the colour "with". */
  function shirt(k, { name, number, ask } = {}) {
    const ink = k.ink || "#fff", bar = (x, y, w, h) => g.fillRect(x, y, w, h); g.save(); outline(g); g.save(); g.clip(); g.fillStyle = k.base; bar(-120, -110, 240, 230); g.fillStyle = k.with || k.trim;
    if (k.mark === "stripes") for (let i = -4; i <= 4; i += 2) bar(i * 15 - 7.5, -110, 15, 230);
    if (k.mark === "thin") for (let i = -7; i <= 7; i++) bar(i * 15 - 2, -110, 4, 230);
    if (k.mark === "hoops") for (let y = -86; y < 110; y += 52) bar(-120, y, 240, 26);
    if (k.mark === "band") { g.fillStyle = k.edge || "#fff"; bar(-23, -110, 46, 230); g.fillStyle = k.with; bar(-17, -110, 34, 230); }
    if (k.mark === "wide") bar(-33, -110, 66, 230);
    if (k.mark === "chest") { if (k.edge) { g.fillStyle = k.edge; bar(-120, -32, 240, 50); } g.fillStyle = k.with; bar(-120, -26, 240, 38); }
    if (k.mark === "half") bar(0, -110, 120, 230);
    if (k.mark === "checks") for (let i = -4; i < 4; i++) for (let j = -4; j < 4; j++) if ((i + j) % 2 === 0) bar(i * 30, j * 30, 30, 30);
    if (k.mark === "sleeves") for (const s of [-1, 1]) { path([s * 46, -112], [s * 120, -112], [s * 120, 0], [s * 58, -8], [s * 58, -50]); g.fill(); }
    if (k.mark === "sash") { path([-72, -100], [-26, -100], [72, 92], [30, 104]); g.fill(); }
    if (k.mark === "vee") { g.strokeStyle = k.with || "#fff"; g.lineWidth = 15; g.beginPath(); g.moveTo(-70, -58); g.lineTo(0, 4); g.lineTo(70, -58); g.stroke(); }
    g.fillStyle = k.trim; for (const s of [-1, 1]) { path([s * 106, -38], [s * 74, -12], [s * 70, -17], [s * 101, -45]); g.fill(); }
    g.fillStyle = fade([[0, "rgba(0,0,0,.42)"], [.22, "rgba(0,0,0,.08)"], [.42, "rgba(255,255,255,.2)"], [.62, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,.45)"]], -104, 0, 104, 0); bar(-120, -110, 240, 230);
    g.strokeStyle = "rgba(0,0,0,.16)"; g.lineWidth = 2.4; [[-46, 88, -30, 20, -52, -22], [46, 88, 34, 30, 52, -22], [-14, 96, -6, 70, -16, 48]].forEach(q => { g.beginPath(); g.moveTo(q[0], q[1]); g.quadraticCurveTo(q[2], q[3], q[4], q[5]); g.stroke(); });
    g.restore();
    g.strokeStyle = k.trim; g.lineWidth = 7; g.lineCap = "round"; g.beginPath(); g.moveTo(-32, -91); g.quadraticCurveTo(0, name || number ? -78 : -66, 32, -91); g.stroke();
    outline(g); g.strokeStyle = "rgba(255,255,255,.55)"; g.lineWidth = 1.6; g.stroke(); const busy = ["stripes", "hoops", "half", "wide", "chest", "sash", "checks"].includes(k.mark) ? { line: k.back || (ink === "#fff" ? "rgba(0,0,0,.72)" : "rgba(255,255,255,.85)") } : {};
    if (ask) words("?", 0, 58, 128, { fill: ink, max: 200, lw: 9, ...busy });
    if (name) words(name, 0, -32, 25, { fill: ink, max: 104, lw: 4, ...busy }); if (number) words(number, 0, 68, 104, { fill: ink, max: 110, lw: 8, ...busy });
    g.restore();
  }

  // ---------- what every game is made of ----------
  const S = { id: "foot", font: "Anton", ink: look.ink, title: look.title, letters: ["#3d8bff", "#ffb02e", "#ff5d8f", "#2fd07c"], yes: "#38e07b", no: "#ff4b4b", low: 1552, shirt, scene: look.draw,
    levels: { 1: ["TOP 5"], 3: ["EASY", "MEDIUM", "EVIL"], 4: ["EASY", "MEDIUM", "HARD", "EVIL"], 5: ["WARM-UP", "EASY", "MEDIUM", "HARD", "EVIL"] },
    sound: { open: "whistle", cut: "whoosh", show: "card", last: "card" } };
  const TONES = { 1: ["#f8e14b"], 3: ["#38e07b", "#ffc531", "#ff4b4b"], 4: ["#38e07b", "#ffc531", "#ff8a3d", "#ff4b4b"], 5: ["#6fd3ff", "#38e07b", "#ffc531", "#ff8a3d", "#ff4b4b"] };
  S.tone = (n, of) => (TONES[of] || TONES[5])[n]; S.level = (n, of) => (S.levels[of] || S.levels[5])[n];
  S.say = (text, x, y, o) => lines(text, x, y, { font: "Anton", ...o });
  S.badge = (n, of, t) => { const tone = S.tone(n, of), name = of === 1 ? show.badge || "TOP 5" : S.level(n, of), left = of === 1 ? "" : `LEVEL ${n + 1}`, w = 150 + wide(`${left}  ${name}`, 78, "Anton"); put(() => { box(-w / 2, -60, w, 120, 60, glass(.84), tone, 6); if (left) { words(left, -w / 2 + 62, 29, 78, { align: "left" }); words(name, w / 2 - 62, 29, 78, { align: "right", fill: tone }); } else words(name, 0, 29, 78, { fill: tone }); }, W / 2, 300, { s: back(seg(t, 0, .28)) }); };
  S.ask = (text, y, high, t, o = {}) => put(() => lines(text, 0, 0, { size: 104, font: "Anton", max: 880, high, most: 3, line: haze, lw: 18, ...o }), W / 2, y, { s: back(seg(t, .12, .4), 1.2) });
  /** A panel centred on x, y. on: 1 = the right answer, -1 = a wrong one. */
  S.card = (x, y, w, h, { tone = "#fff", on = 0, a = 1, s = 1, r = 0, hot = 0, edge = false, solid = .84 } = {}, draw) => put(() => {
    box(-w / 2, -h / 2, w, h, Math.min(34, h / 4), on > 0 ? "rgba(10,92,48,.94)" : glass(solid), on > 0 ? S.yes : on < 0 ? "rgba(255,255,255,.14)" : edge ? tone : "rgba(255,255,255,.18)", on > 0 ? 8 : edge ? 6 : 3);
    if (draw) draw(w, h); if (hot > 0) { g.save(); g.globalAlpha *= hot * .55; box(-w / 2, -h / 2, w, h, Math.min(34, h / 4), "#fff"); g.restore(); } }, x, y, { a, s, r });
  S.chip = (text, x, y, size, tone) => put(() => { box(-size / 2, -size / 2, size, size, size * .28, tone); words(text, 0, size * .27, size * .72, { fill: "#fff", line: "rgba(0,0,0,.25)", lw: size * .05 }); }, x, y);
  S.pic = (what, x, y, size, o = {}) => { const [kind, name] = String(what).split(":"); if (kind === "kit") return put(() => { g.save(); g.shadowColor = "rgba(0,0,0,.5)"; g.shadowBlur = 24; g.shadowOffsetY = 12; put(() => shirt(show.kits[name], o.back ? { ask: true } : {}), 0, 0, { s: size / 212 }); g.restore(); }, x, y, o); g.save(); g.shadowColor = "rgba(0,0,0,.5)"; g.shadowBlur = 22; g.shadowOffsetY = 10; pic(name || kind, x, y, size, o); g.restore(); };
  S.timer = (t, from, to) => { if (t < from - .1 || t >= to) return; const left = to - t, d = Math.min(3, Math.ceil(left)), f = d - left, hot = d === 1 ? "#ff4b4b" : d === 2 ? "#ffc531" : "#38e07b", k = back(seg(t, from - .1, from + .15));
    put(() => { box(-400, -34, 800, 68, 34, glass(.88), "rgba(255,255,255,.25)", 4); const w = 784 * clamp(left / (to - from)); if (w > 30) box(-392, -26, w, 52, 26, hot); }, W / 2, S.low, { s: k });
    put(() => { g.fillStyle = glass(.92); g.beginPath(); g.arc(0, 0, 84, 0, TAU); g.fill(); g.strokeStyle = hot; g.lineWidth = 12; g.stroke(); words(String(d), 0, 42, 118); }, W / 2, S.low, { s: k * (1 + .28 * (1 - out3(clamp(f * 4)))) }); };
  S.back = (t, u, tone) => { look.draw(t); if (u >= 0) S.rays(u, tone); };
  S.rays = (u, tone, y = 880) => { g.save(); g.globalCompositeOperation = "lighter"; g.globalAlpha = clamp(u * 5); g.translate(W / 2, y); g.rotate(u * .35); for (let i = 0; i < 14; i++) { g.rotate(TAU / 14); g.fillStyle = fade([[0, tone + "66"], [1, tone + "00"]], 0, 0, 0, 980); path([-20, 0], [20, 0], [125, 980], [-125, 980]); g.fill(); } g.restore(); };
  S.party = (u, seed, y = 860, colors = ["#ffffff", look.title, "#38e07b", "#3d8bff"], size = 1) => { const r = seeded(90 + seed); for (let i = 0; i < 110; i++) { const a = r() * TAU, v = 500 + r() * 1250, k = out3(clamp(u / 1.5)), x = W / 2 + Math.cos(a) * v * k * .72, yy = y + Math.sin(a) * v * k * .72 + 620 * u * u * (.35 + r() * .4), z = (13 + r() * 21) * size; g.save(); g.translate(x, yy); g.rotate(u * (r() * 14 - 7)); g.fillStyle = colors[i % colors.length]; g.globalAlpha = 1 - seg(u, 1.45, 2); g.fillRect(-z / 2, -z / 4 * Math.abs(Math.cos(u * 8 + i)), z, z / 2); g.restore(); } };
  S.name = (text, y, size, k, tone) => put(() => words(text, 0, 0, size, { fill: "#fff", line: haze, lw: 30, max: 880, glow: tone, blur: 50 }), W / 2, y, { s: 1 + 1.3 * (1 - out3(k)), a: k });
  /** What there is to learn from the answer, in a pill. */
  S.tag = (text, y, k, tone, picture) => { if (k <= 0) return; const f = fit(text, { size: 60, font: "Anton", max: picture ? 700 : 780, most: 2, high: 118 }), w = f.wide + (picture ? 190 : 100), h = f.lines.length > 1 ? 146 : 100; put(() => { box(-w / 2, -h / 2, w, h, h / 2, glass(.9), tone, 5); if (picture) S.pic(picture, -w / 2 + 64, 0, 64); lines(text, picture ? 42 : 0, 0, { size: 60, font: "Anton", max: picture ? 700 : 780, most: 2, high: 118 }); }, W / 2, y, { s: k }); };
  S.stamp = (yes, x, y, k) => put(() => { const c = yes ? S.yes : S.no, s = yes ? "TRUE" : "FALSE", w = wide(s, 190, "Anton") + 90; box(-w / 2, -118, w, 236, 34, glass(.55), c, 16); words(s, 0, 70, 190, { fill: c }); }, x, y, { s: lerp(2.8, 1, out3(k)), a: k, r: -.13 });
  S.crown = (x, y, size, k) => pic("crown", x, y, size, { s: k, r: -.1 });

  S.tagline = (text, x, y, tone) => put(() => { const w = wide(text, 50, "Anton") + 46; box(-w / 2, -36, w, 72, 36, tone); words(text, 0, 18, 50); }, x - 20, y);
  /** The answer: his shirt turns round, or the picture grows. */
  S.reveal = (q, u, n, tone) => {
    const turn = Math.cos((1 - out3(seg(u, 0, .85))) * Math.PI * 5), grow = lerp(.5, 1, back(seg(u, 0, .5), 1.4)), sway = u > .85 ? Math.sin((u - .85) * 3) * .035 : 0, kit = show.kits?.[q.kit];
    if (kit) { g.save(); g.shadowColor = "rgba(0,0,0,.6)"; g.shadowBlur = 70; g.shadowOffsetY = 40; put(() => (turn > 0 ? shirt(kit, { name: q.shirt, number: q.number }) : shirt(kit, { ask: true })), W / 2, 850, { sx: Math.max(.03, Math.abs(turn)) * grow * 3.75, sy: grow * 3.75, r: sway }); g.restore(); } else S.pic(q.pic, W / 2, 850, 600, { s: grow, r: sway });
    S.name(q.name, 1390, 210, seg(u, .45, .7), tone); if (q.fact) S.tag(q.fact, 1494, back(seg(u, .72, .98)), tone, q.flag && "flag:" + q.flag); S.party(u, n, 860, q.colors);
  };

  /** Two seconds to make you stay. */
  S.hook = t => {
    look.draw(t); const s = 1 + .16 * (1 - out3(seg(t, 0, .22))), beat = 1 + .025 * Math.max(0, Math.cos(t * TAU * 2)) ** 6, [a, b, c] = show.hook;
    const f = fit(b, { size: 300 * tall, font: big, max: 900, most: 2, high: 500, step: 1.02 }), two = f.lines.length > 1, y0 = f.size * .87 + 26, end = y0 + (f.lines.length - 1) * f.step + 138, y = two ? 400 : 530;
    put(() => { words(a, 0, 0, 215 * tall, { font: big, line: haze, lw: 26, max: 880 }); f.lines.forEach((x, i) => words(x, 0, y0 + i * f.step, f.size, { font: big, fill: look.title, line: haze, lw: 30, max: 1e9, glow: look.title + "88", blur: 60 })); words(c, 0, end, 118 * tall, { font: big, line: haze, lw: 20, max: 800 }); }, W / 2, y, { s: s * beat });
    const pics = show.pics || ["ball"], few = pics.length > 1, room = 1440 - (y + end + 20), z = Math.min(few ? 232 : 300, room * .84), up = i => -Math.abs(Math.sin((t + i * .16) * Math.PI * 2)) * Math.min(few ? 40 : 88, room - z);
    pics.forEach((p, i) => S.pic(p, W / 2 + (i - (pics.length - 1) / 2) * z * 1.25, 1430 - z / 2 + up(i), z, { r: p === "ball" ? t * 3.2 : Math.sin(t * 4 + i) * .07, back: true }));
    put(() => { const w = Math.min(840, wide(show.dare, 76, "Anton") + 210); box(-w / 2, -62, w, 124, 62, "#ff4b4b"); words(show.dare, -44, 30, 76, { max: w - 210 }); pic("devil", w / 2 - 72, -4, 92); }, W / 2, 1505, { s: back(seg(t, .5, .8)), r: -.035 });
  };
  S.last = t => {
    look.draw(t); const rows = show.ranks;
    put(() => { words(show.end?.[0] || "WHAT'S", 0, 0, 130 * tall, { font: big, line: haze, lw: 20, max: 860 }); words(show.end?.[1] || "YOUR SCORE?", 0, 190 * (tall < 1 ? .86 : 1), 200 * tall, { font: big, fill: look.title, line: haze, lw: 26, max: 880 }); }, W / 2, 410, { s: back(seg(t, 0, .3)) });
    rows.forEach(([score, name], i) => { const k = seg(t, .45 + i * .25, .72 + i * .25), color = ["#8b98a5", "#38e07b", "#ffc531", "#ff4b4b"][i]; if (k > 0) put(() => { const up = i === 3 ? 1 + .03 * Math.max(0, Math.sin(t * TAU)) : 1; g.scale(up, up); box(-400, -72, 800, 144, 36, glass(.88), color, i === 3 ? 7 : 4); const z = words(score, -350, 38, 104, { align: "left", fill: color, max: 230 }); words(name, 350, 34, 90, { align: "right", max: 666 - z }); }, W / 2 + (i % 2 ? 1 : -1) * 900 * (1 - out3(k)), 740 + i * 170); });
    put(() => { words(show.call || "COMMENT IT", -60, 36, 104, { line: haze, lw: 18, max: 640 }); const w = Math.min(640, wide(show.call || "COMMENT IT", 104, "Anton")); pic("point", w / 2 + 30, 4 + Math.sin(t * TAU * 2) * 13, 118); }, W / 2, 1462, { s: back(seg(t, 1.6, 1.9)) });
  };
  S.wipe = (t, at) => { const k = seg(t, at - .2, at + .24); if (k <= 0 || k >= 1) return; g.save(); g.transform(1, 0, -.25, 1, 0, 0); const x = lerp(-W * 1.9, W * 2.1, k); g.fillStyle = look.wipe[0]; g.fillRect(x - 70, -60, W * .9 + 140, H + 120); g.fillStyle = look.wipe[1]; g.fillRect(x, -60, W * .9, H + 120); g.restore(); };
  return S;
};
