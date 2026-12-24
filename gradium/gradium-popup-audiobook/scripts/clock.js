// Runs before the page when film.py films it: time moves only when the camera says so, and the audio element
// follows that clock. So a slow computer drops no frames, and two takes of the same second are identical.
(() => {
  const hop = new MessageChannel(), waiting = []; hop.port1.onmessage = () => waiting.shift()?.();
  const breathe = () => new Promise((r) => { waiting.push(r); hop.port2.postMessage(0); });
  const realTimeout = window.setTimeout.bind(window), nap = (ms) => new Promise((r) => realTimeout(r, ms));
  let now = 0, id = 1, timers = [], frames = [];
  performance.now = () => now;
  window.setTimeout = (f, ms = 0, ...a) => { timers.push({ id, due: now + Math.max(1, ms), f: () => f(...a) }); return id++; };
  window.clearTimeout = (k) => { timers = timers.filter((t) => t.id !== k); };
  window.requestAnimationFrame = (f) => { frames.push(f); return id++; };

  // The audio element makes no sound here. It only keeps time, and notes when each scene starts.
  const M = HTMLMediaElement.prototype, starts = {}; let from = 0, at = 0, on = false, el = null;
  const time = () => (on ? from + (now - at) / 1000 : from), length = () => window.popup?.now?.scene.seconds ?? Infinity;
  M.play = function () { el = this; from = time(); at = now; on = true; if (!this.muted) starts[window.popup.now.scene.id] ??= now / 1000; return Promise.resolve(); };
  M.pause = function () { from = time(); on = false; };
  M.load = function () { from = 0; on = false; };
  Object.defineProperty(M, 'currentTime', { get: () => time(), set: (v) => { from = v; at = now; } });

  // A set is a file that loads in real time: wait for it before moving the clock.
  const loaded = async () => { for (let k = 0; k < 1000 && window.popup?.busy && !timers.length; k++) await nap(5); };
  async function step(ms) {
    const end = now + ms;
    for (;;) {
      await loaded(); timers.sort((a, b) => a.due - b.due);
      if (!timers.length || timers[0].due > end) break;
      const t = timers.shift(); now = Math.max(now, t.due); t.f(); await breathe();
    }
    now = end;
    if (on && !el.muted && time() >= length()) { from = length(); on = false; el.dispatchEvent(new Event('ended')); await breathe(); }
    const run = frames; frames = []; for (const f of run) f(now); await breathe();
  }

  const FPS = 30, COVER = 45; let n = 0, closed = null; // the cover shows for 1.5 s, then the book opens
  window.film = {
    starts, get n() { return n; }, get closed() { return closed; },
    // Go to frame k. Quick skips two frames in three where nothing but the scene is moving.
    async to(k, quick) {
      while (n < k && !(quick && closed !== null)) {
        if (n === COVER) window.popup.openBook();
        const left = on && !el.muted ? length() - time() : 0;
        n += quick && !window.popup.busy && left > 1.5 && k - n > 3 ? 3 : 1;
        await step((n * 1000) / FPS - now);
        if (closed === null && n > COVER + 200 && !window.popup.now && !window.popup.busy) closed = n;
      }
      return n;
    },
  };
})();
