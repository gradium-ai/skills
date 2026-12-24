import room from './room.js';
import { smooth, spring, walk, lerp, clamp } from '../kit.js';

export default function (kit, { dolls: { watson, holmes, roylott }, at }) {
  const { THREE } = kit, set = room(kit, { slipper: true }), show = { light: {} };
  kit.stand(watson.group, { x: -2.35, z: 0.75, delay: 0.75 });
  kit.stand(holmes.group, { x: 1.55, z: 0.25, delay: 0.65 });
  roylott.group.scale.setScalar(1.045); // his hat brushes the cross bar
  kit.stand(roylott.group, { x: -0.13, z: -2.42, delay: 0.1 });
  const hall = kit.light('#ffc46b', 0, 7, [0.35, 1.9, -2.3]);

  // The poker is a rod that can really bend.
  const steel = new THREE.MeshStandardMaterial({ color: '#dbe6f5', roughness: 0.35, metalness: 0.55 }), poker = new THREE.Mesh(new THREE.BufferGeometry(), steel); poker.castShadow = true; let bent = -1;
  function bend(b) { if (Math.abs(b - bent) < 0.004) return; bent = b; const pts = []; let x = 0, y = 0; for (let k = 0; k <= 20; k++) { const a = (k / 20 - 0.5) * 3.3 * b; pts.push(new THREE.Vector3(x, y, 0)); x += Math.cos(a) * 0.075; y += Math.sin(a) * 0.075; } const m = pts[10].clone(); pts.forEach((p) => p.sub(m)); poker.geometry.dispose(); poker.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 30, 0.032, 8); }
  bend(0); kit.add(poker);
  const v = (x, y, z) => new THREE.Vector3(x, y, z), rest = v(0.78, 0.74, -1.62), grate = v(2.1, 0.32, -1.62), a = v(), b = v();
  const place = (p, rx, rz, spin = 0) => { poker.position.copy(p); poker.rotation.set(rx, spin, rz); };
  const chest = (d, y) => { const s = d.group.userData.spin.position; return a.set(s.x, s.y + y, s.z + 0.34); };

  show.update = (t, dt, { after, wall }) => {
    poker.visible = kit.up > 0.96;
    const burst = after('burst', 0.55), step = after('step', 1.5), exit = after('exit', 1.35), shut = after('exit', 0.22, 1.22);
    set.door.rotation.y = -spring(burst) * 1.95 * (1 - smooth(shut));
    hall.userData.level = 3.2 * smooth(burst) * (1 - shut);
    if (exit > 0) walk(roylott.group, [-0.2, 0.35], [-0.13, -2.42], exit); else walk(roylott.group, [-0.13, -1.95], [-0.2, 0.35], step);
    if (burst < 1 && exit === 0) roylott.group.userData.spin.position.z = lerp(-2.42, -1.95, smooth(burst));
    roylott.group.visible = burst > 0 && shut < 1;
    const jolt = burst > 0 ? Math.exp(-(t - at('burst')) * 5) : 0; kit.root.rotation.z = Math.sin(t * 70) * 0.006 * jolt;
    watson.pose.startle = holmes.pose.startle = jolt * 1.6;

    const seize = after('seize', 0.7), hurl = after('hurl', 0.75, 0.5), pick = after('pickup', 0.8), fix = after('straighten', 1.3);
    const force = after('bend', 1.6); bend(smooth(force) * (1 - smooth(fix)));
    if (pick > 0) { b.copy(chest(holmes, 1.34)); place(a.copy(grate).lerp(b, smooth(pick)), 0, 0); holmes.pose.arms = [0.75 * pick, 0.75 * pick]; if (fix > 0 && fix < 1) { poker.position.x += Math.sin(wall * 60) * 0.008; holmes.pose.lean = Math.sin(fix * 3) * 0.3; } }
    else if (hurl > 0) { b.copy(grate); place(chest(roylott, 1.5).lerp(b, hurl), hurl * 0.4, hurl * 9, 0); poker.position.y += Math.sin(hurl * Math.PI) * 1.1; roylott.pose.arms = [0.2, 1.5 * (1 - hurl)]; roylott.pose.lean = -Math.sin(hurl * 3) * 0.8; }
    else if (seize > 0) { b.copy(chest(roylott, 1.5)); place(a.copy(rest).lerp(b, smooth(seize)), 0, lerp(1.45, 0, seize)); roylott.pose.arms = [0.85 * seize, 0.85 * seize]; if (force > 0 && force < 1) { poker.position.x += Math.sin(wall * 70) * 0.012; roylott.pose.startle = 0.5; } }
    else place(rest, -0.16, 1.45);
    set.storm(0, wall); set.burn(wall);
    show.light = { key: lerp(1, 0.78, smooth(burst) * (1 - shut)) };
  };
  return show;
}
