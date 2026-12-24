# /// script
# requires-python = ">=3.10"
# dependencies = ["websockets>=14", "numpy>=1.26", "pypdf>=5"]
# ///
"""Turn a book into a lively audiobook, performed in a 3D pop-up theatre.

    uv run scripts/audiobook.py make book.epub --chapter 3      # everything, with Claude Code writing the script

or one step at a time:

    uv run scripts/audiobook.py read book.epub                  # list the chapters
    uv run scripts/audiobook.py read book.epub --chapter 3 --out mybook/source.txt
    #  ... write mybook/book.json (you, or your coding agent: see references/adapting.md) ...
    uv run scripts/audiobook.py check mybook/book.json          # markup, casting, and is it the author's text
    uv run scripts/audiobook.py words mybook/book.json --scene lady --line 3    # word numbers for cues, and their times once recorded
    uv run scripts/audiobook.py voices --language en --find gravelly           # library voices to cast from
    uv run scripts/audiobook.py design mybook/book.json --character roylott     # optional: design a voice
    uv run scripts/audiobook.py voice mybook/book.json          # Full-Duplex TTS, in parts of about a minute
    uv run scripts/audiobook.py takes mybook/book.json          # what was recorded, and which takes were kept
    uv run scripts/audiobook.py pick mybook/book.json lady 2 3  # you prefer take 3 of part 2: use it
    uv run scripts/audiobook.py sounds mybook/book.json         # optional: background sound, made with the Codex CLI
    uv run scripts/audiobook.py export mybook/book.json         # audiobook.m4b and the 3D player
    uv run scripts/audiobook.py serve mybook/out/player

Pictures of the scenes and an .mp4 come from scripts/film.py. Needs GRADIUM_API_KEY in the environment, and ffmpeg.
`sounds` also needs the Codex CLI, signed in to a paid ChatGPT plan.
"""

import argparse
import asyncio
import base64
import functools
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import duplex
import lint

ROOT = HERE.parent
API = "https://api.gradium.ai/api"
GAP_S = 1.6  # silence between scenes in the audiobook file
WORDS_PER_MINUTE = 150


ACCENTS = {"en-gb": "british", "en-us": "american", "en-us-x-southern": "southern american", "en-ie": "irish", "en-in": "indian", "en-au": "australian",
           "fr-ca": "canadian", "pt-br": "brazilian", "es-mx": "mexican"}  # so that --find understands them


class Problem(Exception):
    """Something the person can fix. Printed without a traceback."""


def load(path):
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8")), path.parent
    except FileNotFoundError:
        raise Problem(f"{path} does not exist") from None
    except json.JSONDecodeError as err:
        raise Problem(f"{path} is not valid JSON: {err}") from None


def spoken_words(text):
    return [w.lower().strip(".,'’-") for w in lint.spoken(text)]


# --- check --------------------------------------------------------------------------------------------------

def authors_share(line, grams):
    """The share of a line's words that sit in a run of three words the author wrote."""
    words = [re.sub(r"[^a-z0-9]", "", w) for w in spoken_words(line)]
    words = [w for w in words if w]
    size = min(3, len(words))
    kept = set()
    for i in range(len(words) - size + 1):
        if tuple(words[i:i + size]) in grams[size]:
            kept.update(range(i, i + size))
    return len(kept) / max(1, len(words))


def check(book, folder):
    """[(level, where, message)]"""
    import foley
    import takes

    out, people = [], book.get("characters", {})
    grams = None
    source = folder / book.get("source", "source.txt")
    if source.exists():
        text = re.sub(r"[-–—]", " ", source.read_text(encoding="utf-8")).lower()
        words = [w for w in (re.sub(r"[^a-z0-9]", "", w) for w in text.split()) if w]
        grams = {n: {tuple(words[i:i + n]) for i in range(len(words))} for n in (1, 2, 3)}
    else:
        out.append(("warning", "book", f"no {source.name}: cannot check the script against the author's text"))
    voices = {}
    for who, person in people.items():
        voice = person.get("voice", {}).get("id")
        if not voice:
            out.append(("error", who, "has no voice id"))
        elif voice in voices:
            out.append(("warning", who, f"has the same voice as {voices[voice]}"))
        voices[voice] = who
    for scene in book.get("scenes", []):
        name, cast, lines = scene["id"], scene["cast"], scene["lines"]
        if not 2 <= len(cast) <= 3:
            out.append(("error", name, f"{len(cast)} voices: a session takes two or three. Split the scene where someone enters or leaves"))
        for who in cast:
            if who not in people:
                out.append(("error", name, f"{who} is not in characters"))
            elif not any(ln["who"] == who for ln in lines):
                out.append(("warning", name, f"{who} is in the cast but never speaks"))
        strangers = {ln["who"] for ln in lines} - set(cast)
        if strangers:
            out.append(("error", name, f"{', '.join(sorted(strangers))} speaks but is not in the cast"))
            continue
        script = {"voices": cast, "lines": [{"speaker": cast.index(ln["who"]), "text": ln["text"]} for ln in lines]}
        narrators = {w for w in cast if people.get(w, {}).get("role") == "narrator"}
        for lvl, i, message in lint.check_script(script):
            if i is not None and "words in one line" in message and lines[i]["who"] in narrators:
                continue  # narration holds up in longer turns than dialogue does
            out.append((lvl, f"{name} line {i}" if i is not None else name, message))
        for i, ln in enumerate(lines):
            if i and ln.get("pause") and takes.feelings(ln["text"])[0][0]:
                out.append(("warning", f"{name} line {i}", "a pause starts a new recording, and a tag on its first words can come out tame: move the pause or the tag"))
        try:
            plan(book, scene)
        except ValueError as err:
            out.append(("error", name, str(err)))
        except KeyError:
            pass  # a character without a voice, reported above
        for cue, at in scene.get("cues", {}).items():
            line, word = (at, 0) if isinstance(at, int) else at
            if not 0 <= line < len(lines) or word >= max(1, len(spoken_words(lines[line]["text"]))):
                out.append(("error", name, f"cue {cue} points past the script"))
        out += foley.problems(book, scene)
        if grams:
            for i, ln in enumerate(lines):
                share = authors_share(ln["text"], grams)
                if share < 0.6:
                    out.append(("warning", f"{name} line {i}", f"only {share:.0%} is the author's wording: {lint.REACTION.sub('', ln['text'])[:70]}"))
    return out


def cmd_check(args):
    book, folder = load(args.book)
    found = check(book, folder)
    for lvl, where, message in found:
        print(f"{lvl.upper():7} {where:<18} {message}")
    errors = sum(lvl == "error" for lvl, _, _ in found)
    print(f"{errors} error(s), {len(found) - errors} warning(s)" if found else "clean")
    if not errors:
        for scene in book["scenes"]:
            minutes = sum(len(spoken_words(ln["text"])) for ln in scene["lines"]) / WORDS_PER_MINUTE
            print(f"{scene['id']}: about {minutes:.1f} minutes, recorded in {len(plan(book, scene))} part(s)")
    return 1 if errors else 0


def cmd_words(args):
    """The number of every word, for cues and sounds, and its time once the scene is recorded."""
    book, folder = load(args.book)
    for scene in chosen_scenes(book, args.scene):
        path, said = folder / "audio" / scene["id"] / "timing.json", None
        if path.exists():
            timing = json.loads(path.read_text(encoding="utf-8"))
            if timing["script"] == [ln["text"] for ln in scene["lines"]]:
                said = timing["words"]
        print(f"{scene['id']}: [line, word]" + (" and seconds" if said else "; the times come with the recording"))
        for i, ln in enumerate(scene["lines"]):
            if args.line is not None and i != args.line:
                continue
            own = [w for w in said or [] if w["line"] == i and not w.get("re")]
            listed = [f"{k} {w['t']} ({w['a']:.1f})" for k, w in enumerate(own)] if said else [f"{k} {w}" for k, w in enumerate(spoken_words(ln["text"]))]
            print(f"  line {i}, {ln['who']}: " + "  ".join(listed))
    return 0


# --- voice --------------------------------------------------------------------------------------------------

def pans(cast):
    return {2: [-0.35, 0.35], 3: [-0.45, 0.0, 0.45]}[len(cast)]


def plan(book, scene):
    """The parts a scene is recorded in: [{id, first line, voices, lines, config, pause before it}]."""
    import takes

    cast, people = scene["cast"], book["characters"]
    lines = [(cast.index(ln["who"]), lint.fix_text(ln["text"])) for ln in scene["lines"]]
    pauses = {i: float(ln["pause"]) for i, ln in enumerate(scene["lines"]) if i and ln.get("pause")}
    narrators = [i for i, w in enumerate(cast) if people.get(w, {}).get("role") == "narrator"]
    voices, config = [people[w]["voice"]["id"] for w in cast], scene.get("config") or {}
    out = []
    for a, b in takes.cut(lines, len(cast), pauses, narrators):
        part = takes.scoped(lines[a:b])
        out.append({"id": takes.fingerprint(voices, part, config), "first": a, "lines": part, "voices": voices,
                    "config": config, "pause": pauses.get(a)})
    return out


async def record(book, scene, part, name, shelf, gate, listen):
    """One take of one part: render it, review it, put it on the shelf."""
    import numpy as np
    import sound
    import takes

    cast, lines = scene["cast"], part["lines"]
    async with gate:
        result = await duplex.render(part["voices"], lines, part["config"], fix=False)
    rate, words = result["sample_rate"], result["words"]
    tracks = [sound.pcm(t) for t in result["tracks"]]
    matched = duplex.align(words, lines, len(cast))
    silent = takes.silent_reactions(words, tracks, rate)
    words = [w for w in words if not any(w is s for s in silent)]  # nobody heard it, so no caption and no moving lips
    takes.line_starts(words, tracks, rate)
    heard = {}

    async def transcribe(v):
        if not takes.spoken_by(v, words):
            return
        try:
            async with listen:
                heard[cast[v]] = await asyncio.to_thread(sound.transcribe, takes.only_speech(tracks[v], rate), rate, book.get("language", "en"))
        except (urllib.error.URLError, TimeoutError, KeyError) as err:
            print(f"  {name}: could not check {cast[v]}'s words ({err})", file=sys.stderr)

    if listen:
        await asyncio.gather(*(transcribe(v) for v in range(len(cast))))
    take = {"matched": matched, "seconds": round(len(tracks[0]) / rate, 2), "rate": rate, "words": words,
            "overlap": takes.overlap(tracks, rate), "gap": takes.longest_gap(tracks, rate),
            "clipped": int(sum((np.abs(x) >= 0.999).sum() for x in tracks)), "silent": [w["text"] for w in silent],
            "sound": takes.spans(words, tracks, rate, lines), "handovers": takes.handovers(words, tracks, rate, lines),
            "heard": heard, "server": list(dict.fromkeys(result["logs"]))}
    sound.encode(np.stack(tracks, axis=1), rate, shelf / f"{name}.flac", ["-c:a", "flac"])
    (shelf / f"{name}.json").write_text(json.dumps(take, ensure_ascii=False), encoding="utf-8")


def shelved(shelf, part, cast):
    """{take number: its review}, with the words of every voice held against its transcript."""
    import sound
    import takes

    found = {}
    for path in shelf.glob(f"{part['id']}-*.json"):
        if not path.with_suffix(".flac").exists():
            continue
        take = json.loads(path.read_text(encoding="utf-8"))
        take |= {"errors": {}, "wrong": {}, "missing": []}
        for who, heard in take["heard"].items():
            script = takes.spoken_by(cast.index(who), take["words"])
            take["errors"][who], lost = sound.word_errors(script, heard)
            take["wrong"][who] = round(take["errors"][who] * len(sound.plain_words(script)))
            take["missing"] += [f"{who}: {m}" for m in lost]
        found[int(path.stem.rsplit("-", 1)[1])] = take
    return dict(sorted(found.items()))


def assemble(book, scene, folder):
    """Keep the best take of every part (or the one a person picked) and save the scene."""
    import sound
    import takes

    out = folder / "audio" / scene["id"]
    parts, cast = plan(book, scene), scene["cast"]
    shelves = [shelved(out / "takes", p, cast) for p in parts]
    if not all(shelves):
        raise Problem(f"{scene['id']} has parts without a take. Run: uv run scripts/audiobook.py voice {folder / 'book.json'} --scene {scene['id']}")
    picks_file = out / "picks.json"
    picks = json.loads(picks_file.read_text()) if picks_file.exists() else {}
    normal = takes.normals([t for s in shelves for t in s.values()])
    kept, pieces = [], []
    for part, shelf in zip(parts, shelves):
        chosen = picks.get(part["id"])
        k = chosen if chosen in shelf else min(shelf, key=lambda n: takes.rank(shelf[n], normal))
        kept.append(k)
        tracks = sound.decode(out / "takes" / f"{part['id']}-{k}.flac", shelf[k]["rate"], len(cast))
        words = [{**w, **({"line": w["line"] + part["first"]} if "line" in w else {})} for w in shelf[k]["words"]]
        pieces.append((tracks, words))
    best = [shelf[k] for shelf, k in zip(shelves, kept)]
    rate, usual = best[0]["rate"], takes.hand_over(best)
    voices, words = takes.join(pieces, rate, [p["pause"] or usual for p in parts[1:]])
    voices = [sound.level(x, rate) for x in voices]
    for who, x in zip(cast, voices):
        sound.encode(x, rate, out / f"{who}.flac", ["-c:a", "flac"])
    sound.encode(sound.stereo(voices, pans(cast)), rate, out / "mix.flac", ["-c:a", "flac"])
    counted = sum(len(sound.plain_words(" ".join(spoken_words(t)))) for p in parts for _, t in p["lines"])
    timing = {"seconds": round(len(voices[0]) / rate, 2), "fps": sound.FPS, "cast": cast, "takes": kept,
              "overlap_s": round(sum(t["overlap"] for t in best), 1),
              "word_errors": round(sum(sum(t["wrong"].values()) for t in best) / counted, 4) if all(t["errors"] for t in best) else None,
              "listen_for": [m for t in best for m in t["missing"]],
              "mouths": {w: sound.mouth(x, rate) for w, x in zip(cast, voices)},
              "words": [{"t": re.sub(r"(?<=\w)-$", "\u2014", w["text"].replace("**", "")), "a": round(w["start_s"], 2), "b": round(w["stop_s"], 2),
                         "who": cast[w["speaker"]], "line": w.get("line"), **({"re": 1} if w.get("reaction") else {})} for w in words],
              "script": [ln["text"] for ln in scene["lines"]]}
    (out / "timing.json").write_text(json.dumps(timing, ensure_ascii=False), encoding="utf-8")
    return parts, shelves, kept, normal, timing


def report(scene, folder, assembled):
    import takes

    parts, shelves, kept, normal, timing = assembled
    said = f", {timing['word_errors']:.1%} of words differ in the transcripts" if timing["word_errors"] is not None else ""
    print(f"{scene['id']}: {timing['seconds']:.0f} s in {len(parts)} part(s), voices overlap {timing['overlap_s']} s{said}")
    for n, (part, shelf, k) in enumerate(zip(parts, shelves, kept), 1):
        a, b = part["first"], part["first"] + len(part["lines"])
        print(f"  part {n}, lines {a} to {b - 1}: {' '.join(lint.spoken(part['lines'][0][1])[:7])} ...")
        for t, take in shelf.items():
            notes = [f"{w} words differ for {who}" for who, w in take["wrong"].items() if w]
            notes += [f"silent [[{r}]]" for r in take["silent"]]
            notes += [f"line {a + ln}: [{name}] did not land" for ln, name in takes.missed(take, normal)]
            notes += [f"{take['gap'][0]} s of silence at {take['gap'][1]:.0f} s"] if take["gap"][0] > 1.2 else []
            notes += ["clipped"] if take["clipped"] > 20 else []
            notes += [] if take["matched"] else ["word times could not be matched to lines"]
            notes += [f"server: {m}" for m in take["server"]]
            print(f"   {'>' if t == k else ' '} take {t}  {take['seconds']:5.1f} s  {'; '.join(notes) or 'clean'}")
    if timing["listen_for"]:
        print(f"  listen for: {'; '.join(timing['listen_for'][:8])}")


def chosen_scenes(book, only):
    scenes = [s for s in book["scenes"] if not only or s["id"] in only]
    if not scenes:
        raise Problem(f"no such scene. This book has: {', '.join(s['id'] for s in book['scenes'])}")
    return scenes


async def voice(book, folder, only, part, count, sessions, verify):
    gate, listen = asyncio.Semaphore(sessions), asyncio.Semaphore(4) if verify else None
    scenes, jobs = chosen_scenes(book, only), []
    if part and len(scenes) != 1:
        raise Problem("--part needs one --scene")
    for scene in scenes:
        shelf = folder / "audio" / scene["id"] / "takes"
        shelf.mkdir(parents=True, exist_ok=True)
        parts = plan(book, scene)
        if part and not 1 <= part <= len(parts):
            raise Problem(f"{scene['id']} has parts 1 to {len(parts)}")
        for old in shelf.iterdir():  # takes of words that are no longer in the script
            if old.stem.rsplit("-", 1)[0] not in {p["id"] for p in parts}:
                old.unlink()
        for n, p in enumerate(parts, 1):
            ready = shelved(shelf, p, scene["cast"])
            have, more = max(ready, default=0), count if n == part else 0 if part else max(0, count - len(ready))
            jobs += [record(book, scene, p, f"{p['id']}-{have + k}", shelf, gate, listen) for k in range(1, more + 1)]
    print(f"recording {len(jobs)} take(s)" if jobs else "every part already has its takes; add some with --part N")
    done = await asyncio.gather(*jobs, return_exceptions=True)  # one failed take should not lose the others
    failed = [d for d in done if isinstance(d, BaseException)]
    for err in dict.fromkeys(map(str, failed)):
        print(f"  a take failed: {err}", file=sys.stderr)
    if failed and len(failed) == len(jobs):
        raise failed[0]
    for scene in scenes:
        report(scene, folder, assemble(book, scene, folder))


def cmd_voice(args):
    book, folder = load(args.book)
    errors = [f"{where}: {m}" for lvl, where, m in check(book, folder) if lvl == "error"]
    if errors:
        raise Problem("fix the script first:\n  " + "\n  ".join(errors))
    asyncio.run(voice(book, folder, args.scene, args.part, args.takes, args.sessions, not args.no_verify))
    return 0


def cmd_takes(args):
    book, folder = load(args.book)
    for scene in chosen_scenes(book, args.scene):
        report(scene, folder, assemble(book, scene, folder))
        print(f"  files: {folder / 'audio' / scene['id'] / 'takes'}")
    return 0


def cmd_pick(args):
    book, folder = load(args.book)
    scene = chosen_scenes(book, [args.scene_id])[0]
    parts = plan(book, scene)
    out = folder / "audio" / scene["id"]
    if not 1 <= args.part <= len(parts) or args.take not in shelved(out / "takes", parts[args.part - 1], scene["cast"]):
        raise Problem(f"there is no take {args.take} of part {args.part}. See: uv run scripts/audiobook.py takes {args.book} --scene {scene['id']}")
    path = out / "picks.json"
    picks = json.loads(path.read_text()) if path.exists() else {}
    picks[parts[args.part - 1]["id"]] = args.take
    path.write_text(json.dumps(picks), encoding="utf-8")
    report(scene, folder, assemble(book, scene, folder))
    print("Now run export again.")
    return 0


# --- design a voice -----------------------------------------------------------------------------------------

def api(method, path, body=None, raw=False):
    key = os.environ.get("GRADIUM_API_KEY", "").strip()
    if not key:
        raise Problem("GRADIUM_API_KEY is not set")
    request = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body else None,
                                     headers={"x-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = response.read()
    except urllib.error.HTTPError as err:
        raise Problem(f"{method} {path}: {err.code} {err.read().decode('utf-8', 'replace')[:300]}") from None
    return data if raw else json.loads(data or b"{}")


def cmd_voices(args):
    """Library voices, best ranked first. Your own and cloned voices only with --mine."""
    found = []
    while True:
        query = urllib.parse.urlencode({"include_catalog": "true", "language": args.language, "limit": 500, "skip": len(found)})
        batch = api("GET", f"/voices/?{query}")
        found += batch
        if len(batch) < 500:
            break
    words = [w.lower() for w in args.find or []]
    text = lambda v: " ".join([ACCENTS.get(v.get("locale"), "")] + [str(v.get(f) or "") for f in ("name", "gender", "age", "locale", "description")]).lower()
    found = [v for v in found if bool(v.get("is_catalog")) != args.mine and all(re.search(rf"\b{re.escape(w)}", text(v)) for w in words)]
    found.sort(key=lambda v: v["rank"] if isinstance(v.get("rank"), (int, float)) else 1e9)
    for v in found[:args.most]:
        print(f"{v['uid']}  {v['name'][:22]:<22}  {', '.join(str(v[f]).lower() for f in ('gender', 'age', 'locale') if v.get(f))}\n"
              f"    {re.sub(chr(10), ' ', v.get('description') or '')[:200]}")
    print(f"{len(found)} voice(s)" + (f", the first {args.most} shown. Narrow it with --find, for example --find male irish warm" if len(found) > args.most else ""))
    return 0


def cmd_design(args):
    book, folder = load(args.book)
    who = book["characters"].get(args.character)
    if not who:
        raise Problem(f"no character {args.character}. This book has: {', '.join(book['characters'])}")
    if args.keep:
        if not args.keep.startswith("vox_emb_"):
            raise Problem("--keep takes a candidate id, which starts with vox_emb_")
        made = api("POST", "/voices/from-embedding", {"embedding_id": args.keep, "name": f"{book['title']}: {who['name']}"[:80],
                                                      "description": who["voice"]["brief"][:200]})
        print(f"{who['name']} now has a permanent voice. Put this in {args.book}, characters.{args.character}.voice:")
        print(json.dumps({**who["voice"], "id": made.get("uid") or made.get("voice_id"), "name": who["name"]}, ensure_ascii=False))
        return 0
    line = next((ln["text"] for s in book["scenes"] for ln in s["lines"]
                 if ln["who"] == args.character and len(spoken_words(ln["text"])) >= 10), None) or "This is how I would sound."
    line = re.sub(r"\s+", " ", lint.TAG.sub(" ", lint.REACTION.sub("", line))).strip()
    made = api("POST", "/voice-generator/generate", {"prompt": who["voice"]["brief"], "language": book.get("language", "en"),
                                                     "n_samples": args.samples})
    out = folder / "auditions" / args.character
    out.mkdir(parents=True, exist_ok=True)
    print(f"Brief: {who['voice']['brief']}\nLine:  {line}")
    for candidate in made["embeddings"]:
        uid, deadline = candidate["embedding_id"], time.monotonic() + 120
        while True:
            state = api("GET", f"/voice-generator/embeddings?embedding_id={uid}")["embeddings"]
            if state and state[0]["ready"]:
                break
            if time.monotonic() > deadline:
                raise Problem(f"candidate {uid} was not ready after two minutes; try again")
            time.sleep(1.5)
        audio = api("POST", "/speech/tts", {"text": line, "voice_id": uid, "model_name": "default", "output_format": "wav",
                                            "only_audio": True}, raw=True)
        (out / f"{uid}.wav").write_bytes(audio)
        print(f"  {out / f'{uid}.wav'}")
    print("Listen, then make one permanent:\n"
          f"  uv run scripts/audiobook.py design {args.book} --character {args.character} --keep <vox_emb_...>\n"
          "The others expire by themselves.")
    return 0


# --- background sound ----------------------------------------------------------------------------------------

def cmd_sounds(args):
    import foley

    book, folder = load(args.book)
    unknown = set(args.sound or []) - set(book.get("sounds", {}))
    if unknown or not book.get("sounds"):
        raise Problem(f"not in the book's sounds: {', '.join(sorted(unknown))}" if unknown else "this book lists no sounds. See references/sound.md")
    long = [n for n, c in book["sounds"].items() if not 1 <= c["seconds"] <= foley.LONGEST]
    if long:
        raise Problem(f"a clip lasts 1 to {foley.LONGEST} seconds: {', '.join(long)}")
    failed = foley.generate(book, folder, args.sound, args.takes)
    for path, why in failed.items():
        print(f"  {path.name}: {why}", file=sys.stderr)
    foley.keep(book, folder)
    for name in args.sound or book["sounds"]:
        for path in sorted((folder / "sounds" / "takes").glob(f"{name}-[0-9]*.wav")):
            print(f"  {path.name}: {foley.events(path)}")
    print(f"files: {folder / 'sounds' / 'takes'}\nTo use another take, set \"take\" on the sound in {args.book}. Then run export again.")
    return 1 if failed else 0


# --- export -------------------------------------------------------------------------------------------------

def cue_times(scene, timing):
    out = {}
    for cue, at in scene.get("cues", {}).items():
        line, word = (at, 0) if isinstance(at, int) else at
        own = [w for w in timing["words"] if w["line"] == line and not w.get("re")]
        if own:
            out[cue] = own[min(word, len(own) - 1)]["a"]
    return out


def other(lines, i, narrators):
    """Who a character is most likely talking to: the nearest other speaker, the narrator only as a last resort."""
    around = [ln for ln in lines[:i][::-1] + lines[i + 1:] if ln["who"] != lines[i]["who"]]
    best = next((ln for ln in around if ln["who"] not in narrators or ln.get("to")), around[0] if around else None)
    return best and best["who"]


def mouths(timing):
    """Per voice: how loud it is, 50 times a second, and which paper mouth to wear, 12.5 times a second."""
    import lips
    import numpy as np
    level = lambda text: np.frombuffer(base64.b64decode(text), np.uint8) / 255
    said = {who: [w for w in timing["words"] if w["who"] == who] for who in timing["cast"]}
    return {who: {"open": m["open"], "lips": lips.track(said[who], level(m["open"]), level(m["wide"]), timing["fps"])} for who, m in timing["mouths"].items()}


def export(book, folder, out):
    import foley
    import numpy as np
    import sound

    foley.keep(book, folder)
    player = out / "player"
    data = {"title": book["title"], "author": book.get("author", ""), "note": book.get("note", ""), "cover": book.get("cover", {}),
            "characters": {k: {f: v.get(f) for f in ("name", "role", "color", "look")} for k, v in book["characters"].items()}, "scenes": []}
    mixes = []
    for scene in book["scenes"]:
        path = folder / "audio" / scene["id"] / "timing.json"
        if not path.exists():
            raise Problem(f"{scene['id']} has no audio yet. Run: uv run scripts/audiobook.py voice {folder / 'book.json'} --scene {scene['id']}")
        timing = json.loads(path.read_text(encoding="utf-8"))
        if timing["script"] != [ln["text"] for ln in scene["lines"]] or timing["cast"] != scene["cast"]:
            print(f"warning: the script of {scene['id']} changed after it was voiced; voice it again", file=sys.stderr)
        absent = [n for n in dict.fromkeys(u["sound"] for u in scene.get("sounds", [])) if not foley.kept(folder, n).exists()]
        if absent:
            raise Problem(f"{scene['id']} needs sounds that are not made yet: {', '.join(absent)}. Run: uv run scripts/audiobook.py sounds {folder / 'book.json'}")
        voices = np.stack(sound.decode(path.parent / "mix.flac", foley.RATE, 2), axis=1)
        full, timing, clear = foley.score(book, scene, timing, folder, voices, foley.RATE)
        sound.encode(full, foley.RATE, path.parent / "scene.flac", ["-c:a", "flac"])
        if clear:
            print(f"{scene['id']}: the voices sit {clear[len(clear) // 2][0]:.0f} dB above the background; closest at "
                  + ", ".join(f"{w!r} ({db:.0f} dB, {at:.0f} s)" for db, w, at in clear[:3]))
            covered = [c for c in clear if c[0] < -2]
            if covered:
                print(f"  warning: a sound covers {len(covered)} word(s): " + ", ".join(f"{w!r} at {at:.1f} s" for _, w, at in covered[:8])
                      + ". Move it with shift, shorten it with cut, or lower its level")
        mixes.append((scene, path.parent / "scene.flac", timing["seconds"]))
        narrators = {w for w in scene["cast"] if book["characters"][w].get("role") == "narrator"}
        # Who each line is for. The narrator talks to the listener unless the line says otherwise.
        said_to = [ln.get("to") or (None if ln["who"] in narrators else other(scene["lines"], i, narrators)) for i, ln in enumerate(scene["lines"])]
        data["scenes"].append({"id": scene["id"], "title": scene["title"], "set": scene.get("set"), "looks": scene.get("looks", {}), "cast": scene["cast"],
                               "seconds": timing["seconds"], "fps": timing["fps"], "audio": f"audio/{scene['id']}.m4a",
                               "cues": cue_times(scene, timing), "lines": [{"to": to} for to in said_to], "words": timing["words"], "mouths": mouths(timing)})
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "player", player, dirs_exist_ok=True)
    (player / "audio").mkdir(exist_ok=True)
    (player / "sets").mkdir(exist_ok=True)
    for src in (folder / "sets").glob("*.js"):
        shutil.copy(src, player / "sets" / src.name)
    known = []
    for name in dict.fromkeys(s["set"] for s in data["scenes"] if s["set"]):
        src = folder / "sets" / f"{name}.js"
        if src.exists():
            known.append(name)
        else:
            print(f"note: no set {src}; that scene plays on a bare stage", file=sys.stderr)
    data["sets"] = known
    (player / "book.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    run = lambda *a: subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, a)], check=True)
    clean = lambda s: re.sub(r"([=;#\\\n])", r"\\\1", s)
    meta, at = [";FFMETADATA1", f"title={clean(book['title'])}", f"artist={clean(book.get('author', ''))}", "genre=Audiobook"], 0.0
    for scene, _, seconds in mixes:
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={at * 1000:.0f}", f"END={(at + seconds + GAP_S) * 1000:.0f}", f"title={clean(scene['title'])}"]
        at += seconds + GAP_S
    (out / "chapters.txt").write_text("\n".join(meta) + "\n", encoding="utf-8")
    pads = ";".join(f"[{i}:a]apad=pad_dur={GAP_S}[a{i}]" for i in range(len(mixes)))
    joined = "".join(f"[a{i}]" for i in range(len(mixes)))
    jobs = [("-i", mix, "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", player / "audio" / f"{scene['id']}.m4a") for scene, mix, _ in mixes]
    jobs.append((*[x for _, mix, _ in mixes for x in ("-i", mix)], "-i", out / "chapters.txt", "-filter_complex",
                 f"{pads};{joined}concat=n={len(mixes)}:v=0:a=1[a]", "-map", "[a]", "-map_metadata", len(mixes), "-c:a", "aac", "-b:a", "128k",
                 "-movflags", "+faststart", "-f", "mp4", out / "audiobook.m4b"))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda job: run(*job), jobs))
    (out / "chapters.txt").unlink()
    print(f"{at / 60:.1f} minutes, {len(mixes)} scenes\n  {out / 'audiobook.m4b'}\n  {player}  (open it with: uv run scripts/audiobook.py serve {player})")


def cmd_export(args):
    book, folder = load(args.book)
    export(book, folder, Path(args.out) if args.out else folder / "out")
    return 0


# --- the rest -----------------------------------------------------------------------------------------------

def cmd_read(args):
    import reader

    try:
        chapters = reader.read_book(args.file)
    except (ValueError, KeyError, StopIteration, OSError) as err:
        raise Problem(f"could not read {args.file}: {err or type(err).__name__}") from None
    if args.chapter is None:
        for i, c in enumerate(chapters, 1):
            print(f"{i:4}  {len(c['text'].split()):6} words  {c['title'][:80]}")
        return 0
    if not 1 <= args.chapter <= len(chapters):
        raise Problem(f"this book has chapters 1 to {len(chapters)}")
    text = chapters[args.chapter - 1]["text"]
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(f"{len(text.split())} words -> {args.out}")
    else:
        print(text)
    return 0


def cmd_make(args):
    import adapt
    import reader

    chapters = reader.read_book(args.file)
    if args.chapter is None and len(chapters) > 1:
        cmd_read(args)
        raise Problem("pick one with --chapter N")
    chapter = chapters[(args.chapter or 1) - 1]
    folder = Path(args.dir or Path(args.file).stem)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "source.txt").write_text(chapter["text"] + "\n", encoding="utf-8")
    target = folder / "book.json"
    if target.exists():
        print(f"using the script already in {target}")
    else:
        print(f"writing the script for {chapter['title']!r} with Claude Code ...")
        book = adapt.adapt(chapter, args.scenes, lambda b: [f"{lvl} {where}: {m}" for lvl, where, m in check(b, folder)])
        target.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    book, _ = load(target)
    for lvl, where, message in check(book, folder):
        print(f"{lvl.upper():7} {where:<18} {message}")
    args.book, args.scene, args.part, args.no_verify = str(target), None, None, False
    cmd_voice(args)
    export(book, folder, folder / "out")
    return 0


class Files(http.server.SimpleHTTPRequestHandler):
    """The standard file server plus byte ranges, without which a browser cannot jump inside an audio file."""

    def send_head(self):
        asked = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        path = Path(self.translate_path(self.path))
        if not asked or not path.is_file():
            return super().send_head()
        size = path.stat().st_size
        first, last = int(asked[1]), min(int(asked[2] or size - 1), size - 1)
        if first > last:
            self.send_error(416)
            return None
        with path.open("rb") as f:
            f.seek(first)
            body = f.read(last - first + 1)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        return io.BytesIO(body)


def cmd_serve(args):
    folder = Path(args.folder)
    if not (folder / "index.html").exists():
        raise Problem(f"{folder} has no index.html; run export first")
    handler = functools.partial(Files, directory=str(folder))
    for port in range(args.port, args.port + 20):  # the next free one, when the port is taken
        try:
            server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
            break
        except OSError:
            continue
    else:
        raise Problem(f"ports {args.port} to {args.port + 19} are all in use; pass --port")
    print(f"http://localhost:{port}  (Ctrl-C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0


def language(text):
    if not re.fullmatch(r"[a-z]{2}", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a two-letter language code such as en")
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, run, *options):
        p = sub.add_parser(name)
        for flags, kw in options:
            p.add_argument(*flags, **kw)
        p.set_defaults(run=run)

    takes = (("--takes",), {"type": int, "default": 3, "help": "takes of each part; the cleanest is kept"})
    sessions = (("--sessions",), {"type": int, "default": 1, "help": "sessions at once; your plan sets the limit"})
    chapter = (("--chapter",), {"type": int})
    add("read", cmd_read, (("file",), {}), chapter, (("--out",), {}))
    add("check", cmd_check, (("book",), {}))
    scene = (("--scene",), {"action": "append"})
    add("words", cmd_words, (("book",), {}), scene, (("--line",), {"type": int, "help": "this line only, counted from 0"}))
    add("voice", cmd_voice, (("book",), {}), scene, (("--part",), {"type": int, "help": "record more takes of this part only"}), takes, sessions, (("--no-verify",), {"action": "store_true"}))
    add("takes", cmd_takes, (("book",), {}), scene)
    add("pick", cmd_pick, (("book",), {}), (("scene_id",), {"metavar": "scene"}), (("part",), {"type": int}), (("take",), {"type": int}))
    add("voices", cmd_voices, (("--language",), {"default": "en", "type": language, "help": "two letters: en, fr, de, es, pt"}), (("--find",), {"nargs": "+", "help": "words the description must have"}),
        (("--mine",), {"action": "store_true", "help": "the voices in your own account instead"}), (("--most",), {"type": int, "default": 25}))
    add("design", cmd_design, (("book",), {}), (("--character",), {"required": True}), (("--samples",), {"type": int, "default": 3}), (("--keep",), {}))
    add("sounds", cmd_sounds, (("book",), {}), (("--sound",), {"action": "append", "help": "make another take of this one"}), (("--takes",), {"type": int, "default": 1}))
    add("export", cmd_export, (("book",), {}), (("--out",), {}))
    add("make", cmd_make, (("file",), {}), chapter, (("--dir",), {}), (("--scenes",), {"type": int, "default": 2}), takes, sessions)
    add("serve", cmd_serve, (("folder",), {}), (("--port",), {"type": int, "default": 8765}))
    args = parser.parse_args()
    try:
        return args.run(args)
    except (Problem, duplex.Refused, RuntimeError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
