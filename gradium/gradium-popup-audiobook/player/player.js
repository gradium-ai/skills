// The player: a paper book that opens, turns its pages, and lets each scene perform itself.
// Everything on stage is worked out from the audio's own clock, so seeking lands on the right picture.

import * as THREE from 'three';
import { Kit, Doll, PAGE_Y, clamp, lerp, smooth, print, rect, card, random } from './kit.js';
import bareStage from './stage.js';

const $ = (id) => document.getElementById(id);
const HALF = 4.2, DEEP = 5.4, W = HALF * 200, H = DEEP * 100;
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const audio = $('audio');
const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

const book = await fetch('./book.json').then((r) => { if (!r.ok) throw new Error('book.json is missing'); return r.json(); });
await Promise.all([document.fonts.load('500 20px "IBM Plex Sans"'), document.fonts.load('20px "IBM Plex Mono"')]);
for (const s of book.scenes) for (const w of Object.keys(s.mouths)) s.mouths[w].open = bytes(s.mouths[w].open);

document.title = `${book.title}, a pop-up audiobook`;
$('book-title').innerHTML = '<b></b> <span></span>';
$('book-title').firstChild.textContent = book.title; $('book-title').firstChild.style.fontWeight = 500; $('book-title').lastChild.textContent = book.author;
$('note').textContent = book.note || 'Voiced with Gradium Full-Duplex TTS';

// --- what is being said ----------------------------------------------------------------------------------

const mouthAt = (scene, who, t) => {
  const m = scene.mouths[who]; if (!m) return { open: 0, lip: '.' };
  const x = t * scene.fps, i = Math.floor(x), f = x - i;
  return { open: lerp(m.open[i] || 0, m.open[i + 1] || 0, f) / 255, lip: m.lips[Math.floor((t + 0.03) * scene.fps / 4)] || '.' }; // a mouth lasts 4 frames
};

// Captions: a line becomes phrases of up to 12 words. Cut at punctuation; cut a longer run into equal parts.
function phrases(scene, most = 12) {
  const out = [], lines = new Map();
  for (const w of scene.words) if (!w.re && w.line != null && !w.t.startsWith('[')) lines.set(w.line, [...(lines.get(w.line) || []), w]);
  for (const [line, words] of lines) {
    const runs = [[]]; for (const w of words) { runs.at(-1).push(w); if (/[.?!,]$/.test(w.t)) runs.push([]); }
    const parts = runs.filter((r) => r.length).flatMap((r) => { const n = Math.ceil(r.length / most), size = Math.ceil(r.length / n); return Array.from({ length: n }, (_, k) => r.slice(k * size, (k + 1) * size)); });
    const merged = []; for (const p of parts) merged.length && merged.at(-1).length + p.length <= most ? merged.at(-1).push(...p) : merged.push([...p]);
    for (const m of merged) out.push({ line, who: m[0].who, a: m[0].a, b: m.at(-1).b, words: m });
  }
  return out.sort((a, b) => a.a - b.a);
}
for (const s of book.scenes) { s.phrases = phrases(s); s.reactions = s.words.filter((w) => w.re); }

const COVER = { cloth: '#2a2f86', trim: '#ffb92e', ...book.cover };

// --- the stage -------------------------------------------------------------------------------------------

let renderer = null;
try { renderer = new THREE.WebGLRenderer({ canvas: $('stage'), antialias: true, powerPreference: 'high-performance' }); } catch { document.body.classList.add('flat'); }

const world = new THREE.Scene(), camera = new THREE.PerspectiveCamera(26, 1, 0.1, 80), paper = new THREE.Group();
const turnBox = new THREE.Group();
world.background = new THREE.Color('#000'); // nothing outside the book: only the paper has color
world.add(paper); paper.add(turnBox);

const sky = new THREE.HemisphereLight('#f4f1ff', '#a8705a', 1.5), key = new THREE.SpotLight('#fff0d8', 500, 0, 0.5, 0.7, 2), rim = new THREE.DirectionalLight('#ffffff', 0.5);
key.position.set(-5.2, 9.6, 8.6); key.target.position.set(0.2, 0.7, -0.4); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0006; key.shadow.normalBias = 0.02; key.shadow.radius = 5; key.shadow.camera.near = 5; key.shadow.camera.far = 26;
rim.position.set(6, 5, -6); world.add(sky, key, key.target, rim);

// --- the book --------------------------------------------------------------------------------------------

const sheet = (color, extra) => new THREE.MeshStandardMaterial({ color, roughness: 1, ...extra });
const edges = print(256, 64, (i) => { i.fill(rect(0, 0, 256, 64), '#f6e8cc'); i.each(26, (k, r) => i.stroke(0, k * 2.5, 256, k * 2.5 + (r() - 0.5), 0.8, r() < 0.4 ? '#c9ab7c' : '#e2cba0')); }, { density: 2 });

function halfOfPage(side) { // a flat page, with its share of the spread's print
  const g = new THREE.PlaneGeometry(HALF, DEEP), uv = g.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setX(i, (uv.getX(i) + (side > 0 ? 1 : 0)) / 2);
  const m = new THREE.Mesh(g, sheet('#ffffff')); m.rotation.x = -Math.PI / 2; m.position.set((side * HALF) / 2, 0.001, 0); m.receiveShadow = true; return m;
}
function board(side) { // cover board and page block. The page surface is at y 0 of this group.
  const g = new THREE.Group(), cloth = sheet(COVER.cloth), block = sheet('#ffffff', { map: edges });
  const cover = new THREE.Mesh(new THREE.BoxGeometry(HALF + 0.14, 0.045, DEEP + 0.26), cloth), pages = new THREE.Mesh(new THREE.BoxGeometry(HALF - 0.02, 0.25, DEEP), block);
  cover.position.set(side * (HALF + 0.14) / 2, -0.275, 0); pages.position.set((side * HALF) / 2, -0.127, 0);
  for (const m of [cover, pages]) { m.castShadow = m.receiveShadow = true; g.add(m); }
  g.userData.page = halfOfPage(side); g.add(g.userData.page); g.position.y = PAGE_Y; return g;
}
const right = board(1), left = board(-1); turnBox.add(right, left);

// The cover shows the book's own voices: every scene as rows of dots, sized by loudness.
{
  const w = 868, h = 1132;
  const map = print(w, h, (i) => {
    i.fill(rect(0, 0, w, h), COVER.cloth).line(rect(34, 34, w - 68, h - 68), 5, COVER.trim).line(rect(46, 46, w - 92, h - 92), 1.6, COVER.trim); for (const [x, y] of [[40, 40], [w - 40, 40], [40, h - 40], [w - 40, h - 40]]) i.fill(`M${x} ${y - 20}L${x + 20} ${y}L${x} ${y + 20}L${x - 20} ${y}Z`, COVER.trim);
    let size = 104; const c = i.c, words = book.title.split(' '), rows = [];
    const wrap = () => { rows.length = 0; let row = ''; c.font = `400 ${size}px "IBM Plex Sans"`; for (const x of words) { const next = row ? `${row} ${x}` : x; if (c.measureText(next).width > w - 160 && row) { rows.push(row); row = x; } else row = next; } rows.push(row); };
    do { wrap(); size -= 4; } while (rows.length > 4 || rows.some((r) => c.measureText(r).width > w - 150)); size += 4;
    rows.forEach((r, k) => i.text(r, 76, 140 + k * size * 1.02, size, '#fff6e2', { align: 'left' }));
    i.text(book.author, 80, 140 + rows.length * size * 1.02 + 6, 34, COVER.trim, { align: 'left' });
    const top = 140 + rows.length * size + 120, cols = 50, lanes = book.scenes.flatMap((s) => s.cast.map((who) => ({ s, who }))), rowsPer = Math.max(1, Math.floor((h - 90 - top) / 15 / lanes.length)), step = (h - 92 - top) / (lanes.length * rowsPer);
    lanes.forEach(({ s, who }, l) => { const m = s.mouths[who].open; for (let r = 0; r < rowsPer; r++) for (let k = 0; k < cols; k++) {
      const a = Math.floor(((r * cols + k) / (rowsPer * cols)) * m.length), b = Math.floor(((r * cols + k + 1) / (rowsPer * cols)) * m.length); let v = 0; for (let j = a; j < b; j++) v += m[j]; v /= Math.max(1, b - a) * 255;
      c.fillStyle = v > 0.05 ? book.characters[who].color : 'rgba(255,255,255,.16)'; c.beginPath(); c.arc(82 + (k * (w - 164)) / (cols - 1), top + (l * rowsPer + r) * step, v > 0.05 ? 2 + v * 7 : 1.3, 0, 7); c.fill(); } });
  }, { density: 1.6 });
  const art = new THREE.Mesh(new THREE.PlaneGeometry(HALF + 0.14, DEEP + 0.26), sheet('#ffffff', { map }));
  art.quaternion.setFromEuler(new THREE.Euler(0, 0, Math.PI)).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(-Math.PI / 2, 0, 0)));
  art.position.set(-(HALF + 0.14) / 2, -0.3, 0); art.receiveShadow = true; left.add(art);
}

// The leaf that turns. Its strips follow a bent line, like paper with air under it.
const leaf = (() => {
  const N = 26, group = new THREE.Group(), faces = [0, 1].map((back) => {
    const g = new THREE.PlaneGeometry(HALF, DEEP, N, 1), uv = g.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setX(i, back ? (1 - uv.getX(i)) / 2 : (1 + uv.getX(i)) / 2);
    const m = new THREE.Mesh(g, sheet('#ffffff', { side: back ? THREE.BackSide : THREE.FrontSide })); m.castShadow = !back; m.receiveShadow = true; group.add(m); return m;
  });
  group.position.y = PAGE_Y + 0.004; group.visible = false; turnBox.add(group);
  return { group, front: faces[0], back: faces[1], bend(u) {
    const angle = Math.PI * smooth(u), curl = Math.sin(Math.PI * u) * 1.15; let x = 0, y = 0; const xs = [0], ys = [0];
    for (let k = 1; k <= N; k++) { const a = clamp(angle + curl * (0.42 - k / N), 0, Math.PI); x += Math.cos(a) * (HALF / N); y += Math.sin(a) * (HALF / N); xs.push(x); ys.push(y); }
    for (const m of faces) { const p = m.geometry.attributes.position; for (let i = 0; i < p.count; i++) { const k = i % (N + 1); p.setXYZ(i, xs[k], ys[k], i > N ? DEEP / 2 : -DEEP / 2); } p.needsUpdate = true; m.geometry.computeVertexNormals(); }
  } };
})();

const blank = print(W, H, (i) => i.fill(rect(0, 0, W, H), '#fbefd6'), { density: 1 });
function spread(scene, ink, n) {
  return print(W, H, (i) => {
    i.fill(rect(0, 0, W, H), '#fbefd6'); ink?.(i);
    const g = i.c.createLinearGradient(W / 2 - 46, 0, W / 2 + 46, 0); g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(0.5, 'rgba(60,20,30,.42)'); g.addColorStop(1, 'rgba(0,0,0,0)'); i.c.fillStyle = g; i.c.fillRect(0, 0, W, H);
    i.text(scene.title, 30, H - 17, 13, '#7a2a3a', { align: 'left' }).text(String(n), W - 30, H - 17, 12, '#7a2a3a', { align: 'right', mono: true });
  }, { density: 2.4 });
}

// --- scenes ----------------------------------------------------------------------------------------------

async function build(n) {
  const scene = book.scenes[n], kit = new Kit(), dolls = {};
  for (const who of scene.cast) dolls[who] = new Doll({ ...book.characters[who].look, ...scene.looks?.[who] }, book.characters[who].color);
  const at = (cue) => scene.cues[cue] ?? Infinity;
  let make = bareStage;
  if (book.sets.includes(scene.set)) make = (await import(`./sets/${scene.set}.js`)).default;
  const stage = { scene, n, kit, dolls, at, show: make(kit, { dolls, at, scene, doll: (who, look) => new Doll({ ...book.characters[who]?.look, ...look }) }) || {}, map: null };
  for (const who of scene.cast) if (!dolls[who].group.parent) { console.error(`${scene.set}.js does not place ${who}: kit.stand(dolls.${who}.group, { x, z })`); kit.stand(dolls[who].group, { delay: 0.7 }); dolls[who].group.visible = false; }
  stage.map = spread(scene, kit.floorMap, n + 1); kit.unfold(0); turnBox.add(kit.root);
  stage.close = () => { kit.dispose(); stage.map.dispose(); };
  return stage;
}

const last = { wall: 0 }, view = { yaw: 0, pitch: 0, focus: 0, open: 0 };
let now = null, busy = false, playing = false, clock = 0, up = 0;

function perform(t, dt, wall, snap) {
  const { scene, dolls, show } = now, live = {}, step = snap ? 1 : dt;
  for (const who of scene.cast) live[who] = mouthAt(scene, who, playing || t > 0 ? t : 0);
  let phrase = null; for (const p of scene.phrases) { if (p.a <= t + 0.05) phrase = p; else break; }
  const to = phrase ? scene.lines[phrase.line]?.to : null, speaker = phrase && t < phrase.b + 1.2 ? phrase.who : null;
  const spot = (who) => dolls[who].group.parent.parent.position.x + dolls[who].group.position.x;
  const after = (cue, seconds = 1, delay = 0) => clamp((t - (scene.cues[cue] ?? Infinity) - delay) / seconds);
  for (const d of Object.values(dolls)) d.pose = { arms: [0, 0], lean: 0, nod: 0, startle: 0, face: null };
  show.update?.(t, step, { after, live, speaker, wall });
  for (const who of scene.cast) {
    const target = who === speaker ? to : speaker;
    const look = target && dolls[target] && target !== who ? clamp((spot(target) - spot(who)) / 1.6, -1, 1) : 0;
    const face = dolls[who].pose.face, facing = face == null ? look : face;
    const re = scene.reactions.find((w) => w.who === who && t >= w.a - 0.1 && t < w.b + 0.3);
    dolls[who].update(wall, step, { lip: playing ? live[who].lip : '.', open: playing ? live[who].open : 0, look: facing, nod: re ? Math.sin(clamp((t - re.a + 0.1) / (re.b - re.a + 0.4)) * Math.PI) : 0, still: calm });
  }
  const light = { key: 1, sky: 1, rim: 1, ...show.light };
  const on = smooth(up);
  key.intensity = 500 * lerp(1, light.key, on); sky.intensity = 1.5 * lerp(1, light.sky, on); rim.intensity = 0.5 * light.rim; sky.color.set('#f4f1ff').lerp(tint.set(light.tint || '#f4f1ff'), on * (light.tinted ?? 1));
  for (const l of now.kit.lights) l.intensity = l.userData.level * on;
  view.focus += ((calm ? 0 : show.focus ?? (speaker ? spot(speaker) : 0)) - view.focus) * (snap ? 1 : 1 - Math.exp(-dt * 0.9));
  caption(scene, phrase, t);
}

const tint = new THREE.Color(); let shown = null;
function caption(scene, phrase, t) {
  if (phrase !== shown) {
    shown = phrase; $('line').replaceChildren(); $('who').style.visibility = phrase ? 'visible' : 'hidden';
    if (phrase) { $('who').lastChild.textContent = book.characters[phrase.who].name; $('who').firstChild.style.background = book.characters[phrase.who].color; for (const w of phrase.words) { const s = document.createElement('span'); s.textContent = `${w.t} `; $('line').append(s); } }
  }
  if (phrase) phrase.words.forEach((w, i) => $('line').children[i].classList.toggle('on', t >= w.a - 0.04));
}

// --- lanes: one row of dots per voice, sized by loudness, colored once heard -------------------------------
const lanes = $('lanes'), pen = lanes.getContext('2d'); let laneKey = '';
function drawLanes(force) {
  if (!now) return; const { scene } = now, w = lanes.clientWidth, h = lanes.clientHeight, step = 7, cols = Math.max(20, Math.floor(w / step)), k = `${scene.id}${w}${h}${Math.floor((clock / scene.seconds) * cols)}`;
  if (!force && k === laneKey) return; laneKey = k; const dpr = Math.min(devicePixelRatio, 2);
  if (lanes.width !== Math.round(w * dpr) || lanes.height !== Math.round(h * dpr)) { lanes.width = Math.round(w * dpr); lanes.height = Math.round(h * dpr); }
  pen.setTransform(dpr, 0, 0, dpr, 0, 0); pen.clearRect(0, 0, w, h); const gap = h / scene.cast.length, head = (clock / scene.seconds) * cols;
  scene.cast.forEach((who, r) => { const m = scene.mouths[who].open; for (let c = 0; c < cols; c++) {
    const a = Math.floor((c / cols) * m.length), b = Math.floor(((c + 1) / cols) * m.length); let v = 0; for (let j = a; j < b; j++) v = Math.max(v, m[j]); v /= 255; const loud = v > 0.12;
    pen.fillStyle = loud ? (c <= head ? book.characters[who].color : 'rgba(255,255,255,.4)') : 'rgba(255,255,255,.16)'; pen.beginPath(); pen.arc((c + 0.5) * (w / cols), gap * (r + 0.5), loud ? 1 + v * 2.2 : 0.8, 0, 7); pen.fill(); } });
  pen.fillStyle = '#fff6e2'; pen.fillRect(clamp(clock / scene.seconds) * (w - 1), 0, 1, h);
  const mm = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`; $('time').textContent = `${mm(clock)} / ${mm(scene.seconds)}`;
  lanes.setAttribute('aria-valuemax', Math.round(scene.seconds)); lanes.setAttribute('aria-valuenow', Math.round(clock)); lanes.setAttribute('aria-valuetext', `${mm(clock)} of ${mm(scene.seconds)}`);
}

// --- transport -------------------------------------------------------------------------------------------

let pace = 1;
const tween = (seconds, f) => new Promise((done) => { const t0 = performance.now(), ms = (calm ? 0.35 : 1) * pace * seconds * 1000; (function go() { const u = clamp((performance.now() - t0) / ms); f(u); u < 1 ? setTimeout(go, 12) : done(); })(); });
const setPlaying = (on) => { playing = on; $('play').textContent = on ? 'Pause' : 'Play'; };
async function play() { try { await audio.play(); setPlaying(true); } catch { setPlaying(false); } }
function pause() { audio.pause(); setPlaying(false); }
function seek(t) { if (!now) return; clock = clamp(t, 0, now.scene.seconds - 0.05); audio.currentTime = clock; last.snap = true; drawLanes(true); }

function dress(stage) {
  now = stage; clock = 0; shown = undefined; laneKey = ''; last.snap = true;
  $('scene-title').textContent = stage.scene.title; [...$('scenes').children].forEach((b, i) => (i === stage.n ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current')));
  audio.src = stage.scene.audio; audio.load();
}
const unfold = (a, b, s) => tween(s, (u) => { up = lerp(a, b, u); now.kit.unfold(up); });

async function openBook() {
  if (busy || now) return; busy = true; document.body.dataset.state = 'open';
  // Browsers allow sound only from a click, so wake the audio element inside this one.
  audio.muted = true; audio.src = book.scenes[0].audio; const woken = audio.play().then(() => audio.pause(), () => {});
  const stage = await build(0); left.userData.page.material.map = right.userData.page.material.map = stage.map; left.userData.page.material.needsUpdate = right.userData.page.material.needsUpdate = true;
  await woken; audio.muted = false; dress(stage);
  await tween(1.7, (u) => { view.open = smooth(u); }); await unfold(0, 1, 2.1); busy = false; play();
}

async function turnTo(n) {
  if (busy || !now || n === now.n || !book.scenes[n]) return; busy = true; pause(); document.body.classList.add('turning');
  const forward = n > now.n, old = now, coming = build(n); await unfold(1, 0, 0.8); const next = await coming, L = left.userData.page.material, R = right.userData.page.material;
  old.kit.root.visible = false; const [a, b] = forward ? [old, next] : [next, old];
  leaf.front.material.map = a.map; leaf.back.material.map = b.map; L.map = a.map; R.map = b.map; for (const m of [L, R, leaf.front.material, leaf.back.material]) m.needsUpdate = true;
  leaf.bend(forward ? 0 : 1); leaf.group.visible = true; await tween(1.1, (u) => leaf.bend(forward ? u : 1 - u)); leaf.group.visible = false; L.map = R.map = next.map;
  dress(next); document.body.classList.remove('turning'); old.close(); await unfold(0, 1, 1.9); busy = false; play();
}

async function closeBook() {
  if (busy) return; busy = true; pause(); await unfold(1, 0, 0.9); $('open').textContent = 'Read it again'; document.body.dataset.state = 'closed';
  await tween(1.6, (u) => { view.open = 1 - smooth(u); }); now.close(); now = null; busy = false;
}

audio.addEventListener('ended', () => {
  const done = now; setPlaying(false); clock = done.scene.seconds;
  setTimeout(() => { if (now !== done || playing || clock < done.scene.seconds) return; done.n + 1 < book.scenes.length ? turnTo(done.n + 1) : closeBook(); }, 900);
});
$('open').onclick = openBook; $('play').onclick = () => { if (busy) return; playing ? pause() : play(); };
book.scenes.forEach((s, i) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = i + 1; b.title = s.title; b.setAttribute('aria-label', `Scene ${i + 1}: ${s.title}`); b.onclick = () => turnTo(i); $('scenes').append(b); });
const scrub = (e) => { const r = lanes.getBoundingClientRect(); seek(((e.clientX - r.left) / r.width) * now.scene.seconds); };
lanes.onpointerdown = (e) => { if (busy) return; lanes.setPointerCapture(e.pointerId); scrub(e); lanes.onpointermove = scrub; }; lanes.onpointerup = lanes.onpointercancel = () => { lanes.onpointermove = null; };
addEventListener('keydown', (e) => {
  if (document.body.dataset.state !== 'open' || busy || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === ' ' && e.target.tagName !== 'BUTTON') { e.preventDefault(); playing ? pause() : play(); }
  if (e.key === 'ArrowRight') { e.preventDefault(); seek(clock + 5); } if (e.key === 'ArrowLeft') { e.preventDefault(); seek(clock - 5); }
});
$('stage').onpointerdown = (e) => { const x = e.clientX, y = e.clientY, a = view.yaw, b = view.pitch; $('stage').setPointerCapture(e.pointerId); $('stage').onpointermove = (m) => { view.yaw = clamp(a - (m.clientX - x) * 0.003, -0.6, 0.6); view.pitch = clamp(b + (m.clientY - y) * 0.002, -0.14, 0.5); }; };
$('stage').onpointerup = $('stage').onpointercancel = () => { $('stage').onpointermove = null; };

// --- frame -----------------------------------------------------------------------------------------------

const eye = new THREE.Vector3(), aim = new THREE.Vector3();
let hold = false;
function frame(wallMs) {
  requestAnimationFrame(frame); if (hold) return;
  const wall = wallMs / 1000, dt = Math.min(0.1, wall - last.wall || 0); last.wall = wall;
  if (now && playing) { clock += dt; const off = audio.currentTime - clock; if (Math.abs(off) > 0.25) clock = audio.currentTime; else clock += off * 0.12; }
  if (now) { perform(clock, playing ? dt : last.snap ? 1 : dt * 0.999, wall, last.snap); last.snap = false; drawLanes(); }
  if (renderer) render(wall);
}
function render(wall) {
    const w = innerWidth, h = innerHeight, dpr = Math.min(devicePixelRatio, 2);
    if (last.w !== w || last.h !== h) { last.w = w; last.h = h; renderer.setPixelRatio(dpr); renderer.setSize(w, h, false); }
    const o = view.open, foot = (document.body.dataset.state === 'open' ? $('deck') : document.querySelector('main')).offsetHeight, head = lerp(24, h > 560 ? 64 : 20, o), room = h - lerp(foot, foot - 92, o) - head;
    camera.aspect = w / h; const tan = Math.tan((camera.fov * Math.PI) / 360), wide = lerp(5.2, w / room < 1.05 ? 5.6 : 8.9, o), tall = lerp(6.6, 4.9, o);
    const far = Math.max((tall / 2 / tan) * (h / room), wide / 2 / tan / camera.aspect), pitch = lerp(0.98, 0.24, o) + view.pitch * o, yaw = view.yaw * o + (calm ? 0 : Math.sin(wall * 0.21) * 0.012);
    const pan = o * view.focus * (w / room < 1.05 ? 0.82 : 0.1); aim.set(pan, lerp(0.3, 1.86, o), lerp(0.1, -0.5, o));
    eye.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch)).multiplyScalar(far).add(aim); camera.position.copy(eye); camera.lookAt(aim);
    camera.setViewOffset(w, h, 0, (h - room) / 2 - head, w, h);
    left.rotation.z = -Math.PI * (1 - o); turnBox.position.x = (-HALF / 2) * (1 - o);
    renderer.render(world, camera);
}
// The picture at one moment, exactly: the three seconds before it are played through at 30 fps, silently.
function still(t, seconds = 3) {
  hold = true; audio.pause(); const was = playing; playing = true; const n = Math.round(Math.min(seconds, t) * 30);
  for (let k = n; k >= 0; k--) { clock = t - k / 30; perform(clock, 1 / 30, 100 + clock, k === n); }
  drawLanes(true); render(100 + t); playing = was; return clock;
}
// The next frame of a film: call it with rising times after still() to render the scene picture by picture.
function roll(t) { const was = playing, dt = t - clock; hold = playing = true; clock = t; perform(t, dt, 100 + t, false); drawLanes(true); render(100 + t); playing = was; return t; }
if (renderer) { renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.toneMapping = THREE.NoToneMapping; }
left.userData.page.material.map = right.userData.page.material.map = blank;
document.body.dataset.state = 'closed'; $('open').disabled = false; requestAnimationFrame(frame);
if (/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) window.popup = { still, roll, set pace(v) { pace = v; }, resume: () => { hold = false; last.snap = true; }, seek, turnTo, openBook, closeBook, play, pause, view, book, stats: () => renderer?.info, get now() { return now; }, get clock() { return clock; }, get busy() { return busy; } };
