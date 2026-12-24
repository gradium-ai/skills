// Stoke Moran, cut open: the bedroom on the left, Dr. Roylott's room on the right, and the ventilator between.
import { card, rect, oval, print, smooth, spring, walk, lerp, clamp, wave } from '../kit.js';

export default function (kit, { dolls: { watson, holmes }, doll }) {
  const { THREE } = kit, show = { light: {} };
  kit.floor((i) => { i.fill(rect(20, 14, 800, 494), '#7a5aa8'); for (let y = 14; y < 508; y += 34) i.stroke(20, y, 820, y, 1.8, '#452c70'); i.each(46, (k, r) => { const y = 14 + Math.floor(r() * 14) * 34, x = 20 + r() * 800; i.stroke(x, y, x, y + 34, 1.6, '#452c70'); i.stroke(x + 10, y + 14, x + 110, y + 17, 0.9, '#9c7cc8'); }); i.fill(oval(210, 330, 130, 52), '#d6426a').line(oval(210, 330, 118, 44), 2.4, '#ffc93c').fill(oval(210, 330, 78, 28), '#1f9a94').line(oval(210, 330, 60, 20), 2, '#ffe08a'); });

  // Bedroom: oak panels, barred shutters, a bed clamped to the floor, a bell-rope that rings nothing.
  kit.flat({ size: [500, 356], x: -1.6, z: -2.2, fold: 'front', stock: '#3f62c0', d: 'M0 30L500 0V356H0Z', ink: (i) => {
    i.hatch(rect(0, 0, 500, 356), { angle: 89, gap: 7, width: 1, color: '#3250a6' }); for (let x = 0; x < 500; x += 72) for (const [y, h] of [[36, 120], [164, 170]]) i.line(rect(x + 8, y, 56, h), 2, '#22357e').line(rect(x + 13, y + 5, 46, h - 10), 1.2, '#86a4f0');
    i.fill(rect(118, 74, 160, 150), '#1c8f8a').line(rect(118, 74, 160, 150), 8, '#fdeccb'); for (const x of [124, 200]) { i.fill(rect(x, 80, 72, 138), '#27aaa0').line(rect(x, 80, 72, 138), 2); for (let y = 90; y < 212; y += 9) i.line(`M${x + 8} ${y}H${x + 64}`, 2.6, '#0f6560'); } i.fill(rect(112, 140, 172, 12), '#8a4323').line(rect(112, 140, 172, 12), 1.2, '#e09a5a');
    i.each(34, (k, r) => { const x = r() * 500, y = r() * 340; i.line(`M${x} ${y}q${r() * 16} ${r() * 9} ${r() * 26} ${-r() * 10}`.replace(/q.*/, `L${x + 14 + r() * 16} ${y + (r() - 0.5) * 16}`), 0.9, '#22357e'); });
  } });
  // Roylott's room: plain plaster, an iron safe, a camp bed's worth of nothing.
  kit.flat({ size: [310, 340], x: 2.5, z: -2.2, fold: 'front', delay: 0.05, stock: '#b7b83a', d: 'M0 0L310 34V340H0Z', ink: (i) => i.hatch(rect(0, 0, 310, 340), { angle: 40, gap: 9, width: 1.2, color: '#98992a' }).fill(rect(206, 214, 86, 126), '#1f6a5a').line(rect(206, 214, 86, 126), 3, '#ffc93c').line(rect(216, 226, 66, 100), 1.6, '#7fd6b8').fill(oval(270, 276, 9, 9), '#ffc93c').each(7, (k, r) => i.fill(rect(28 + k * 11, 120 - 24 - r() * 12, 9, 40), ['#e2452f', '#8a4fc0', '#ffb52e'][k % 3])).fill(rect(24, 120, 84, 8), '#8a4323') });
  // The wall between, with the ventilator near the top.
  kit.flat({ size: [250, 352], x: 0.94, z: -0.98, turn: Math.PI / 2, fold: 'front', delay: 0.12, stock: '#d9744c', holes: [rect(150, 56, 40, 26)], ink: (i) => { for (let y = 0, k = 0; y < 352; y += 16, k++) for (let x = k % 2 ? -20 : 0; x < 250; x += 40) i.line(rect(x, y, 40, 16), 1.2, '#a34a2a'); i.line(rect(150, 56, 40, 26), 5, '#5f2a12'); } });
  const rope = kit.stand(new THREE.Group(), { x: 0.62, z: -1.62, fold: 'front', delay: 0.15 }), cord = card({ size: [24, 210], d: 'M9 0H15V172Q24 176 20 190L22 210H2L4 190Q0 176 9 172Z', stock: '#fff0cc', margin: 1.5, density: 3, origin: [12, 0], ink: (i) => i.hatch(rect(0, 0, 24, 176), { angle: 60, gap: 5, width: 2.4, color: '#d6303f' }) }); kit.add(cord, rope, [0, 3.3, 0]);

  // The snake: a paper S that can climb, coil and rear.
  const speckle = (i, w, h) => i.dots(rect(0, 0, w, h), { gap: 9, size: 2.6, color: '#7a3508' });
  const adder = card({ size: [44, 128], d: 'M20 128Q4 108 20 92Q34 78 18 62Q4 48 16 30Q8 18 22 2Q36 18 28 30Q18 48 32 62Q46 80 30 96Q18 110 28 128Z', stock: '#ffd21f', margin: 1.5, density: 4, ink: (i) => speckle(i, 44, 128).fill(oval(18, 17, 1.8, 1.8), '#121314').fill(oval(26, 17, 1.8, 1.8), '#121314') }); kit.add(adder, cord, [0.02, -1.5, 0.05]);

  kit.flat({ size: [70, 190], x: 0.72, z: -1.0, turn: 0.5, fold: 'front', delay: 0.3, stock: '#8a4a22', d: 'M0 190V20Q35 -14 70 20V190H60V120H10V190Z', ink: (i) => i.hatch(rect(0, 0, 70, 190), { angle: 90, gap: 6, color: '#5f2a12' }) });
  kit.flat({ size: [250, 112], x: -0.52, z: -0.95, delay: 0.4, stock: '#ff7a5c', d: 'M0 14Q10 0 28 6L34 28H206Q210 6 232 8Q250 10 250 30V112H238V88H12V112H0Z', ink: (i) => i.hatch(rect(0, 40, 250, 50), { angle: 90, gap: 25, width: 9, color: '#ffc861' }).hatch(rect(0, 40, 250, 50), { angle: 0, gap: 16, width: 4, color: '#d8465a' }).fill('M206 34Q210 8 232 10Q248 12 248 34Z', '#fffaf0').line('M206 34Q210 8 232 10Q248 12 248 34', 1.4).line('M0 40Q60 30 120 40T250 38'.replace('T250 38', 'Q190 48 250 38'), 1.6).fill(rect(0, 88, 250, 24), '#8a4a22') });
  const table = kit.flat({ size: [110, 104], x: -3.2, z: -0.55, turn: 0.2, delay: 0.35, stock: '#a35a28', d: 'M0 0H110V12H100V104H90V12H20V104H10V12H0Z', ink: (i) => i.hatch(rect(0, 0, 110, 104), { angle: 3, gap: 5, color: '#6b3312' }) });
  const lamp = kit.add(card({ size: [50, 96], d: 'M13 96L17 80H33L37 96ZM0 0'.replace('ZM0 0', 'V90L33 80V74Q44 70 43 58Q41 50 33 46V32Q33 18 25 10Q17 18 17 32V46Q9 50 7 58Q6 70 17 74V80L13 90Z'), stock: '#ffe9a0', margin: 2, density: 3, glow: 0.5, ink: (i) => i.fill(rect(0, 58, 50, 40), '#e8912c').line('M8 58H42', 1.6) }), table, [0, 1.04, 0.05]);
  const lampLight = kit.light('#ffae52', 9, 9, [-3.0, 1.9, 0.15], true), match = kit.light('#ffb85c', 0, 8, [0, 1.8, 0.6]), far = kit.light('#fff2a0', 0, 8, [3.0, 3.0, 0.5], true);

  // Light through the ventilator, falling into the bedroom.
  const ray = new THREE.Mesh(new THREE.BufferGeometry().setFromPoints([[0.92, 2.9, -1.6], [0.92, 2.66, -1.6], [-3.2, 1.1, -0.4], [0.92, 2.9, -1.6], [-3.2, 1.1, -0.4], [-3.2, 2.5, -0.4]].map((p) => new THREE.Vector3(...p))), new THREE.MeshBasicMaterial({ color: '#ffe680', transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false, vertexColors: true, blending: THREE.AdditiveBlending }));
  ray.geometry.setAttribute('color', new THREE.Float32BufferAttribute([1, 1, 1, 1, 1, 1, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0], 3)); kit.add(ray);

  kit.stand(watson.group, { x: -2.25, z: 0.7, delay: 0.75 }); kit.stand(holmes.group, { x: -0.75, z: -0.15, delay: 0.65 });
  const cane = card({ size: [14, 104], d: 'M4 0H10V104H4Z', stock: '#ffc93c', margin: 1, density: 3, origin: [7, 100] }); cane.position.set(0, -1.05, 0.08); cane.rotation.z = Math.PI - 0.25; cane.visible = false; holmes.arms[1].add(cane);

  // The doctor, already dead, on the wooden chair, looking at the ceiling.
  const chair = 'M8 210V0H18V14H92V0H102V210H92V130H18V210Z', dead = doll('roylott', { hat: 'none', brow: 'worried', hair: 'swept' }); dead.pupils.forEach((p) => { p.geometry.translate(0, 0.028, 0); });
  kit.flat({ size: [110, 210], x: 2.72, z: -0.92, delay: 0.5, fold: 'front', stock: '#8a4a22', d: chair, ink: (i) => i.line('M18 40H92M18 66H92M18 92H92', 5, '#d98a4e') });
  kit.stand(dead.group, { x: 2.72, y: -0.72, z: -0.76, delay: 0.6 });
  const band = card({ size: [92, 22], d: 'M2 8Q46 -4 90 8L90 18Q46 8 2 20Z', stock: '#ffd21f', margin: 1, density: 4, origin: [46, 11], ink: (i) => speckle(i, 92, 22) }); kit.add(band, dead.head, [0, 0.72, 0.11]);
  const rears = adder.clone(); rears.scale.setScalar(0.001); kit.add(rears, dead.head, [0.1, 0.76, 0.1]);

  show.update = (t, dt, { after, wall }) => {
    const dark = smooth(after('dark', 1.8)), gleam = after('gleam', 1.7), struck = after('strike', 4.6, 0.7), cry = after('cry', 2.6), reveal = smooth(after('reveal', 1.6)), rear = after('rear', 1.6), enter = after('reveal', 2.6, -2.2);
    const glint = gleam > 0 && gleam < 1 ? Math.sin(gleam * Math.PI) : 0, burn = struck > 0 && struck < 1 ? clamp(struck * 22) * (1 - smooth((struck - 0.72) / 0.28)) * (0.85 + 0.15 * Math.sin(wall * 31)) : 0, shriek = cry > 0 && cry < 1 ? Math.sin(cry * Math.PI) * (0.6 + 0.4 * Math.sin(wall * 47)) : 0;
    lampLight.userData.level = 9 * (1 - dark) * (0.96 + 0.04 * Math.sin(wall * 8)); lamp.userData.paper.emissiveIntensity = 0.5 * (1 - dark);
    match.userData.level = burn * 8; match.position.set(holmes.group.userData.spin.position.x + 0.35, 1.9, 0.7); far.userData.level = glint * 7 + shriek * 6 + reveal * 10; ray.material.opacity = (glint + shriek * 0.8) * 0.5;

    if (enter > 0) { walk(watson.group, [-2.25, 0.7], [-0.3, 1.45], enter); walk(holmes.group, [-0.75, -0.15], [0.95, 1.05], enter); holmes.pose.face = 0.85 * enter; watson.pose.face = 0.5 * enter; }
    else { walk(watson.group, [-2.25, 0.7], [-1.95, 0.55], 0); walk(holmes.group, [-0.75, -0.15], [-0.35, -0.3], after('strike', 0.5)); }
    const lash = after('lash', 2.6), hit = lash > 0 && lash < 1 ? Math.abs(Math.sin(lash * 15)) : 0; cane.visible = after('strike', 0.1) > 0 && after('lash', 3.2) < 1; holmes.pose.arms = [0, hit * 1.9]; if (hit) holmes.pose.lean = -0.5 * hit;
    cord.rotation.z = hit * 0.16 + Math.sin((t - 0) * 5) * 0.09 * (lash >= 1 ? Math.exp(-after('lash', 9, 2.6) * 6) : 0);
    // It comes down the rope from the hiss, and goes back up when it is struck.
    adder.visible = after('hiss', 0.1) > 0 && after('lash', 2.4) < 1; adder.position.y = lerp(lerp(-0.95, -1.9, smooth(after('hiss', 8))), -0.22, smooth(after('lash', 1.3, 1.0)));
    dead.group.visible = after('reveal', 0.1, -0.6) > 0;
    dead.pose = { arms: [0.05, 0.05], lean: 0.35, nod: -0.32, startle: 0.6, face: null }; dead.update(0, 1, { open: 0.3, look: 0.2, still: true });
    rears.scale.set(0.62, Math.max(0.001, spring(rear) * 0.66), 0.62); rears.rotation.z = rear >= 1 ? wave(wall * 1.6, 2) * 0.16 : 0;
    show.light = { tint: '#7f96ff', key: lerp(lerp(0.34, 0.015, dark), 0.14, reveal) + burn * 0.03, sky: lerp(lerp(0.5, 0.15, dark), 0.4, reveal) + burn * 0.1, rim: lerp(0.8, 0.14, dark) + reveal * 0.4 };
    show.focus = reveal > 0 ? lerp(-1, 1.6, reveal) : undefined;
  };
  return show;
}
