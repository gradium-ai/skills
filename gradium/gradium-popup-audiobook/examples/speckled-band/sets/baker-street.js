import room, { flash } from './room.js';
import { smooth, spring, walk, lerp, clamp } from '../kit.js';

export default function (kit, { dolls: { watson, holmes, helen }, at }) {
  const set = room(kit);
  kit.stand(watson.group, { x: 2.75, z: 0.75, delay: 0.75 });
  kit.stand(holmes.group, { x: 1.0, z: 0.15, delay: 0.65 });
  kit.stand(helen.group, { x: -2.62, z: -1.0, delay: 0.85 });
  const show = { light: {} };
  // Lightning on the scream, on "It was the band!", and a few quieter strokes between.
  const strokes = [2.2, 6.1, 9.4, 17.5, 24].map((s) => at('storm') + s).concat(at('band') - 1.4, at('band'));
  show.update = (t, dt, { after, wall }) => {
    const rise = after('rise', 1), cross = after('rise', 3.2, 0.9), leave = after('leave', 2.6);
    if (leave > 0) walk(helen.group, [-1.15, 0.35], [-3.6, 1.9], leave);
    else walk(helen.group, [-2.62, -1.0], [-1.15, 0.35], cross, lerp(-0.62, 0, smooth(rise)));
    helen.group.userData.spin.rotation.y = -smooth(clamp(leave * 1.4 - 0.4)) * 1.5; helen.group.visible = leave < 1;
    helen.veil.userData.lift = smooth(after('veil-up', 0.9)) * (1 - smooth(after('veil-down', 0.7)));
    const s = after('start', 1.8), w = after('wrist', 0.8) * (1 - after('wrist', 1.2, 7));
    if (s > 0 && s < 1) { helen.pose.startle = Math.exp(-s * 5) * 2; helen.pose.arms = [0.7 * (1 - s), 0.7 * (1 - s)]; }
    if (w > 0) { helen.pose.arms = [0, 1.15 * spring(w)]; holmes.pose.lean = 0.7 * smooth(w); }
    const storm = smooth(after('storm', 2)) * (1 - smooth(after('storm-end', 2.5)));
    if (storm > 0) helen.pose.startle += clamp(1 - Math.abs(t - at('band')) / 1.2) * 0.8;
    const bolt = strokes.reduce((v, x) => v + flash(t - x), 0) * storm;
    set.storm(storm, wall); set.burn(wall);
    show.light = { tint: '#8fa8ff', tinted: storm, key: lerp(1, 0.2, storm) + bolt * 1.1, sky: lerp(1, 0.32, storm) + bolt * 1.6, rim: 1 + bolt * 5 };
  };
  return show;
}
