"""Background sound: OpenAI's Sound model makes the clips, through the Codex CLI, and this lays them under the voices.

A book lists its clips in "sounds": {id: {"prompt", "seconds"}}. A scene places them in "sounds": [{"sound", "at", ...}].
See references/sound.md.
"""

import json
import re
import shutil
import subprocess
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import numpy as np

import sound

RATE = 48000
BATCH = 4  # clips in one Codex run; they are made one after another
LONGEST = 180  # seconds, Sound's own limit
SPIKE = 6  # dB a bed may jump above its usual level
DUCK, PRESS, RELEASE = 5.0, 0.12, 0.6  # beds sink this many dB under speech, this fast, and come back this slowly
FADE = {"bed": (1.5, 2.0), "hit": (0.01, 0.15)}
HOST = ".oaiusercontent.com"  # where Codex says its files are
ASK = """Use the Sound plugin (skill audiogen:generate-audio) to make the clips in the JSON list below, one after another.
For each entry call generate_audio once. Pass "description" as caption.description and "seconds" as seconds, character
for character, and no other arguments. A clip takes up to a few minutes: keep waiting for that call until it has
returned its files, and only then start the next one. If it says pending, wait for it with get_audio_result.
Never finish while a call is still running. Do not make replacements, download, edit or review anything, and use no
other audio tool. When every entry has its files, answer: done.

"""


# --- making the clips ---------------------------------------------------------------------------------------

def results(events):
    """({description: (url, bytes)}, {description: what went wrong}) from the event stream of codex exec."""
    made, wrong, tasks = {}, {}, {}
    for line in events.splitlines():
        try:
            item = json.loads(line).get("item") or {}
        except (json.JSONDecodeError, AttributeError):
            continue
        tool, asked = str(item.get("tool")), item.get("arguments") or {}
        if item.get("type") != "mcp_tool_call" or item.get("status") not in ("completed", "failed"):
            continue
        content = (item.get("result") or {}).get("content") or []
        said = " ".join(c.get("text", "") for c in content if c.get("type") == "text")
        if tool.endswith("generate_audio"):
            what = (asked.get("caption") or {}).get("description")
            for task in re.findall(r"audiogen_\w+", said):
                tasks[task] = what
        elif tool.endswith("get_audio_result"):
            what = tasks.get(asked.get("task_id"))
        else:
            continue
        wav = next((c for c in content if str(c.get("name", "")).endswith(".wav")), None)
        if wav:
            made[what] = ((wav.get("_meta") or {}).get("openai/downloadUrl", ""), wav.get("size"))
        else:
            wrong[what] = (str(item.get("error") or "") + " " + said).strip()[:300] or "no audio came back"
    return made, {k: v for k, v in wrong.items() if k not in made}


def fetch(url, size, path):
    parts = urlsplit(url)
    if parts.scheme != "https" or not (parts.hostname or "").endswith(HOST):
        raise RuntimeError("Codex returned a file address that is not OpenAI's")
    with urllib.request.urlopen(url, timeout=120) as response:
        data = response.read()
    if size and len(data) != size or data[:4] != b"RIFF":
        raise RuntimeError("the file did not arrive whole")
    path.write_bytes(data)


def order(jobs):
    """One Codex run for a few clips: [(description, seconds, path)] -> {path: what went wrong}."""
    listed = [{"description": d, "seconds": s} for d, s, _ in jobs]
    waiting, events, wrong = {d: path for d, _, path in jobs}, "", {}
    with tempfile.TemporaryDirectory() as empty, tempfile.TemporaryFile("w+") as noise:  # Codex needs none of our files for this
        run = subprocess.Popen(["codex", "exec", "--skip-git-repo-check", "--ephemeral", "--sandbox", "read-only", "--effort", "medium", "--json", "-"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=noise, cwd=empty, text=True)
        run.stdin.write(ASK + json.dumps(listed, ensure_ascii=False, indent=1))
        run.stdin.close()
        for line in run.stdout:  # the addresses stop working after some minutes, so fetch each clip as it comes
            events += line
            made, wrong = results(events)
            for what in [w for w in made if w in waiting]:
                path = waiting.pop(what)
                try:
                    fetch(*made[what], path)
                    print(f"  {path.name}", flush=True)
                except (OSError, RuntimeError) as err:
                    wrong[what] = str(err)
                    waiting[what] = path
        run.wait()
        noise.seek(0)
        last = noise.read().strip()[-300:]
    otherwise = "Codex did not finish it" if any(results(events)) else f"Codex made nothing: {last}"
    return {path: wrong.get(what, otherwise) for what, path in waiting.items()}


def generate(book, folder, only=None, takes=1):
    """Make the clips that are missing, or `takes` more of the ones named. Returns {file: what went wrong}."""
    shelf, jobs = folder / "sounds" / "takes", []
    shelf.mkdir(parents=True, exist_ok=True)
    for name, clip in book.get("sounds", {}).items():
        if only and name not in only:
            continue
        if "prompt" not in clip:
            if only or not (kept(folder, name).exists() or list(shelf.glob(f"{name}-*.wav"))):
                print(f"  {name} has no prompt, so it is your own recording: save it as {shelf / f'{name}-1.wav'}")
            continue
        have = [int(p.stem.rsplit("-", 1)[1]) for p in shelf.glob(f"{name}-*.wav") if re.fullmatch(re.escape(name) + r"-\d+", p.stem)]
        for k in range(takes if only else 0 if have or kept(folder, name).exists() else 1):
            jobs.append((clip["prompt"], clip["seconds"], shelf / f"{name}-{max(have, default=0) + k + 1}.wav"))
    if jobs and not shutil.which("codex"):
        raise RuntimeError("the Codex CLI is not installed: npm install -g @openai/codex, then codex login. Or use your own recordings, "
                           "see references/sound.md")
    # The same words twice in one order could not be told apart, so extra takes go in separate orders.
    batches = []
    for job in jobs:
        home = next((b for b in batches if len(b) < BATCH and all(job[0] != j[0] for j in b)), None)
        home.append(job) if home else batches.append([job])
    print(f"asking Codex for {len(jobs)} clip(s)" if jobs else "nothing to ask Codex for; name a clip with --sound to make another take")
    failed = {}
    with ThreadPoolExecutor(4) as pool:
        for part in pool.map(order, batches):
            failed |= part
    return failed


def events(path):
    """Where something happens in a clip, in words, for choosing `cut` without hearing it."""
    x = sound.decode(path, RATE, 1, mono=True)[0]
    step = RATE // 20
    level = np.sqrt((x[:len(x) // step * step].reshape(-1, step) ** 2).mean(1) + 1e-12)
    if level.max() < 10 ** (-50 / 20):
        return "almost silent; make another take"
    loud, runs = np.where(level > level.max() / 10)[0], []
    for k in loud:
        if runs and k - runs[-1][1] <= 6:
            runs[-1][1] = k
        else:
            runs.append([k, k])
    if sum(b - a + 1 for a, b in runs) > 0.7 * len(level):
        return "steady all the way through"
    more = f", and {len(runs) - 8} more" if len(runs) > 8 else ""
    return "loud at " + ", ".join(f"{a // 2 / 10:.1f} to {(b // 2 + 1) / 10:.1f} s" for a, b in runs[:8]) + more


def kept(folder, name):
    return folder / "sounds" / f"{name}.m4a"


def keep(book, folder):
    """The take of every clip that the book uses, small enough to live in the repository."""
    for name, clip in book.get("sounds", {}).items():
        shelf = folder / "sounds" / "takes"
        src = shelf / f"{name}-{clip.get('take', 1)}.wav"
        if src.exists() and (not kept(folder, name).exists() or kept(folder, name).stat().st_mtime < max(src.stat().st_mtime, (folder / "book.json").stat().st_mtime)):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-c:a", "aac", "-b:a", "192k", str(kept(folder, name))], check=True)


# --- placing them -------------------------------------------------------------------------------------------

def when(point, scene, timing):
    """A moment of the scene in seconds: a cue's name, a line, [line, word], "start" or "end"."""
    if point in ("start", "end", None):
        return 0.0 if point != "end" else timing["seconds"]
    if isinstance(point, str):
        point = scene["cues"][point]
    line, word = (point, 0) if isinstance(point, int) else point
    own = [w for w in timing["words"] if w["line"] == line and not w.get("re")]
    return own[min(word, len(own) - 1)]["a"]


def problems(book, scene):
    """What is wrong with a scene's sounds, before anything is made."""
    clips, cues, lines = book.get("sounds", {}), scene.get("cues", {}), len(scene["lines"])
    for i, use in enumerate(scene.get("sounds", [])):
        where = f"{scene['id']} sound {i} ({use.get('sound')})"
        if use.get("sound") not in clips:
            yield "error", where, "is not in the book's sounds"
        for point in (use.get("at"), use.get("to")):
            if isinstance(point, str) and point not in cues and point not in ("start", "end"):
                yield "error", where, f"no cue called {point}"
            elif point is not None and not isinstance(point, str) and not 0 <= (point if isinstance(point, int) else point[0]) < lines:
                yield "error", where, "points past the script"
        if use.get("level", -20) > 0:
            yield "warning", where, "is louder than the voices"


def ears(x, rate):
    """One channel, weighted the way ears do it: low rumble counts less, the range of speech a little more."""
    mono = x.mean(axis=1)
    size = sound.handy(len(mono))
    hz = np.fft.rfftfreq(size, 1 / rate)
    return np.fft.irfft(np.fft.rfft(mono, size) * (hz**2 / (hz**2 + 100**2)) * (1 + 0.58 * hz**2 / (hz**2 + 1500**2)), size)[: len(mono)]


def loudness(x, rate, steady):
    """How loud a clip sounds, as an RMS: its middle level when it runs on, its loudest 0.4 s when it is one event."""
    levels = sound.frames_rms(ears(x, rate), rate, 5)
    pairs = np.sqrt((levels[:-1] ** 2 + levels[1:] ** 2) / 2) if len(levels) > 1 else levels
    return max(1e-5, float(np.median(pairs) if steady else pairs.max()))


def calm(x, rate, top):
    """A bed whose sudden peaks (a log that pops, a cab right under the window) stay below `top`."""
    fps = 200
    loud = np.sqrt(sound.frames_rms(x[:, 0], rate, fps) ** 2 / 2 + sound.frames_rms(x[:, 1], rate, fps) ** 2 / 2)
    wide = np.max([np.roll(loud, k) for k in range(-2, 9)], axis=0)  # a little before the peak, a little longer after it
    gain = np.convolve(np.pad(np.minimum(1, top / np.maximum(wide, 1e-6)), 2, "edge"), np.ones(5) / 5, "valid")
    return x * np.interp(np.arange(len(x)), (np.arange(len(gain)) + 0.5) * rate / fps, gain).astype(np.float32)[:, None]


def stretch(x, n, rate):
    """A bed as long as needed: the clip follows itself, crossfading for 3 seconds."""
    lap = min(len(x) // 3, 3 * rate)
    up = np.sin(np.linspace(0, np.pi / 2, lap, dtype=np.float32))[:, None]
    while len(x) < n:
        x = np.concatenate([x[:-lap], x[-lap:] * up[::-1] + x[:lap] * up, x[lap:]])
    return x[:n].copy()


def presence(voices, rate):
    """0 where nobody speaks, 1 where somebody does, with soft edges, per sample."""
    fps, state, out = 100, 0.0, []
    for on in sound.frames_rms(voices.max(axis=1), rate, fps) > sound.ACTIVE:
        state += (on - state) * (1 - np.exp(-1 / fps / (PRESS if on > state else RELEASE)))
        out.append(state)
    return np.interp(np.arange(len(voices)), (np.arange(len(out)) + 0.5) * rate / fps, out).astype(np.float32)


def lay(book, scene, timing, folder, voices, rate):
    """The background of one scene, as long as the voices (samples, 2)."""
    out, talk = np.zeros_like(voices), presence(voices, rate)
    clips = {}
    for use in scene.get("sounds", []):
        name = use["sound"]
        if name not in clips:
            clips[name] = np.stack(sound.decode(kept(folder, name), rate, 2), axis=1)
        a, b = use.get("cut", (0, None))
        x, bed = clips[name][int(a * rate):int(b * rate) if b else None], "to" in use
        if use.get("speed", 1) != 1:  # slower is also lower: a small thing sounds big
            x = np.stack([np.interp(np.arange(0, len(x) - 1, use["speed"]), np.arange(len(x)), c) for c in x.T], axis=1).astype(np.float32)
        start = when(use.get("at"), scene, timing) + use.get("shift", 0)
        aim = 10 ** (use.get("level", -20) / 20) * sound.TARGET
        x = x * aim / loudness(x, rate, bed)
        if bed:
            x = calm(x, rate, aim * 10 ** (SPIKE / 20))
            x = stretch(x, max(0, int((when(use["to"], scene, timing) + use.get("until", 0) - start) * rate)), rate)
        x = sound.tilt(x, rate, use["muffle"]) if use.get("muffle") else x
        rise, fall = (int(s * rate) for s in use.get("fade", FADE["bed" if bed else "hit"]))
        rise, fall = min(rise, len(x)), min(fall, len(x))
        x[:rise] *= np.linspace(0, 1, rise, dtype=np.float32)[:, None] ** 2 if bed else np.linspace(0, 1, rise, dtype=np.float32)[:, None]
        x[len(x) - fall:] *= np.linspace(1, 0, fall, dtype=np.float32)[:, None] ** 2
        pan = use.get("pan", 0)
        x = x * np.array([min(1, 1 - pan), min(1, 1 + pan)], np.float32)
        first = int(start * rate)
        x, first = x[max(0, -first):], max(0, first)
        x = x[: len(out) - first]
        under = 10 ** (-use.get("duck", DUCK if bed else 0) * talk[first:first + len(x)] / 20)
        out[first:first + len(x)] += x * under[:, None]
    return out


def moved(timing, lead, tail):
    """The same scene with `lead` seconds before the first word and `tail` seconds after the last."""
    import base64
    frames = round(lead * timing["fps"] / 4) * 4  # paper mouths last four frames
    lead = frames / timing["fps"]
    still = lambda text: base64.b64encode(bytes(frames) + base64.b64decode(text)).decode()
    return lead, {**timing, "seconds": round(timing["seconds"] + lead + tail, 2),
                  "words": [{**w, "a": round(w["a"] + lead, 2), "b": round(w["b"] + lead, 2)} for w in timing["words"]],
                  "mouths": {who: {k: still(v) for k, v in m.items()} for who, m in timing["mouths"].items()}}


def clearance(voices, background, words, rate):
    """How far the voices sit above the background around each word, in dB, least first: [(dB, word, seconds)]."""
    fps, out = 50, []
    say, under = (np.concatenate([[0], np.cumsum(sound.frames_rms(ears(x, rate), rate, fps) ** 2)]) for x in (voices, background))
    for w in words:
        middle, half = (w["a"] + w["b"]) / 2, max(w["b"] - w["a"], 0.6) / 2
        a, b = (int(np.clip((middle + s * half) * fps, 0, len(say) - 1)) for s in (-1, 1))
        power = [(x[b] - x[a]) / max(1, b - a) + 1e-10 for x in (say, under)]
        out.append((round(10 * np.log10(power[0] / power[1]), 1), w["t"], w["a"]))
    return sorted(out)


def score(book, scene, timing, folder, voices, rate):
    """Voices and background together. Returns (samples, timing of the longer scene, clearance)."""
    if not scene.get("sounds"):
        return voices, timing, []
    lead, timing = moved(timing, scene.get("lead", 0), scene.get("tail", 0))
    room = np.zeros((round(timing["seconds"] * rate), 2), np.float32)
    room[round(lead * rate):][: len(voices)] = voices[: len(room) - round(lead * rate)]
    background = lay(book, scene, timing, folder, room, rate)
    return sound.limit(room + background), timing, clearance(room, background, timing["words"], rate)
