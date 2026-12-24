// The stage used when a scene has no set of its own: a toy theatre with a sunset, hills, clouds and curtains.
import { rect, oval, smooth, wave } from './kit.js';

export default function (kit, { dolls, scene }) {
  kit.floor((i) => { const f = rect(20, 14, 800, 494); i.fill(f, '#e8a653'); for (let y = 14; y < 508; y += 34) i.stroke(20, y, 820, y, 1.6, '#a9622a'); i.each(40, (k, r) => { const y = 14 + Math.floor(r() * 14) * 34, x = 30 + r() * 780; i.stroke(x, y, x, y + 34, 1.4, '#a9622a'); i.stroke(x + 12, y + 12, x + 90, y + 15, 0.8, '#f7c57c'); }); });
  kit.flat({ size: [740, 350], stock: '#3f9fd8', z: -2.25, fold: 'front', d: 'M0 350V70Q370 -60 740 70V350Z', ink: (i) => {
    ['#2f86c9', '#4fa9dd', '#7cc6e8', '#ffd9a0', '#ffb877', '#ff9466'].forEach((c, k) => i.fill(`M0 ${k * 48}Q185 ${k * 48 - 26} 370 ${k * 48}T740 ${k * 48}V350H0Z`.replace(/T740 (\d+)/, (_, y) => `Q555 ${+y + 26} 740 ${y}`), c)); i.fill(oval(520, 232, 46, 46), '#fff0b3').line(oval(520, 232, 58, 58), 2, '#fff0b3');
  } });
  kit.flat({ size: [720, 130], x: 0, z: -2.02, fold: 'front', delay: 0.1, stock: '#3f9a62', d: 'M0 130V70Q120 -20 260 56Q360 0 480 50Q600 -10 720 64V130Z', ink: (i) => i.hatch(rect(0, 0, 720, 130), { angle: 80, gap: 9, width: 1.4, color: '#2c7a4b' }).each(26, (k, r) => { const x = 20 + r() * 680, y = 70 + r() * 50; i.fill(oval(x, y, 4, 4), ['#ff6b8a', '#ffd23f', '#fff6e2'][k % 3]); }) });
  const clouds = [[-2.2, 2.55, 0.35], [0.3, 2.9, 0.3], [2.3, 2.45, 0.42]].map(([x, y, k], n) => {
    const Y = 330 - y * 100, c = kit.flat({ size: [190, 330], x, z: -1.75 + n * 0.14, fold: 'front', delay: 0.15 + k * 0.4, stock: '#fffaf0', d: `M94 330V${Y + 60}Q10 ${Y + 66} 14 ${Y + 36}Q20 ${Y + 8} 56 ${Y + 16}Q72 ${Y - 26} 112 ${Y - 6}Q136 ${Y - 16} 146 ${Y + 14}Q186 ${Y + 20} 172 ${Y + 46}Q160 ${Y + 66} 98 ${Y + 60}V330Z`, ink: (i) => i.hatch(rect(0, 0, 190, 330), { angle: 14, gap: 7, width: 1.6, color: '#ffc9b8' }) });
    return { c, x };
  });
  for (const s of [-1, 1]) {
    const m = kit.flat({ size: [150, 350], x: s * 3.5, z: -0.5, turn: -s * 0.35, fold: 'front', delay: 0.25, stock: '#c5283d', d: 'M0 0H150Q140 140 96 190Q70 214 74 236Q96 290 84 350H0Z', ink: (i) => { for (let x = 4, k = 0; x < 150; x += 13, k++) i.line(`M${x} 0Q${x * 0.94} 150 ${x * 0.56} 214Q${x * 0.6} 280 ${x * 0.58} 350`, 3, k % 2 ? '#8f1730' : '#ec5a5f'); i.fill('M0 206L76 214L74 230L0 226Z', '#ffc93c'); } });
    m.scale.x = -s; // mirror the right-hand curtain
  }
  const cast = scene.cast, mid = (cast.length - 1) / 2, spots = { 2: [-1.15, 1.15], 3: [-2.1, 0, 2.1] }[cast.length] || cast.map((_, i) => (i - mid) * 1.9);
  cast.forEach((who, i) => kit.stand(dolls[who].group, { x: spots[i], z: 0.3 + Math.abs(i - mid) * 0.35, delay: 0.35 + i * 0.15 }));
  return { update(t, dt, { speaker, wall }) {
    clouds.forEach(({ c, x }, n) => { c.userData.spin.position.x = x + wave(wall * 0.12, n) * 0.25; });
    cast.forEach((who, i) => { const s = dolls[who].group.userData.spin, z = 0.3 + Math.abs(i - mid) * 0.35 + (who === speaker ? 0.35 : 0); s.position.z += (z - s.position.z) * (1 - Math.exp(-dt * 3)); });
  } };
}
