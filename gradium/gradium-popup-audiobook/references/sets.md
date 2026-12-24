# Building a pop-up set

The set is what makes the book worth watching. The default stage (sunset, hills, clouds, curtains) is fine for a first listen;
for anything you show, build one set per place in the story.

A set is one file, `mybook/sets/<name>.js`, that a scene names with `"set": "<name>"`.

## How to go about it

1. **List what the text names** in that place: the furniture, the window, the weather, the thing the scene turns on. Six to ten flats
   make a full room. The text decides, like it does for the voices.
2. **Pick one or two events that the paper performs**: the door bursts open, the lamp goes out, the storm starts, the snake
   appears. Give each a cue in the book, `"cues": {"burst": [2, 24]}` (line 2, word 24), and move paper on it.
3. **Start from a finished set.** `examples/speckled-band/sets/room.js` is a complete room with a fire, a window, furniture and
   lightning; `doorway.js` opens a door and lets someone storm in; `stoke-moran.js` is a night scene with a match, a lamp and a snake.
   Copy what helps, then redraw it for your story.
4. **Look, fix, look again.** `uv run scripts/film.py look mybook/book.json` draws every scene just after each cue and puts the pictures
   on one sheet. Open it. Is everybody visible and unobstructed? Is a face behind a chair, a prop floating, a wall busier than the people?
   A longer movement is caught halfway: add `--at` with the second it ends.
   Expect two or three rounds. Errors in your file are printed there too. Run `export` again after every change.

## The file

```js
import { rect, oval, smooth, spring, walk, lerp } from '../kit.js';

export default function (kit, { dolls: { alice, hatter }, at }) {
  kit.floor((ink) => ink.fill(rect(20, 14, 800, 494), '#6fbf73'));

  // A flat is one piece of card. `d` is its outline, `ink` prints on it.
  const tree = kit.flat({
    size: [220, 330], x: -2.4, z: -1.6, fold: 'front', delay: 0.2, stock: '#2f8f5b',
    d: 'M95 330V210Q0 210 20 120Q30 20 110 10Q200 20 205 120Q215 205 125 210V330Z',
    ink: (ink) => ink.dots(rect(0, 0, 220, 210), { gap: 26, size: 5, color: '#ff6b6b' }),
  });

  kit.stand(alice.group, { x: -0.9, z: 0.4, delay: 0.6 });
  kit.stand(hatter.group, { x: 1.2, z: 0.2, delay: 0.7 });

  return {
    update(t, dt, { after, wall }) {
      const u = after('storm-off', 2.5);           // 0 before the cue, 1 when 2.5 s have passed
      walk(alice.group, [-0.9, 0.4], [-3.6, 1.8], u);
      hatter.pose.arms = [0, 1.2 * spring(after('toast', 0.8))];
      tree.rotation.z = Math.sin(wall) * 0.01;     // wall time, for things that move on their own
      this.light = { key: lerp(1, 0.3, u), sky: 1, tint: '#8fa8ff' };
    },
  };
}
```

## Drawing

`ink` and `kit.floor` hand you a pen. Every call returns it, so calls chain:

| | |
| --- | --- |
| `ink.fill(d, color)` | fill an outline |
| `ink.line(d, width, color)` | draw along an outline |
| `ink.stroke(x1, y1, x2, y2, width, color)` | one hand-drawn stroke |
| `ink.hatch(d, {angle, gap, width, color, cross})` | shading inside an outline |
| `ink.dots(d, {gap, size, color})` | a pattern inside an outline |
| `ink.text(s, x, y, size, color, {weight, align, mono})` | lettering |
| `ink.each(n, (i, r) => ...)` | n times; `r()` is a random number that is the same on every run |

`rect(x, y, w, h)` and `oval(cx, cy, rx, ry)` make outlines. `kit.flat` returns a Three.js mesh: move it with `.position`
(an offset from where it stands), `.rotation`, `.scale` and `.visible` in `update`. `kit.add(object, parent, [x, y, z])` hangs one flat on another. For a flat that should
turn on its left edge, such as a door, make it with `card({..., origin: [0, height]})` from `kit.js` and `kit.add` it.
`flat({glow: 0.8})` lights a piece from within: flames, windows at night, the moon.

More options of `kit.flat` and `card`: `margin` (the white die-cut edge, 5 px; use 1.5 for small things), `thick` (0.028), `density` (3 for small
things seen close), `back: true` (printed on both sides, for a door that opens). `kit.stand` and `kit.flat` also take `y`: a negative one sinks
a figure into the page, which is how somebody sits behind a table.

## Somebody who does not speak

`dolls` holds the scene's cast. For anyone else, the function also receives `doll(name, look)`, which makes one of the book's characters, with
changes to the look if you want them. The player does not move this doll, so do it yourself in `update`:

```js
export default function (kit, { dolls, doll }) {
  kit.stand(dolls.ottilie.group, { x: 0.4, z: 0.4, delay: 0.6 });    // everyone in the cast has to stand somewhere
  kit.stand(dolls.vane.group, { x: 1.8, z: 0.2, delay: 0.7 });
  const bram = doll('bram', { hat: 'none' });
  kit.stand(bram.group, { x: -1.6, z: 0.2, delay: 0.6 });
  return { update(t, dt, { wall }) {
    bram.pose = { arms: [0, 0], lean: 0, nod: 0, startle: 0, face: 0.6 };
    bram.update(wall, dt, { look: 0.6 });
  } };
}
```

## Measures

- Outlines are in pixels, y down, 100 px to one unit. The bottom edge of `size` stands on the page.
- Outline commands: `M L H V Q C Z`, absolute only. Cut windows with `holes: [outline, ...]`, inside the edge.
- The open book runs from x -4.2 to 4.2 and z -2.7 (back) to 2.7 (front). An adult is about 2.4 tall.
- `kit.floor(ink)` prints on the spread: 840 x 540 px, x = (px - 420) / 100, z = (py - 270) / 100.

## Folding

Every flat lies down with the page and rises when it opens. Use `fold: 'front'` for anything tall at the back,
or it will stick out of the closed book. `delay` (0 to 1) staggers the rise: walls 0, furniture 0.3, people 0.7.
`turn` rotates a flat for side walls.

## Rules that keep seeking honest

- `update` must work out everything from `t` and `after(...)`. Do not add to a value frame by frame, or a jump
  on the timeline will show the wrong picture.
- `at('cue')` gives the cue's time in seconds, or Infinity when the book does not have it.
- `after(cue, seconds, delay)` runs from 0 to 1 over `seconds`, starting `delay` seconds after the cue. A negative delay starts early.
- To move a character use `walk`, or set `doll.group.userData.spin.position`.
- `doll.pose`: `arms` [left, right] raised outward in radians, `lean`, `nod`, `startle` 0 to 1, `face` -1 to 1.
  It is reset before every frame. Mouths, eyes and blinking are driven by the audio, so leave them alone.
- Lamps: `const l = kit.light(color, brightness, distance, [x, y, z])`, then set `l.userData.level`.
- `kit.light(..., true)` casts shadows and costs six extra passes. Two of them per scene is plenty.
- `this.light` in `update` sets the light of the room: `key` (the lamp above the stage), `sky` (light from everywhere) and `rim` (the edge from
  behind), each 1 by default, and `tint`, the color of `sky`, with `tinted` from 0 to 1 for how much of it.
- `this.focus` in `update` is the x the camera leans toward. Leave it out and it follows whoever speaks.

## Look

Bright paper colors, one clear hue per object, a darker shade of it for the printed lines. The cream die-cut
edge is added for you. Keep the wall behind the heads calm, so the mouths are easy to read.
Everything outside the book is black on purpose: the paper is the only thing with color, so make the paper colorful, at night too.
Dim a night scene with `light`, not with gray paper.

`film.py look mybook/book.json --scene ID --at 42 42.5 43` shows a movement step by step. In a browser on localhost,
`popup.still(42)` in the console draws second 42 exactly.
