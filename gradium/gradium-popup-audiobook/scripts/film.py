# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright>=1.49"]
# ///
"""Look at a pop-up audiobook without a browser window, and film it. Run `audiobook.py export` first.

    uv run scripts/film.py look mybook/book.json                       # a contact sheet per scene: check your sets with it
    uv run scripts/film.py look mybook/book.json --scene lady --at 12 40.5
    uv run scripts/film.py film mybook/book.json                       # the whole book as an .mp4, 1080 x 1350
    uv run scripts/film.py film mybook/book.json --scene lady --from 62 --to 95 --size 1080x1920
    uv run scripts/film.py film mybook/book.json --max-mb 28           # small enough to send to a phone

Uses the Chrome on this computer. Without one: uv run --with playwright playwright install chromium
Filming draws every frame, 30 a second, in several hidden browsers. Expect about as long as the film itself, or less.
"""

import argparse
import base64
import functools
import http.server
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

FPS, END = 30, 75  # frames a second; frames of closed book at the end
CLOCK = Path(__file__).resolve().parent / "clock.js"
OPENING_S, TURN_S, CLOSING_S = 5.3, 4.7, 3.4  # about; only used to share the work out
# Without these flags Chrome may photograph a frame before all of it is redrawn, and captions lose letters.
WHOLE_FRAMES = ["--run-all-compositor-stages-before-draw", "--disable-new-content-rendering-timeout", "--disable-partial-raster",
                "--disable-checker-imaging", "--force-device-scale-factor=2"]
GPU = ["--enable-gpu", "--ignore-gpu-blocklist"] + (["--use-angle=metal"] if sys.platform == "darwin" else ["--enable-unsafe-swiftshader"])
NO_BUTTONS = "#scenes,#play,#open{visibility:hidden!important} *{cursor:none!important;transition:none!important}"
TV = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


class Problem(Exception):
    """Something the person can fix. Printed without a traceback."""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/"


def browser(p):
    args = [*GPU, *WHOLE_FRAMES, "--mute-audio"]
    for where in ({"channel": "chrome"}, {}):
        try:
            return p.chromium.launch(args=args, **where)
        except Error as err:
            last = err
    raise Problem(f"no Chrome found. Run: uv run --with playwright playwright install chromium\n{str(last)[:300]}")


def page(b, url, size, *scripts):
    """The player, drawn at twice the page size, and the list its errors go to."""
    g, errors = b.new_page(viewport={"width": size[0] // 2, "height": size[1] // 2}), []
    g.on("pageerror", lambda e: errors.append(str(e)))
    g.on("console", lambda m: m.type == "error" and "favicon" not in m.location.get("url", "") and errors.append(m.text))
    g.add_init_script("Object.defineProperty(window, 'devicePixelRatio', {get: () => 2});")
    for s in scripts:
        g.add_init_script(path=s)
    g.goto(url)
    try:
        g.wait_for_function("window.popup", timeout=30_000)
    except Error:
        raise Problem("the player did not start: " + ("; ".join(errors[:4]) or "no error was reported")) from None
    g.add_style_tag(content=NO_BUTTONS)
    return g, errors


def photograph(c, **how):
    return base64.b64decode(c.send("Page.captureScreenshot", {"optimizeForSpeed": True, **how})["data"])


def scene_named(book, name):
    n = next((i for i, s in enumerate(book["scenes"]) if s["id"] == name), None)
    if n is None:
        raise Problem(f"no such scene. This book has: {', '.join(s['id'] for s in book['scenes'])}")
    return n


# --- look ---------------------------------------------------------------------------------------------------

def moments(scene, most=12):
    """Just after every cue, where sets go wrong, and enough even steps in between."""
    cues = sorted((round(at + 1.2, 1), name) for name, at in scene["cues"].items() if at + 1.2 < scene["seconds"])
    out = {}
    for at, name in cues:
        if not out or at - max(out) >= 1.5:
            out[at] = name
    for k in range(1, 7):
        at = round(scene["seconds"] * k / 7, 1)
        if all(abs(at - x) > 4 for x in out):
            out[at] = ""
    names = sorted(out)
    step = max(1.0, len(names) / most)
    return [(names[int(i * step)], out[names[int(i * step)]]) for i in range(min(most, len(names)))]


def look(book, player, out, only, at, size):
    out.mkdir(parents=True, exist_ok=True)
    url, wrong = serve(player), []
    with sync_playwright() as p:
        b = browser(p)
        g, errors = page(b, url, size)
        c = g.context.new_cdp_session(g)
        g.evaluate("popup.pace = 0.01")
        for n, scene in enumerate(book["scenes"]):
            if only and scene["id"] not in only:
                continue
            g.evaluate("n => { popup.now ? popup.turnTo(n) : popup.openBook().then(() => n && popup.turnTo(n)); }", n)
            try:
                g.wait_for_function("n => popup.now?.n === n && !popup.busy", arg=n, timeout=30_000)
            except Error:
                raise Problem(f"scene {scene['id']} did not open: " + ("; ".join(errors[:4]) or "no error was reported")) from None
            shots = [(min(t, scene["seconds"] - 0.1), "") for t in at] if at else moments(scene)
            files = []
            for t, cue in shots:
                try:
                    g.evaluate("t => popup.still(t)", t)
                except Error as err:  # a mistake in the set's own code
                    raise Problem(f"scene {scene['id']} fails at {t:.1f} s: {str(err).split(' at ')[0].strip()[:300]}") from None
                files.append(out / f"{scene['id']}-{t:05.1f}{'-' + re.sub(r'[^a-zA-Z0-9]+', '-', cue) if cue else ''}.jpg")
                files[-1].write_bytes(photograph(c, format="jpeg", quality=88))
            print(f"{scene['id']} ({scene['seconds']:.0f} s): " + ", ".join(f"{t:.1f} s{f' after {cue}' if cue else ''}" for t, cue in shots))
            if len(files) > 1:
                across, sheet = min(3, len(files)), out / f"{scene['id']}.jpg"
                rows = -(-len(files) // across)
                run = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", "1", "-i", "-",
                                      "-vf", f"scale=640:-2,tile={across}x{rows}:padding=6", "-frames:v", "1", "-q:v", "3", str(sheet)],
                                     input=b"".join(f.read_bytes() for f in files), check=False)
                print(f"  {sheet if run.returncode == 0 else out}")
            else:
                print(f"  {files[0]}")
            if errors:
                wrong.append(f"{scene['id']}: {'; '.join(dict.fromkeys(errors))}")
                errors.clear()
        b.close()
    for w in wrong:
        print(f"ERROR in the page, {w[:600]}", file=sys.stderr)
    return 1 if wrong else 0


# --- film ---------------------------------------------------------------------------------------------------

def shoot(url, size, piece, out):
    """Film one piece. (scene id, from, to): seconds inside a scene. (None, first, last): frames of the whole book, last
    may be None for "until the book has closed". Returns when each scene started and which frames were filmed."""
    name, a, z = piece
    with sync_playwright() as p:
        b = browser(p)
        g, errors = page(b, url, size, CLOCK)
        g.set_default_timeout(0)
        to = lambda k, quick=False: g.evaluate("([k, q]) => film.to(k, q)", [k, quick])
        if name:
            while name not in (starts := g.evaluate("film.starts")):
                if errors or g.evaluate("film.closed") is not None:
                    raise Problem(f"scene {name} never started: {'; '.join(errors[:3])}")
                to(g.evaluate("film.n") + 30, quick=True)
            a, z = (round((starts[name] + s) * FPS) - 1 for s in (a, z))
        while (n := g.evaluate("film.n")) < a - 180:  # the last six seconds before the piece play in full, so pieces meet exactly
            to(min(a - 180, n + 600), quick=True)
        to(a)
        c = g.context.new_cdp_session(g)
        enc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS), "-i", "-", "-vf",
                                "scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264",
                                "-preset", "ultrafast", "-crf", "12", "-threads", "2", *TV, "-video_track_timescale", "15360", str(out)], stdin=subprocess.PIPE)
        k, end = a, z
        while end is None or k < end:
            to(k + 1)
            enc.stdin.write(photograph(c, format="jpeg", quality=95))
            k += 1
            if end is None and k % 10 == 0 and (closed := g.evaluate("film.closed")) is not None:
                end = closed + END
        enc.stdin.close()
        if enc.wait():
            raise Problem("ffmpeg could not save the pictures")
        starts = g.evaluate("film.starts")
        b.close()
    return {"starts": starts, "first": a, "frames": k - a, "errors": errors[:5]}


def loudness(path):
    said = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                          check=True, capture_output=True, text=True).stderr
    return float(json.loads(said[said.rindex("{"):said.rindex("}") + 1])["input_i"])


def film(book, folder, player, out, piece, size, workers, max_mb, lufs):
    run = lambda *a: subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, a)], check=True)
    missing = [s["id"] for s in book["scenes"] if not (folder / "audio" / s["id"] / "scene.flac").exists()]
    if missing:
        raise Problem(f"no finished sound for {', '.join(missing)}. Run audiobook.py export first")
    url, t0 = serve(player), time.monotonic()
    name, a, z = piece
    if name:
        cuts = [a + (z - a) * i / workers for i in range(workers + 1)] if (z - a) > 4 * workers else [a, z]
        cuts = [round(c * FPS) / FPS for c in cuts]
        pieces = [(name, x, y) for x, y in zip(cuts, cuts[1:])]
    else:
        total = round((OPENING_S + TURN_S * (len(book["scenes"]) - 1) + CLOSING_S + sum(s["seconds"] for s in book["scenes"])) * FPS)
        cuts = [round(total * i / workers) for i in range(workers)] + [None]
        pieces = [(None, x, y) for x, y in zip(cuts, cuts[1:])]
    print(f"filming with {len(pieces)} browser(s) ...", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        parts = [tmp / f"{i:03}.mp4" for i in range(len(pieces))]
        with ProcessPoolExecutor(len(pieces)) as pool:
            shot = list(pool.map(shoot, [url] * len(pieces), [size] * len(pieces), pieces, parts))
        for err in dict.fromkeys(e for s in shot for e in s["errors"]):
            print(f"warning, from the page: {err[:300]}", file=sys.stderr)
        starts, first, frames = shot[-1]["starts"], shot[0]["first"], sum(s["frames"] for s in shot)
        for x, y in zip(shot, shot[1:]):
            if x["first"] + x["frames"] != y["first"] or any(abs(y["starts"][k] - v) > 0.001 for k, v in x["starts"].items()):
                raise Problem("the pieces do not fit together; film again with --workers 1")
        print(f"filmed {frames} frames in {time.monotonic() - t0:.0f} s", flush=True)
        (tmp / "list.txt").write_text("".join(f"file '{p}'\n" for p in parts))

        # Frame k of the book shows the clock at (k + 1) / FPS.
        open_at, seconds = (first + 1) / FPS, frames / FPS
        used = [s for s in book["scenes"] if s["id"] in starts and starts[s["id"]] < open_at + seconds and starts[s["id"]] + s["seconds"] > open_at]
        chain = []
        for i, s in enumerate(used):
            d = starts[s["id"]] - open_at
            place = f"adelay={d * 1000:.0f}:all=1" if d >= 0 else f"atrim=start={-d:.4f},asetpts=PTS-STARTPTS"
            chain.append(f"[{i}:a]aresample=48000,{place}[a{i}]")
        fade = f",afade=in:d=0.15,afade=out:st={seconds - 0.4:.2f}:d=0.4" if name else ""
        mix = ";".join(chain) + ";" + "".join(f"[a{i}]" for i in range(len(used))) + f"amix={len(used)}:normalize=0,apad=whole_dur={seconds:.3f},atrim=end={seconds:.3f}{fade}[o]"
        run(*[x for s in used for x in ("-i", folder / "audio" / s["id"] / "scene.flac")], "-filter_complex", mix, "-map", "[o]", tmp / "sound.flac")
        gain = lufs - loudness(tmp / "sound.flac")
        louder = f"volume={gain:.1f}dB,alimiter=limit=0.8:attack=3:release=80:level=false:latency=true"

        video = ["-c:v", "libx264", "-preset", "medium", "-tune", "animation", "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", 8 * FPS, *TV]
        source = ["-f", "concat", "-safe", 0, "-i", tmp / "list.txt"]
        smooth = ["-vf", "hqdn3d=1.2:1.2:3:3"]  # paper grain costs more bits than anything else
        finish = ["-c:a", "aac", "-b:a", "160k", "-ar", 48000, "-metadata", f"title={book['title']}, a pop-up audiobook", "-movflags", "+faststart", out]
        out.parent.mkdir(parents=True, exist_ok=True)
        cap = []
        if max_mb:  # the picture may use what the sound leaves, and never more than that in any second
            rate = int(max_mb * 0.97 * 8e6 / seconds - 165_000)
            if rate < 150_000:
                raise Problem(f"{seconds / 60:.0f} minutes do not fit in {max_mb} MB. Film one scene, or allow more")
            cap = ["-maxrate", rate, "-bufsize", rate]
        run(*source, "-i", tmp / "sound.flac", "-map", "0:v", "-map", "1:a", *smooth, "-af", louder, *video, "-crf", 22, *cap, *finish)
    said = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,duration", "-of", "json", str(out)],
                          check=True, capture_output=True, text=True).stdout
    lasts = {s["codec_type"]: float(s["duration"]) for s in json.loads(said)["streams"]}
    if max(abs(v - seconds) for v in lasts.values()) > 0.1:
        print(f"warning: {seconds:.2f} s were filmed, but the file has {lasts}", file=sys.stderr)
    print(f"{out}  {seconds:.1f} s, {size[0]} x {size[1]}, {out.stat().st_size / 1e6:.1f} MB, {lufs:.0f} LUFS")
    return 0


def main():
    def measure(text):
        m = re.fullmatch(r"(\d{3,4})x(\d{3,4})", text)
        if not m or any(int(v) % 4 for v in m.groups()):
            raise argparse.ArgumentTypeError("write it as 1080x1920, both divisible by 4")
        return tuple(map(int, m.groups()))

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("look", help="pictures of the scenes, to check them")
    p.add_argument("book")
    p.add_argument("--scene", action="append")
    p.add_argument("--at", type=float, nargs="+", help="seconds in the scene; the default is just after each cue")
    p.add_argument("--size", type=measure, default=(1600, 1200))
    p.add_argument("--out")
    p = sub.add_parser("film", help="an .mp4 of the book, or of part of a scene")
    p.add_argument("book")
    p.add_argument("--scene", help="only this scene")
    p.add_argument("--from", dest="start", type=float, default=0.0, help="seconds in the scene")
    p.add_argument("--to", type=float)
    p.add_argument("--size", type=measure, default=(1080, 1350))
    p.add_argument("--max-mb", type=float, help="squeeze the file under this many megabytes")
    p.add_argument("--lufs", type=float, default=-16.0, help="loudness; -16 is right for phones")
    p.add_argument("--workers", type=int, default=max(1, min(8, (os.cpu_count() or 4) // 2)))
    p.add_argument("--out")
    args = parser.parse_args()
    try:
        folder = Path(args.book).resolve().parent
        player = folder / "out" / "player"
        if not (player / "book.json").exists():
            raise Problem(f"{player} is missing. Run audiobook.py export first")
        book = json.loads((player / "book.json").read_text(encoding="utf-8"))
        if args.command == "look":
            for name in args.scene or []:
                scene_named(book, name)
            return look(book, player, Path(args.out) if args.out else folder / "out" / "look", args.scene, args.at, args.size)
        piece = (None, 0, None)
        if args.scene:
            scene = book["scenes"][scene_named(book, args.scene)]
            z = min(args.to or scene["seconds"], scene["seconds"])
            if not 0 <= args.start < z:
                raise Problem(f"{args.scene} lasts {scene['seconds']:.0f} s; --from has to come before --to")
            piece = (args.scene, args.start, z)
        elif args.to or args.start:
            raise Problem("--from and --to need a --scene")
        out = Path(args.out) if args.out else folder / "out" / (f"{args.scene}.mp4" if args.scene else "film.mp4")
        return film(book, folder, player, out, piece, args.size, max(1, args.workers), args.max_mb, args.lufs)
    except Problem as err:
        print(f"error: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
