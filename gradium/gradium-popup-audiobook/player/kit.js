// The paper kit: flats, ink, folds, dolls and their mouths. Sets are written with it (references/sets.md).
//
// A flat is a piece of card. Its outline is an SVG path (M L H V Q C Z, absolute) in pixels, y down,
// 100 px to one world unit; the bottom edge of its box stands on the page.

import * as THREE from 'three';

export const PX = 100;
export const PAGE_Y = 0.3;
const EDGE = '#fdf4e0';

// --- small maths ---
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const smooth = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
export const spring = (x) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 - Math.exp(-6 * x) * Math.cos(9 * x) * (1 - x));
export const wave = (t, seed = 0) => Math.sin(t * 1.3 + seed * 7.1) * 0.5 + Math.sin(t * 2.17 + seed * 3.7) * 0.3 + Math.sin(t * 0.61 + seed) * 0.2;
export function random(seed) {
  let s = seed >>> 0;
  return () => { s = (s + 0x6d2b79f5) >>> 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

// --- outlines ---
function trace(d, target, height) {
  const tokens = d.match(/[MLHVQCZ]|-?\d*\.?\d+/g) || [];
  let i = 0, x = 0, y = 0, cmd = '';
  const n = () => parseFloat(tokens[i++]);
  const X = (v) => v / PX, Y = (v) => (height - v) / PX;
  while (i < tokens.length) {
    if (/[A-Z]/.test(tokens[i])) cmd = tokens[i++];
    if (cmd === 'M') { x = n(); y = n(); target.moveTo(X(x), Y(y)); cmd = 'L'; }
    else if (cmd === 'L') { x = n(); y = n(); target.lineTo(X(x), Y(y)); }
    else if (cmd === 'H') { x = n(); target.lineTo(X(x), Y(y)); }
    else if (cmd === 'V') { y = n(); target.lineTo(X(x), Y(y)); }
    else if (cmd === 'Q') { const a = n(), b = n(); x = n(); y = n(); target.quadraticCurveTo(X(a), Y(b), X(x), Y(y)); }
    else if (cmd === 'C') { const a = n(), b = n(), c = n(), e = n(); x = n(); y = n(); target.bezierCurveTo(X(a), Y(b), X(c), Y(e), X(x), Y(y)); }
    else if (cmd === 'Z') target.closePath();
    else throw new Error(`outline command ${cmd} is not supported`);
  }
  return target;
}
export const rect = (x, y, w, h) => `M${x} ${y}H${x + w}V${y + h}H${x}Z`;
export const oval = (cx, cy, rx, ry) => { const k = 0.5523; return `M${cx - rx} ${cy}C${cx - rx} ${cy - ry * k} ${cx - rx * k} ${cy - ry} ${cx} ${cy - ry}C${cx + rx * k} ${cy - ry} ${cx + rx} ${cy - ry * k} ${cx + rx} ${cy}C${cx + rx} ${cy + ry * k} ${cx + rx * k} ${cy + ry} ${cx} ${cy + ry}C${cx - rx * k} ${cy + ry} ${cx - rx} ${cy + ry * k} ${cx - rx} ${cy}Z`; };

// --- ink ---
let grain;
function grainPattern(ctx) {
  if (!grain) {
    grain = document.createElement('canvas'); grain.width = grain.height = 256;
    const g = grain.getContext('2d'), img = g.createImageData(256, 256), r = random(7);
    for (let i = 0; i < img.data.length; i += 4) { const v = r() < 0.5 ? 0 : 255; img.data[i] = img.data[i + 1] = img.data[i + 2] = v; img.data[i + 3] = r() * 15; }
    g.putImageData(img, 0, 0);
  }
  return ctx.createPattern(grain, 'repeat');
}

export class Ink {
  constructor(ctx, w, h, seed = 1) { this.c = ctx; this.w = w; this.h = h; this.r = random(seed * 977 + 13); }
  fill(d, color) { this.c.fillStyle = color; this.c.fill(new Path2D(d)); return this; }
  line(d, width = 1.6, color = '#2a1a26') { const c = this.c; c.strokeStyle = color; c.lineWidth = width; c.lineCap = c.lineJoin = 'round'; c.stroke(new Path2D(d)); return this; }
  // A hand-ruled stroke: swells in the middle, never quite straight.
  stroke(x1, y1, x2, y2, width = 1, color = '#2a1a26') {
    const c = this.c, nx = (this.r() - 0.5) * 1.6, ny = (this.r() - 0.5) * 1.6;
    c.strokeStyle = color; c.lineCap = 'round'; c.lineWidth = width * (0.7 + this.r() * 0.5);
    c.beginPath(); c.moveTo(x1, y1); c.quadraticCurveTo((x1 + x2) / 2 + nx, (y1 + y2) / 2 + ny, x2, y2); c.stroke(); return this;
  }
  // Engraver's shading: parallel lines clipped to an outline.
  hatch(d, { angle = 45, gap = 5, width = 0.9, color = '#2a1a26', cross = false } = {}) {
    const c = this.c, R = Math.hypot(this.w, this.h);
    c.save(); c.clip(new Path2D(d)); c.translate(this.w / 2, this.h / 2); c.rotate((angle * Math.PI) / 180);
    for (let y = -R / 2; y < R / 2; y += gap) this.stroke(-R / 2, y, R / 2, y + (this.r() - 0.5), width, color);
    c.restore();
    return cross ? this.hatch(d, { angle: angle + 78, gap: gap * 1.2, width: width * 0.8, color }) : this;
  }
  dots(d, { gap = 12, size = 1.6, color = '#2a1a26' } = {}) {
    const c = this.c; c.save(); c.clip(new Path2D(d)); c.fillStyle = color;
    for (let y = 0, row = 0; y < this.h + gap; y += gap * 0.86, row++) for (let x = row % 2 ? gap / 2 : 0; x < this.w + gap; x += gap) { c.beginPath(); c.arc(x, y, size, 0, 7); c.fill(); }
    c.restore(); return this;
  }
  text(s, x, y, size = 14, color = '#2a1a26', { weight = 400, align = 'center', mono = false, spacing = 0 } = {}) {
    const c = this.c; c.fillStyle = color; c.textAlign = align; c.textBaseline = 'middle'; c.letterSpacing = `${spacing}px`;
    c.font = `${weight} ${size}px "${mono ? 'IBM Plex Mono' : 'IBM Plex Sans'}"`; c.fillText(s, x, y); return this;
  }
  each(n, f) { for (let i = 0; i < n; i++) f(i, this.r); return this; }
}

export function print(w, h, draw, { density = 2, seed = 1, grainy = true } = {}) {
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(w * density); canvas.height = Math.round(h * density);
  const c = canvas.getContext('2d'); c.scale(density, density);
  draw(new Ink(c, w, h, seed));
  if (grainy) { c.setTransform(1, 0, 0, 1, 0, 0); c.fillStyle = grainPattern(c); c.globalCompositeOperation = 'source-atop'; c.fillRect(0, 0, canvas.width, canvas.height); }
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 8;
  return map;
}

let seeds = 1;
const edgeMaterial = new THREE.MeshStandardMaterial({ color: EDGE, roughness: 1 });

// One piece of card. `origin` is the pixel that sits at the object's own origin (default: bottom centre).
export function card({ size: [w, h], d, holes = [], stock = '#f0d9b0', ink, margin = 5, thick = 0.028, origin, density = 2, glow = 0, back = false }) {
  d = d || rect(0, 0, w, h);
  const shape = trace(d, new THREE.Shape(), h);
  shape.holes = holes.map((x) => trace(x, new THREE.Path(), h));
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: thick, bevelEnabled: false, curveSegments: 10 });
  const p = geometry.attributes.position, uv = geometry.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, (p.getX(i) * PX) / w, (p.getY(i) * PX) / h);
  const [lids, sides] = geometry.groups; // the lids are the back, then the front
  geometry.clearGroups(); geometry.addGroup(0, lids.count / 2, back ? 0 : 1); // printed on both sides if asked
  geometry.addGroup(lids.count / 2, lids.count / 2, 0); geometry.addGroup(sides.start, sides.count, 1);
  const map = print(w, h, (i) => {
    i.fill(rect(0, 0, w, h), stock);
    if (ink) ink(i);
    if (margin) for (const x of [d, ...holes]) i.line(x, margin * 2, EDGE); // the white left by the die cut
  }, { density, seed: seeds++ });
  const material = new THREE.MeshStandardMaterial({ map, roughness: 1, emissive: glow ? '#ffffff' : '#000000', emissiveMap: glow ? map : null, emissiveIntensity: glow });
  const mesh = new THREE.Mesh(geometry, [material, edgeMaterial]);
  const [ox, oy] = origin || [w / 2, h];
  geometry.translate(-ox / PX, -(h - oy) / PX, 0);
  mesh.castShadow = mesh.receiveShadow = true;
  mesh.userData.paper = material;
  return mesh;
}

// Move something that stands on the page. u 0..1 along the way, with a small hop at each step.
export function walk(object, [x1, z1], [x2, z2], u, y = 0) {
  const k = smooth(u), far = Math.hypot(x2 - x1, z2 - z1);
  object.userData.spin.position.set(lerp(x1, x2, k), y + (u > 0 && u < 1 ? Math.abs(Math.sin(u * Math.PI * Math.max(2, Math.round(far * 1.6)))) * 0.07 : 0), lerp(z1, z2, k));
}

// --- the kit handed to a set ---
export class Kit {
  constructor() { this.root = new THREE.Group(); this.root.position.y = PAGE_Y; this.folds = []; this.lights = []; this.floorMap = null; this.THREE = THREE; this.up = 0; }
  // Stand something on the page. It folds flat with the page and rises when the page opens.
  stand(object, { x = 0, z = 0, y = 0, turn = 0, fold = 'back', delay = 0 } = {}) {
    const hinge = new THREE.Group(), spin = new THREE.Group();
    spin.position.set(x, y, z); spin.rotation.y = turn; spin.add(hinge); hinge.add(object); this.root.add(spin);
    this.folds.push({ hinge, spin, sign: fold === 'front' ? 1 : -1, delay });
    object.userData.spin = spin; object.userData.hinge = hinge;
    return object;
  }
  flat(options) { return this.stand(card(options), options); }
  // Hang or attach something without a fold of its own.
  add(object, parent = this.root, [x, y, z] = [0, 0, 0]) { object.position.set(x, y, z); parent.add(object); return object; }
  floor(ink) { this.floorMap = ink; }
  // up: 0 folded flat, 1 standing
  unfold(up) {
    this.up = up;
    const total = 1 + Math.max(0, ...this.folds.map((f) => f.delay));
    this.folds.forEach((f, n) => {
      const u = spring(clamp(up * total - f.delay));
      f.hinge.rotation.x = (f.sign * (1 - u) * Math.PI) / 2;
      f.hinge.position.y = (1 - clamp(u)) * n * 0.006; // folded flats lie on each other, not in each other
      f.hinge.visible = up > 0.001;
    });
  }
  light(color, intensity, distance, [x, y, z], shadow = false) {
    const l = new THREE.PointLight(color, 0, distance, 1.6); // the player raises it as the page opens
    l.castShadow = shadow; if (shadow) { l.shadow.mapSize.set(512, 512); l.shadow.radius = 4; l.shadow.bias = -0.004; }
    l.userData.level = intensity; this.lights.push(l);
    return this.add(l, this.root, [x, y, z]);
  }
  dispose() {
    this.root.traverse((o) => { if (o.isLight && o.shadow?.map) o.shadow.map.dispose(); o.geometry?.dispose(); for (const m of [o.material].flat()) if (m && m !== edgeMaterial) { m.map?.dispose(); m.dispose(); } });
    this.root.removeFromParent();
  }
}

// --- dolls -----------------------------------------------------------------------------------------------
// Designed on a 200 x 360 px sheet, feet at y 360. Head, jaw, arms, brows, pupils and lids are separate
// pieces pinned to the body, so they cast shadows on each other and can move.

const INK = '#2a1a26';
const pale = (hex, k) => { const c = new THREE.Color(hex); c.lerp(new THREE.Color(k > 0 ? '#ffffff' : '#000000'), Math.abs(k)); return `#${c.getHexString()}`; };

const COATS = {
  tweed: { d: 'M62 108Q100 94 138 108Q152 116 154 140L150 262Q100 274 50 262L46 140Q48 116 62 108Z', legs: true,
    ink(i, s, a) { const d = this.d; i.hatch(d, { angle: 0, gap: 9, width: 1, color: pale(s, -0.35) }).hatch(d, { angle: 90, gap: 9, width: 1, color: pale(s, -0.35) }).hatch(d, { angle: 45, gap: 13, width: 0.7, color: pale(s, 0.5) });
      i.fill('M82 100L100 176L118 100Z', '#fdf4e0').fill('M95 108L105 108L108 150L100 164L92 150Z', a).fill('M80 100L62 116L92 186L100 172Z', pale(s, -0.12)).fill('M120 100L138 116L108 186L100 172Z', pale(s, -0.12)).line('M80 100L62 116L92 186L100 172L108 186L138 116L120 100', 1.6).line('M100 178V262', 1.6);
      for (const y of [196, 222, 246]) i.fill(oval(106, y, 3, 3), INK); i.line(rect(60, 214, 26, 5), 1.4).line(rect(118, 214, 24, 5), 1.4); } },
  frock: { d: 'M58 108Q100 92 142 108Q158 118 160 142L152 214L166 306Q100 318 34 306L48 214L40 142Q42 118 58 108Z', legs: true,
    ink(i, s, a) { const d = this.d; i.hatch(d, { angle: 74, gap: 6, width: 1, color: pale(s, -0.45) }).hatch('M100 100H170V320H100Z', { angle: 68, gap: 4.5, width: 1, color: pale(s, -0.6) });
      i.fill('M80 98L100 188L120 98Z', '#fdf4e0').fill('M90 104L110 104L106 122L112 148L100 160L88 148L94 122Z', a).fill('M78 98L56 118L90 200L100 184Z', pale(s, -0.3)).fill('M122 98L144 118L110 200L100 184Z', pale(s, -0.3)).line('M78 98L56 118L90 200L100 184L110 200L144 118L122 98', 1.8).line('M100 190L98 312', 1.8).line('M50 214Q100 224 150 214', 1.4);
      for (const y of [204, 222, 240]) i.fill(oval(90, y, 3.8, 3.8), a).fill(oval(112, y, 3.8, 3.8), a); } },
  gown: { d: 'M66 108Q100 96 134 108Q148 116 150 142L146 214L158 336Q100 348 42 336L54 214L50 142Q52 116 66 108Z', legs: true,
    ink(i, s, a) { const d = this.d; i.dots(d, { gap: 17, size: 2.4, color: a }).hatch('M104 100H170V350H104Z', { angle: 80, gap: 5, width: 1.1, color: pale(s, -0.55) });
      i.fill('M82 100L100 196L118 100Z', '#fdf4e0').fill('M94 104L106 104L104 118L108 150L100 160L92 150L96 118Z', '#c5283d').line('M94 104L106 104L104 118L108 150L100 160L92 150L96 118Z', 1.2);
      i.fill('M80 98L64 112Q74 170 96 208L100 344L112 344L106 206Q126 168 136 112L120 98L100 192Z', a).line('M80 98L64 112Q74 170 96 208L100 344M120 98L136 112Q126 168 106 206L112 344M80 98L100 192L120 98', 1.6);
      i.fill('M52 208Q100 222 148 208L148 220Q100 234 52 220Z', a).line('M52 208Q100 222 148 208M52 220Q100 234 148 220', 1.4).line('M92 222Q84 262 88 286M98 224Q98 258 96 280', 3, a); } },
  dress: { d: 'M74 108Q100 100 126 108Q138 116 136 138L128 200Q160 236 172 356Q100 366 28 356Q40 236 72 200L64 138Q62 116 74 108Z', legs: false,
    ink(i, s, a) { const d = this.d; i.hatch('M28 200H172V366H28Z', { angle: 86, gap: 7, width: 1.2, color: pale(s, 0.28) }).hatch('M106 100H180V366H106Z', { angle: 80, gap: 5, width: 1, color: pale(s, -0.6) });
      i.line('M72 200Q100 212 128 200', 2.4, pale(s, 0.45)).line('M66 226Q100 262 136 226M52 262Q100 312 150 262M42 300Q100 346 160 300', 2.2, a);
      i.fill('M80 100Q100 112 120 100L122 114Q100 128 78 114Z', '#fdf4e0').line('M80 100Q100 112 120 100L122 114Q100 128 78 114Z', 1.2); for (let y = 130; y < 196; y += 13) i.fill(oval(100, y, 2.8, 2.8), a); } },
  robe: { d: 'M70 108Q100 98 130 108Q144 118 146 142L166 352Q100 364 34 352L54 142Q56 118 70 108Z', legs: false,
    ink(i, s, a) { i.hatch(this.d, { angle: 84, gap: 8, width: 1.2, color: pale(s, -0.35) }).line('M100 112L98 356', 1.6).line('M58 214Q100 226 142 214', 3, pale(s, 0.4)); } },
  fur: { d: 'M66 108Q100 96 134 108Q160 150 160 220Q160 306 130 336Q100 350 70 336Q40 306 40 220Q40 150 66 108Z', legs: true,
    ink(i, s, a) { const d = this.d; i.each(420, (_, r) => { const x = 40 + r() * 120, y = 104 + r() * 236; i.c.save(); i.c.clip(new Path2D(d)); i.stroke(x, y, x + (r() - 0.5) * 5, y + 9, 1, pale(s, r() < 0.5 ? -0.4 : 0.35)); i.c.restore(); });
      i.fill('M66 112L100 236L134 112L146 150L140 262L104 250L96 250L60 262L54 150Z', a).line('M66 112L100 236L134 112M100 236V252', 1.6); for (const y of [184, 206, 228]) i.fill(oval(112, y, 3, 3), '#fdf4e0'); } },
};

const FACE = 'M66 48Q66 14 100 14Q134 14 134 48Q134 66 126 84L74 84Q66 66 66 48Z';
const JAWS = { clean: 'M70 72H130Q129 94 114 105Q100 113 86 105Q71 94 70 72Z', moustache: 'M71 72H129Q127 98 112 105Q100 109 88 105Q73 98 71 72Z', beard: 'M67 72H133Q134 112 116 126Q100 136 84 126Q66 112 67 72Z', whiskers: 'M63 72H137Q142 98 124 110Q100 114 76 110Q58 98 63 72Z' };

// The mouths, cut from paper on a 60 x 44 px sheet. A character wears one at a time and swaps it as the sound
// changes, the way cut-out animation is done by hand. Letters are what scripts/lips.py writes.
const MOUTHS = {
  '.': { d: 'M12 12Q22 7 27 8.8Q30 10.4 33 8.8Q38 7 48 12Q40 18 30 18Q20 18 12 12Z', line: { calm: 'M12 11.6Q21 14.4 30 13Q39 14.4 48 11.6', low: 'M12 13.4Q21 11.4 30 12.4Q39 11.4 48 13.4' } }, // closed
  M: { d: 'M13 11.5Q30 8 47 11.5Q30 16.6 13 11.5Z', line: { calm: 'M13 11.6H47', low: 'M13 11.6H47' } }, // m b p: pressed
  I: { d: 'M13 14.5Q18 7.5 30 8.6Q42 7.5 47 14.5Q42 22.6 30 23Q18 22.6 13 14.5Z', hole: 'M17.6 14.6Q22 10.6 30 11.2Q38 10.6 42.4 14.6Q38 19.4 30 19.6Q22 19.4 17.6 14.6Z', teeth: 'M20.6 12.2Q24 10.7 30 11.2Q36 10.7 39.4 12.2L38 14Q30 13.2 22 14Z' }, // uh, eh, k
  E: { d: 'M9 15Q15 7.4 30 8.4Q45 7.4 51 15Q45 22.8 30 23.2Q15 22.8 9 15Z', hole: 'M13.4 15Q19 10.8 30 11.4Q41 10.8 46.6 15Q41 19.6 30 19.9Q19 19.6 13.4 15Z', teeth: 'M16.4 13.2Q21 10.8 30 11.4Q39 10.8 43.6 13.2V16.8Q38 19.3 30 19.5Q22 19.3 16.4 16.8Z', bite: 'M16.4 15.1H43.6' }, // ee, s, t
  A: { d: 'M12 18Q14 5.4 30 6.4Q46 5.4 48 18Q48 40 30 41Q12 40 12 18Z', hole: 'M16.4 18Q18 9 30 9.8Q42 9 43.6 18Q43 35 30 35.8Q17 35 16.4 18Z', teeth: 'M18 13Q21 9.2 30 9.8Q39 9.2 42 13L41.4 15.4Q30 13.8 18.6 15.4Z', tongue: [30, 32.6, 10, 6.4] }, // ah
  O: { d: oval(30, 21, 15, 17), hole: oval(30, 21, 9.6, 11.4), tongue: [30, 31, 7, 4.4] }, // oh
  U: { d: oval(30, 16, 10.5, 9.5), hole: oval(30, 16, 5, 4.6) }, // oo, w
  F: { d: 'M13 14.5Q18 7.5 30 8.4Q42 7.5 47 14.5Q42 23 30 23.4Q18 23 13 14.5Z', hole: 'M18 14Q22 10.6 30 11.2Q38 10.6 42 14L40 17H20Z', teeth: 'M19 13.4Q23 10.6 30 11.2Q37 10.6 41 13.4L39.6 17.2Q30 15.8 20.4 17.2Z' }, // f, v: teeth on the lower lip
  L: { d: 'M13 16Q16 6.6 30 7.6Q44 6.6 47 16Q45 30.4 30 31Q15 30.4 13 16Z', hole: 'M17.4 16Q20 9.8 30 10.6Q40 9.8 42.6 16Q41 26 30 26.6Q19 26 17.4 16Z', teeth: 'M19.6 12.6Q23 10 30 10.6Q37 10 40.4 12.6L39.8 14.4Q30 13 20.2 14.4Z', tongue: [30, 18.6, 7.4, 5.2] }, // l, th: tongue up
};
const CHIN = { A: 1, O: 0.7, L: 0.5, I: 0.3, E: 0.25, U: 0.2 };

export class Doll {
  constructor(look = {}) {
    const L = { height: 1.7, build: 1, coat: 'tweed', shade: '#3f7fb5', accent: '#f2b632', skin: '#f0c8a4', hair: 'short', hairShade: '#5a3320', hatShade: '#2b2550', face: 'clean', brow: 'soft', nose: 'plain', hat: 'none', ears: 'none', prop: 'none', ...look };
    this.look = L;
    this.group = new THREE.Group(); this.body = new THREE.Group(); this.group.add(this.body);
    const scale = (0.6 + L.height * 1.08) / 3.6; // a 1.7 m adult stands about 2.4 units tall; children are drawn a little large
    this.body.scale.setScalar(scale);
    const at = (o, x, y, z, parent = this.body) => { o.position.set((x - 100) / PX, (360 - y) / PX, z); parent.add(o); return o; };
    const coat = COATS[L.coat] || COATS.tweed, s = L.shade, b = L.build;
    if (coat.legs) {
      const furry = L.coat === 'fur', trousers = furry ? s : pale(s, -0.42);
      for (const side of [-1, 1]) {
        const leg = card({ size: [46, 124], d: 'M6 0H38L36 104L44 116Q44 124 36 124H6Q4 112 6 104Z', stock: trousers, margin: 2, density: 3, origin: [22, 124], ink: (i) => i.hatch(rect(0, 0, 46, 108), { angle: 86, gap: 5, width: 1, color: pale(trousers, -0.4) }).fill('M4 106H46V124H4Z', '#141517') });
        leg.scale.x = side * Math.min(b, 1.2); at(leg, 100 + side * 22 * b, 360, -0.02);
      }
    }
    const torso = card({ size: [200, 366], d: coat.d, stock: s, margin: 3, density: 3, origin: [100, 360], ink: (i) => coat.ink(i, s, L.accent) });
    torso.scale.x = b; at(torso, 100, 360, 0.03);

    // Arms hang from a pin at the shoulder.
    this.arms = [-1, 1].map((side) => {
      const sleeve = L.coat === 'dress' ? pale(s, 0.12) : pale(s, -0.1), hand = L.coat === 'fur' ? s : L.skin;
      const arm = card({ size: [50, 132], d: 'M8 8Q24 -4 40 8Q48 44 40 84L38 108Q36 128 24 130Q12 128 12 108L10 84Q2 44 8 8Z', stock: sleeve, margin: 2, density: 3, origin: [24, 12],
        ink: (i) => i.hatch('M22 0H50V104H22Z', { angle: 78, gap: 5, width: 1, color: pale(sleeve, -0.45) }).fill(rect(0, 96, 50, 8), '#fdf4e0').fill(rect(0, 104, 50, 30), hand).line('M0 96H50M0 104H50', 1.2).line('M20 116V128M26 116V129M31 116V127', 0.9) });
      const pin = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.02, 14), new THREE.MeshStandardMaterial({ color: '#ffc93c', roughness: 0.35, metalness: 0.7 }));
      pin.rotation.x = Math.PI / 2; pin.position.set(0, 0, 0.04); arm.add(pin);
      at(arm, 100 + side * 47 * b, 126, 0.09); arm.userData.side = side; return arm;
    });

    // The head turns on the neck. Everything inside is placed relative to the pin at (100, 98).
    this.head = new THREE.Group(); at(this.head, 100, 100, 0.12);
    const H = (o, x, y, z) => { o.position.set((x - 100) / PX, (100 - y) / PX, z); this.head.add(o); return o; };
    const skin = L.coat === 'fur' ? pale(s, 0.25) : L.skin, line = pale(skin, -0.5), dusk = pale(skin, -0.28);
    const piece = (d, stock, ink, z, extra = {}) => H(card({ size: [200, 150], d, stock, ink, margin: 2, density: 3.5, origin: [100, 100], glow: 0.15, ...extra }), 100, 100, z);
    const hs = L.hairShade, strands = (d) => (i) => i.hatch(d, { angle: 70, gap: 4, width: 1.1, color: pale(hs, 0.35) }).hatch(d, { angle: 84, gap: 6, width: 1.2, color: pale(hs, -0.5) });
    if (L.ears === 'rabbit') for (const e of [-1, 1]) { const ear = H(card({ size: [40, 110], d: 'M20 108Q2 60 12 14Q20 -4 28 14Q38 60 20 108Z', stock: s, margin: 2, density: 3, ink: (i) => i.fill('M20 96Q10 56 17 24Q20 14 23 24Q30 56 20 96Z', '#ffb3ad').hatch('M20 0H40V110H20Z', { angle: 80, gap: 5, color: pale(s, -0.4) }) }), 100 + e * 18, 22, -0.03); ear.rotation.z = -e * 0.16; }
    if (L.ears === 'cat' || L.ears === 'mouse') for (const e of [-1, 1]) piece(L.ears === 'cat' ? `M${100 + e * 34} 40L${100 + e * 32} 0L${100 + e * 8} 18Z` : oval(100 + e * 32, 18, 17, 17), s, null, -0.03);
    const back = { bun: 'M62 60Q56 6 100 4Q144 6 138 60L132 84H68ZM84 8Q80 -14 100 -14Q120 -14 116 8Z'.replace(/-14/g, '0'), long: 'M60 50Q56 4 100 4Q144 4 140 50L146 124H54Z', wild: 'M52 66L42 50L54 42L44 22L62 22L64 4L82 12L100 0L118 12L136 4L138 22L156 22L146 42L158 50L148 66L150 86L132 82H68L50 86Z' }[L.hair];
    if (back) piece(back.split('ZM')[0].replace(/Z?$/, 'Z'), hs, strands(rect(0, 0, 200, 150)), -0.02);
    if (L.hair === 'bun') piece(oval(100, 8, 18, 14), hs, strands(rect(0, 0, 200, 150)), -0.04);

    const nose = { plain: 'M100 46L95 64Q100 68 106 64', hawk: 'M101 40Q108 50 110 62L98 67Q95 64 97 60', round: 'M94 62Q92 54 100 54Q109 54 107 62Q100 68 94 62', snout: 'M92 60Q100 54 108 60Q104 68 100 68Q96 68 92 60' }[L.nose] || '';
    piece(FACE, skin, (i) => {
      i.hatch('M112 14H140V80H118Z', { angle: 62, gap: 3.6, width: 0.8, color: dusk }); // shaded side
      i.fill(oval(76, 63, 8, 5.5), 'rgba(238,92,84,.36)').fill(oval(124, 63, 8, 5.5), 'rgba(238,92,84,.36)');
      i.fill(oval(84, 48, 8.6, 5.6), '#fbfbf8').fill(oval(116, 48, 8.6, 5.6), '#fbfbf8').line('M75 47Q84 39 93 47M107 47Q116 39 125 47', 1.8).line('M77 53Q84 57 91 53M109 53Q116 57 123 53', 0.8, line);
      i.line(nose, 1.7); if (L.nose === 'snout') i.fill(nose + 'Z', INK);
      if (L.brow === 'worried') i.line('M94 30L98 34M106 30L102 34', 1); if (L.brow === 'angry' || L.face === 'whiskers') i.line('M95 40L97 34M105 40L103 34M76 60L72 66M124 60L128 66', 1.1);
    }, 0);
    this.jaw = piece(JAWS[L.face] || JAWS.clean, L.face === 'beard' ? hs : skin, (i) => {
      if (L.face === 'beard') { strands(rect(0, 60, 200, 90))(i); i.fill('M78 70H122Q120 94 100 96Q80 94 78 70Z', skin); }
      else i.hatch('M114 70H140V110H110Z', { angle: 62, gap: 3.6, width: 0.8, color: dusk });
      if (L.face === 'whiskers') { const w = 'M60 70H78Q82 92 88 112H60ZM140 70H122Q118 92 112 112H140Z'; i.fill(w, hs); strands(w)(i); }
      if (L.face !== 'beard') i.line('M94 107Q100 109 106 107', 1, line);
    }, 0.029, { margin: 0, thick: 0.003 }); // almost flat, so no seam shows across the cheeks
    const lip = L.coat === 'dress' ? '#cf2f48' : `#${new THREE.Color(skin).lerp(new THREE.Color('#8e1f2c'), 0.55).getHexString()}`, mood = L.brow === 'angry' || L.brow === 'worried' ? 'low' : 'calm';
    this.mouths = Object.fromEntries(Object.entries(MOUTHS).map(([letter, m]) => {
      const mouth = card({ size: [60, 44], d: m.d, stock: lip, margin: 0, density: 6, thick: 0.008, origin: [30, 12], glow: 0.15, ink: (i) => {
        if (m.hole) i.fill(m.hole, '#3d0a16'); if (m.tongue) i.fill(oval(...m.tongue), '#f0707a'); if (m.teeth) i.fill(m.teeth, '#fffaf0'); if (m.bite) i.line(m.bite, 0.8, '#c9b8a8'); if (m.line) i.line(m.line[mood], 1.8, '#4a0f1c'); i.line(m.d, 1.5, pale(lip, -0.45));
      } });
      mouth.visible = letter === '.'; if (L.coat === 'dress') mouth.scale.x = 0.86; return [letter, H(mouth, 100, L.face === 'moustache' ? 83 : 79, 0.036)];
    }));
    if (L.face === 'moustache') { const m = 'M100 62Q88 60 78 70Q74 76 68 74Q76 84 88 78Q96 76 100 72Q104 76 112 78Q124 84 132 74Q126 76 122 70Q112 60 100 62Z'; piece(m, hs, strands(m), 0.06); }
    this.pupils = [84, 116].map((x) => H(new THREE.Mesh(new THREE.CircleGeometry(0.036, 16), new THREE.MeshStandardMaterial({ color: '#0d0e0f', roughness: 0.4 })), x, 48.5, 0.034));
    this.lids = [84, 116].map((x) => { const lid = H(new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.13), new THREE.MeshStandardMaterial({ color: skin, roughness: 1 })), x, 41.5, 0.037); lid.geometry.translate(0, -0.065, 0); return lid; });
    const tilt = { soft: 0, sharp: 0.24, worried: -0.3, angry: 0.42 }[L.brow] ?? 0;
    this.brows = [-1, 1].map((e) => { const heavy = L.brow === 'angry' || L.face === 'whiskers' ? 9 : 5.5, m = card({ size: [30, 12], d: `M0 ${heavy}Q14 -2 30 ${heavy * 0.5}L29 ${heavy * 0.5 + 3}Q14 4 1 ${heavy + 2}Z`, stock: pale(hs, -0.3), margin: 0, density: 3, thick: 0.012, origin: [15, 6] }); m.scale.x = -e; H(m, 100 + e * 16, 37, 0.045); m.userData.tilt = e * tilt; return m; });
    const front = { short: 'M64 46Q60 8 100 8Q140 8 136 46L130 30Q118 22 104 24Q84 22 74 30Q68 36 64 46Z', swept: 'M65 40Q62 6 102 6Q140 8 135 40Q130 24 118 18Q100 30 72 22Q67 30 65 40Z', bun: 'M63 52Q60 8 100 8Q140 8 137 52Q130 26 100 20Q70 26 63 52Z', long: 'M62 60Q58 6 100 6Q142 6 138 60Q132 26 100 18Q68 26 62 60Z', wild: 'M62 44L58 24L70 26L74 10L88 18L100 6L112 18L126 10L130 26L142 24L138 44L126 28L112 32L100 24L88 32L74 28Z' }[L.hair];
    if (front) piece(front, hs, strands(front), 0.05);

    if (L.hat === 'top' || L.hat === 'bowler' || L.hat === 'cap') {
      const d = { top: 'M66 88L62 14Q100 4 138 14L134 88H172Q174 98 162 100Q100 112 38 100Q26 98 28 88Z', bowler: 'M58 84Q54 36 100 36Q146 36 142 84H160Q160 96 100 98Q40 96 40 84Z', cap: 'M56 88Q54 52 100 52Q146 52 144 88Q160 92 164 100Q120 92 56 98Z' }[L.hat];
      H(card({ size: [200, 112], d, stock: L.hatShade, margin: 2.5, density: 3, origin: [100, 100], ink: (i) => i.hatch(rect(104, 0, 96, 112), { angle: 82, gap: 4, width: 1, color: pale(L.hatShade, 0.25) }).hatch(rect(66, 0, 20, 90), { angle: 90, gap: 5, width: 1.4, color: pale(L.hatShade, 0.45) }).fill('M65 72Q100 80 135 72L134 88Q100 96 66 88Z', L.accent) }), 100, 28, 0.075);
    }
    if (L.hat === 'crown') piece('M64 30L58 0L78 14L100 0L122 14L142 0L136 30Q100 38 64 30Z', '#ffc93c', (i) => i.dots(rect(60, 18, 80, 14), { gap: 11, size: 2 }), 0.075);
    if (L.hat === 'veil') {
      piece('M58 30Q60 2 100 0Q140 2 142 30Q100 18 58 30Z', L.hatShade, (i) => i.hatch(rect(50, 0, 100, 40), { angle: 30, gap: 4, color: pale(L.hatShade, 0.35) }), 0.075);
      const map = print(200, 150, (i) => { i.c.clearRect(0, 0, 200, 150); i.fill('M54 0H146L156 130Q100 146 44 130Z', 'rgba(52,34,104,.56)').hatch('M54 0H146L156 130Q100 146 44 130Z', { angle: 45, gap: 6, width: 1, color: 'rgba(28,14,64,.9)' }).hatch('M54 0H146L156 130Q100 146 44 130Z', { angle: -45, gap: 6, width: 1, color: 'rgba(28,14,64,.9)' }); }, { density: 3 });
      this.veil = H(new THREE.Mesh(new THREE.PlaneGeometry(1.7, 1.3, 1, 1).translate(0, -0.65, 0), new THREE.MeshStandardMaterial({ map, transparent: true, alphaTest: 0.05, side: THREE.DoubleSide, roughness: 1 })), 100, 20, 0.13);
      this.veil.userData.lift = 0;
    }
    if (L.prop === 'pipe') { const pipe = H(card({ size: [70, 40], d: 'M0 6L34 10Q40 26 44 28L42 8H62L60 30Q56 38 46 36Q34 34 30 16L0 11Z', stock: '#8a4320', margin: 1.5, density: 3, thick: 0.02, origin: [0, 8] }), 113, 81, 0.09); this.jaw.attach(pipe); }
    if (L.prop === 'cane' || L.prop === 'cup' || L.prop === 'book') {
      const p = { cane: { size: [30, 210], d: 'M12 30Q10 4 20 4Q30 6 28 18L22 16Q22 10 18 12Q17 16 18 30V208H12Z', stock: '#8a4320', origin: [15, 20] }, cup: { size: [50, 40], d: 'M4 6H38V12Q50 12 48 22Q46 30 34 28Q30 36 21 36Q6 36 4 6Z', stock: '#4fb0e8', origin: [20, 30] }, book: { size: [60, 46], d: rect(2, 2, 56, 42), stock: '#c5283d', origin: [30, 40] } }[L.prop];
      const held = card({ ...p, margin: 1.5, density: 3 }); held.position.set(0, -1.08, 0.05); this.arms[1].add(held); this.held = held;
    }
    this.jawRest = this.jaw.position.y; this.seed = seeds * 1.7; this.energy = 0; this.open = 0; this.chin = 0; this.look3 = 0; this.pose = { arms: [0, 0], lean: 0, nod: 0, startle: 0 };
  }

  // lip: the mouth to wear. open: how loud, 0..1. look: where to face, -1 left to 1 right. nod: 0..1 for a reaction.
  update(t, dt, { lip = '.', open = 0, look = 0, nod = 0, still = false }) {
    const k = 1 - Math.exp(-dt * 11), slow = 1 - Math.exp(-dt * 3), p = this.pose;
    this.open += (open - this.open) * (dt > 0.2 ? 1 : k); this.energy += (open - this.energy) * (dt > 0.2 ? 1 : slow); this.look3 += (look - this.look3) * (dt > 0.2 ? 1 : 1 - Math.exp(-dt * 5));
    const w = still ? 0 : wave(t, this.seed), w2 = still ? 0 : wave(t * 1.4, this.seed + 3);
    for (const [letter, m] of Object.entries(this.mouths)) { m.visible = letter === lip; if (letter === 'A' || letter === 'O') m.scale.y = 0.5 + this.open * 0.5; } // a loud voice opens wider
    this.chin += ((CHIN[lip] || 0) - this.chin) * (dt > 0.2 ? 1 : 1 - Math.exp(-dt * 30)); this.jaw.position.y = this.jawRest - this.chin * 0.035;
    this.head.rotation.set(this.open * -0.1 + nod * 0.22 + p.nod, this.look3 * 0.42, w * 0.035 * (0.5 + this.energy) + this.look3 * -0.05);
    this.body.rotation.set(0, this.look3 * 0.2, w2 * 0.012 + p.lean * 0.12); this.body.position.y = this.open * 0.018 + p.startle * 0.07;
    this.pupils.forEach((m, i) => { m.position.x = ([84, 116][i] - 100) / PX + clamp(this.look3 * 1.4, -1, 1) * 0.038; });
    const beat = (t + this.seed) % 4.1, blink = still ? 0 : clamp(1 - Math.abs(beat - 0.12) / 0.1);
    this.lids.forEach((m) => { m.scale.y = 0.12 + blink * 0.95 - p.startle * 0.1; });
    this.brows.forEach((m) => { m.rotation.z = m.userData.tilt; m.position.y = 0.63 + this.open * 0.035 + p.startle * 0.05; });
    this.arms.forEach((m, i) => { const s = m.userData.side; m.rotation.z = s * (0.1 + this.energy * (0.34 + 0.4 * Math.max(0, i ? w : -w))) + s * p.arms[i]; });
    if (this.veil) { const l = this.veil.userData.lift; this.veil.rotation.x = -l * 2.2; this.veil.scale.set(1 - l * 0.12, 1 - l * 0.68, 1); this.veil.position.y = 0.8 + l * 0.12; this.veil.position.z = 0.13 - l * 0.16; }
  }
}
