# /// script
# requires-python = ">=3.10"
# dependencies = ["websockets>=14", "numpy>=1.26", "pypdf>=5"]
# ///
"""Checks that need no API key:  uv run tests/test_offline.py"""

import copy
import functools
import http.server
import json
import re
import sys
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import audiobook
import foley
import lint
import lips
import numpy as np
import reader
import sound
import takes

DEMO = ROOT / "examples" / "speckled-band"


def epub(path, chapters, extra=""):
    page = "<html xmlns='http://www.w3.org/1999/xhtml'><head><style>p{{}}</style></head><body><h1>{}</h1><p>{}</p></body></html>"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("META-INF/container.xml", "<container xmlns='urn:oasis:names:tc:opendocument:xmlns:container'><rootfiles><rootfile full-path='O/b.opf'/></rootfiles></container>")
        items = "".join(f"<item id='c{i}' href='c%20{i}.xhtml' media-type='application/xhtml+xml'/>" for i in range(len(chapters)))
        spine = "".join(f"<itemref idref='c{i}'/>" for i in range(len(chapters)))
        z.writestr("O/b.opf", f"{extra}<package xmlns='http://www.idpf.org/2007/opf'><manifest>{items}</manifest><spine>{spine}</spine></package>")
        for i, (title, text) in enumerate(chapters):
            z.writestr(f"O/c {i}.xhtml", page.format(title, text))


def test_reads_an_epub_in_spine_order():
    with tempfile.TemporaryDirectory() as d:
        epub(f"{d}/a.epub", [("One", "First words. " * 40), ("Two", "Second words. " * 40)])
        found = reader.read_book(f"{d}/a.epub")
        assert [c["title"] for c in found] == ["One", "Two"], found
        assert "First words." in found[0]["text"] and "p{" not in found[0]["text"]


def test_refuses_an_epub_with_xml_entities():
    with tempfile.TemporaryDirectory() as d:
        epub(f"{d}/a.epub", [("One", "Words. " * 60)], extra="<!DOCTYPE x [<!ENTITY a 'b'>]>")
        try:
            reader.read_book(f"{d}/a.epub")
        except ValueError:
            return
        raise AssertionError("an EPUB with entity declarations was accepted")


def test_a_pdf_is_split_into_chapters_without_heads_and_page_numbers():
    import pypdf

    def pages(*texts, outline=()):
        class Fake:
            def __init__(self, path):
                self.pages = [type("Page", (), {"extract_text": lambda self, t=t: t})() for t in texts]
                self.outline = [type("Mark", (), {"title": t, "page": n})() for n, t in outline]

            def get_destination_page_number(self, mark):
                return mark.page
        return Fake

    body = "\n".join(["The wind blew all night, and nobody in the har-", "bour slept. In the morning the ﬁrst boat was gone.", "Part two of the plan was simpler. " * 3] * 3)
    book = [f"THE HARBOUR\n{k}\n{head}{body}" for k, head in enumerate(["Chapter One\nThe Man with the Dry Boots\n", "", "Chapter Two\n", ""], 1)]
    real, chapters = pypdf.PdfReader, None
    try:
        pypdf.PdfReader = pages(*book)
        chapters = reader.read_pdf("x.pdf")
        assert [c["title"] for c in chapters] == ["Chapter One The Man with the Dry Boots", "Chapter Two"], [c["title"] for c in chapters]
        text = chapters[0]["text"]
        assert "HARBOUR" not in text and "harbour slept" in text and "first boat" in text and not re.search(r"\d", text) and text.startswith("The wind"), text[:200]
        pypdf.PdfReader = pages(*[t.replace("Chapter One\n", "").replace("Chapter Two\n", "Salt\n") for t in book], outline=[(0, "The Man with the Dry Boots"), (2, "Salt")])
        chapters = reader.read_pdf("x.pdf")
        assert [c["title"] for c in chapters] == ["The Man with the Dry Boots", "Salt"] and all(c["text"].startswith("The wind") for c in chapters), chapters
    finally:
        pypdf.PdfReader = real


def test_the_demo_script_is_clean():
    book, folder = audiobook.load(DEMO / "book.json")
    # [afraid] is undocumented but allowed: it is the only tag for open fear
    assert [(where, m.split()[0]) for _, where, m in audiobook.check(book, folder)] == [("lady line 9", "[afraid]")]


def test_check_finds_invented_lines_and_broken_casting():
    book, folder = audiobook.load(DEMO / "book.json")
    book = copy.deepcopy(book)
    book["scenes"][0]["lines"][0]["text"] = "Quantum bananas negotiate reluctantly beneath seventeen electric umbrellas."
    book["scenes"][1]["cast"].append("helen")
    book["scenes"][2]["cues"]["hiss"] = 900
    said = " | ".join(m for _, _, m in audiobook.check(book, folder))
    assert "author's wording" in said and "4 voices" in said and "points past the script" in said, said


def test_the_checker_knows_which_tags_work():
    def says(text):
        return " ".join(f"{level}: {m}" for level, m in lint.check_line(text))

    assert "error" in says("[sad:high] He is a hard man.")  # the server ends the session on this one
    for text in ("[afraid] It is fear.", "[hesitant] Yes, all.", "[whispering:3] Hush now.", "in the dark,[[indeed]] and the cold"):
        assert "warning" in says(text), text
    for text in ("[whispering:1.3] Hush now.", "You have **not**.", "a mass of metal had fallen-", "the Roylotts.[[mhm]] My sister"):
        assert says(text) == "", (text, says(text))
    assert lint.fix_text("[sad:high] Yes. [whispering:3] No.") == "[sad] Yes. [whispering:1.3] No."


def test_an_emotion_does_not_run_on_into_the_next_line():
    lines = [(0, "[dramatic] It is a swamp adder!"), (0, "Violence does recoil."), (1, "Quite."), (0, "[sad] Yes."), (0, "[angry] No.")]
    assert [t for _, t in takes.scoped(lines)] == [lines[0][1], "[none] Violence does recoil.", "Quite.", "[sad] Yes.", "[angry] No."]


def test_emotions_are_found_word_by_word():
    assert takes.feelings("She cried out. [screaming] Helen! [none] And fell.") == [("", 0, 3), ("screaming", 3, 4), ("", 4, 6)]


def test_scenes_are_cut_where_nobody_notices():
    words = "one two three four five six seven eight nine ten."
    lines = [(i % 2, words) for i in range(40)]
    lines[15] = (1, words[:-1] + "-")  # 16 cuts in on 15
    lines[13] = (1, "one two,[[mhm]] three.")
    lines[8] = (0, "[shouting] " + words)
    parts = takes.cut(lines, 3, pauses={30})
    assert parts[0][0] == 0 and parts[-1][1] == 40 and all(a[1] == b[0] for a, b in zip(parts, parts[1:]))
    assert {30} <= {a for a, _ in parts} and not {8, 13, 16} & {a for a, _ in parts}, parts
    assert all(sum(len(lint.spoken(t)) for _, t in lines[a:b]) <= takes.PART_WORDS for a, b in parts)


def tone(seconds, loud, rate=48000):
    return (loud * np.sin(np.arange(int(seconds * rate)) / rate * 2 * np.pi * 220)).astype(np.float32)


def test_a_reaction_nobody_can_hear_is_dropped():
    rate, quiet = 48000, np.zeros(48000 * 4, np.float32)
    words = [{"text": "Roylotts.", "speaker": 0, "start_s": 0.5, "stop_s": 1, "line": 1},
             {"text": "mhm", "speaker": 1, "start_s": 1.0, "stop_s": 1.4, "line": 1, "reaction": True}]
    assert takes.silent_reactions(words, [tone(4, 0.2), quiet], rate) == [words[1]]
    heard = quiet.copy()
    heard[rate:rate + 14400] = tone(0.3, 0.2)
    assert takes.silent_reactions(words, [tone(4, 0.2), heard], rate) == []


def test_parts_join_with_the_words_in_step():
    rate, still = 48000, np.zeros(24000, np.float32)
    piece = [np.concatenate([still, tone(1, 0.2), still])], [{"text": "Yes.", "speaker": 0, "start_s": 0.5, "stop_s": 1.5}]
    (track,), words = takes.join([piece, piece], rate, [1.4])
    for w in words:
        at = int(w["start_s"] * rate)
        assert np.abs(track[at + 480:at + 4800]).max() > 0.15 and np.abs(track[at - 4800:at - 480]).max() < 0.01, w
    assert abs(words[1]["start_s"] - words[0]["stop_s"] - 1.4) < 0.05, words


def test_the_best_take_is_the_one_without_faults():
    good = {"matched": True, "gap": (0.6, 1), "clipped": 0, "errors": {"a": 0.0}, "wrong": {"a": 0}, "silent": [], "overlap": 1,
            "sound": [[0, 0, "", -20.0, 120], [0, 1, "whispering", -28.0, 110]]}
    normal = takes.normals([good])
    for fault in ({"gap": (5.2, 30)}, {"silent": ["mhm"]}, {"wrong": {"a": 1}}, {"sound": [[0, 1, "whispering", -20.0, 120]]}):
        assert takes.rank(good, normal) < takes.rank({**good, **fault}, normal), fault
    softer = {**good, "overlap": 0, "sound": [good["sound"][0], [0, 1, "whispering", -32.0, 110]]}
    assert takes.rank(softer, normal) < takes.rank(good, normal)


def test_nothing_is_louder_than_the_ceiling():
    assert np.abs(sound.stereo([tone(1, 0.9), tone(1, 0.9)], [0, 0])).max() <= 0.8415


def test_word_check_ignores_how_numbers_are_written():
    assert sound.word_errors("Twelve struck, and Mr. Holmes sat.", "12 struck and mr holmes sat") == (0, [])
    rate, missing = sound.word_errors("It was the speckled band", "It was the band")
    assert rate == 0.2 and missing == ["speckled"]
    assert sound.word_errors("the cross bar", "the crossbar") == (0, [])
    assert sound.word_errors("Yes, all.", "yes um all")[1] == ["extra words after yes (heard: um)"]


def test_narration_goes_to_the_listener_and_dialogue_to_a_person():
    lines = [{"who": "n"}, {"who": "a"}, {"who": "b"}, {"who": "n"}, {"who": "a"}]
    assert audiobook.other(lines, 1, {"n"}) == "b" and audiobook.other(lines, 4, {"n"}) == "b"


def test_lips_close_on_m_b_p_and_in_silence():
    words = [{"t": "Mama", "a": 0.2, "b": 0.8}, {"t": "bows.", "a": 1.2, "b": 1.7}]
    loud = [0.0] * 100
    for start, end in ((13, 24), (28, 40), (64, 85)):  # ma, ma, bows: the lips are shut in between
        loud[start:end] = [0.9] * (end - start)
    track = lips.track(words, loud, [0.1] * 100, 50)
    assert len(track) == 25 and track[22:] == "..." and set(track[10:14]) == {"."}, track
    assert track[2:10].count("M") == 2 and "A" in track[2:10] and "M" in track[14:17], track


def test_lips_move_for_sound_that_is_not_in_the_script():
    assert set(lips.track([], [0.8] * 40, [0.1] * 40, 50)) == {"I"}


def test_words_become_mouth_shapes():
    said = {w: lips.sounds(w) for w in ("time", "Stoner", "whispered", "you", "12", "\u0939\u093e\u0901")}
    assert said["time"] == "TAEM" and said["you"] == "EU" and said["12"] == said["\u0939\u093e\u0901"] == "", said


def test_the_player_has_every_mouth():
    kit = (ROOT / "player" / "kit.js").read_text()
    drawn = set(re.findall(r"^  '?([A-Z.])'?: \{ d:", kit, re.MULTILINE))
    assert drawn == {shape for shape, *_ in lips.SOUNDS.values()}, drawn


def test_the_server_can_send_part_of_a_file():
    with tempfile.TemporaryDirectory() as d:
        Path(d, "a.m4a").write_bytes(bytes(range(100)))
        quiet = type("Quiet", (audiobook.Files,), {"log_message": lambda *a: None})
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=d))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for asked, status, body in (("bytes=40-49", 206, bytes(range(40, 50))), ("bytes=90-", 206, bytes(range(90, 100))), ("", 200, bytes(range(100)))):
            request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}/a.m4a", headers={"Range": asked} if asked else {})
            with urllib.request.urlopen(request, timeout=5) as response:
                assert (response.status, response.read()) == (status, body), asked
        server.shutdown()


def test_clips_are_found_in_what_codex_reports():
    def event(tool, asked, content, status="completed"):
        return json.dumps({"type": "item.completed", "item": {"type": "mcp_tool_call", "tool": tool, "status": status, "arguments": asked, "result": {"content": content}}})
    wav = lambda n: {"type": "resource_link", "name": f"{n}.wav", "size": 9, "_meta": {"openai/downloadUrl": f"https://x.oaiusercontent.com/{n}"}}
    ask = lambda d: {"caption": {"description": d}, "seconds": 9}
    made, wrong = foley.results("\n".join([
        "not json", event("sound.generate_audio", ask("owl"), [wav("a"), {"type": "text", "text": "Task ID: audiogen_1"}]),
        event("sound.generate_audio", ask("bell"), [{"type": "text", "text": "pending, Task ID: audiogen_2"}]),
        event("sound.get_audio_result", {"task_id": "audiogen_2"}, [wav("b")]),
        event("sound.generate_audio", ask("cry"), [{"type": "text", "text": "moderation_blocked"}], "failed")]))
    assert made == {"owl": ("https://x.oaiusercontent.com/a", 9), "bell": ("https://x.oaiusercontent.com/b", 9)}, made
    assert wrong == {"cry": "moderation_blocked"}, wrong
    for bad in ("http://x.oaiusercontent.com/a", "https://oaiusercontent.com.evil.example/a"):
        try:
            foley.fetch(bad, 9, Path("never"))
        except RuntimeError:
            continue
        raise AssertionError(bad)


def stage_for_sound(folder, uses):
    """One second of silence, two of speech, two of silence, with a tone and a click to lay under it."""
    rate = foley.RATE
    voice = np.concatenate([np.zeros(rate), tone(2, 0.1), np.zeros(2 * rate)]).astype(np.float32)
    mouth = sound.mouth(voice, rate)
    timing = {"seconds": 5.0, "fps": sound.FPS, "words": [{"t": "word", "a": 1.0, "b": 3.0, "who": "a", "line": 0}], "mouths": {"a": mouth}}
    (folder / "sounds").mkdir()
    for name, x in (("hum", tone(4, 0.2)), ("knock", np.concatenate([tone(0.5, 0.5), np.zeros(rate)]))):
        sound.encode(np.stack([x, x], axis=1), rate, foley.kept(folder, name), ["-c:a", "aac", "-b:a", "192k"])
    scene = {"id": "s", "lines": [{"who": "a", "text": "word"}], "cues": {"go": 0}, "lead": 1.0, "tail": 0.5, "sounds": uses}
    return scene, timing, np.stack([voice, voice], axis=1)


def test_background_sits_under_the_voices_and_starts_on_its_cue():
    rate, db = foley.RATE, lambda x: 20 * np.log10(np.sqrt((x**2).mean()) + 1e-9)
    with tempfile.TemporaryDirectory() as d:
        scene, timing, voices = stage_for_sound(Path(d), [{"sound": "hum", "to": "end", "level": -20}])
        full, longer, clear = foley.score({}, scene, timing, Path(d), voices, rate)
        lead = longer["words"][0]["a"] - 1.0
        frames = len(audiobook.base64.b64decode(longer["mouths"]["a"]["open"]))
        assert abs(lead * 50 % 4) < 0.01 and frames == 250 + lead * 50, "the lips would drift from the sound"
        quiet, spoken = full[int(4.9 * rate):int(5.2 * rate)], clear[0][0]
        assert db(quiet) < 20 * np.log10(sound.TARGET) - 17 and spoken > 20, (db(quiet), spoken)
        assert np.abs(full[-50:]).max() < 0.002 and np.abs(full[:50]).max() < 0.002, "it starts or stops with a click"
    with tempfile.TemporaryDirectory() as d:
        scene, timing, voices = stage_for_sound(Path(d), [{"sound": "knock", "at": "go", "shift": 2.5, "level": -6, "pan": 1}])
        room = np.zeros((6 * rate, 2), np.float32)
        out = foley.lay({}, scene, timing, Path(d), room, rate)
        assert abs(np.flatnonzero(np.abs(out[:, 1]) > 0.005)[0] / rate - 3.5) < 0.05, "not on its cue"
        assert np.abs(out[:, 0]).max() < 1e-6, "panned right, heard left"


def test_slower_is_lower_and_beds_do_not_pop():
    rate = foley.RATE
    with tempfile.TemporaryDirectory() as d:
        pitch = lambda x: np.fft.rfftfreq(len(x), 1 / rate)[np.abs(np.fft.rfft(x)).argmax()]
        heard = []
        for speed in (1, 0.5):
            (Path(d) / str(speed)).mkdir()
            scene, timing, _ = stage_for_sound(Path(d) / str(speed), [{"sound": "hum", "speed": speed, "cut": [0, 1]}])
            heard.append(foley.lay({}, scene, timing, Path(d) / str(speed), np.zeros((5 * rate, 2), np.float32), rate)[:, 0])
        assert abs(pitch(heard[0]) / pitch(heard[1]) - 2) < 0.05, "half the speed is not half the pitch"
        assert np.flatnonzero(np.abs(heard[1]) > 1e-3)[-1] > 1.8 * rate, "half the speed is not twice as long"
    bed = np.stack([tone(4, 0.02)] * 2, axis=1).astype(np.float32)
    popping = bed.copy()
    popping[2 * rate:2 * rate + 2000] *= 30
    calm = foley.calm(popping, rate, 0.04)
    assert np.abs(calm).max() < 0.1 and np.allclose(calm[:rate], bed[:rate], atol=1e-4), np.abs(calm).max()


def test_a_scene_without_sounds_is_left_alone():
    voices = np.ones((10, 2), np.float32)
    full, timing, clear = foley.score({}, {"id": "s", "lines": []}, {"seconds": 1}, None, voices, 48000)
    assert full is voices and timing == {"seconds": 1} and clear == []


def test_mistakes_in_the_sounds_are_reported():
    book, scene = {"sounds": {"owl": {}}}, {"id": "s", "lines": [1, 2], "cues": {"go": 0}}
    say = lambda use: [m for _, _, m in foley.problems(book, scene | {"sounds": [use]})]
    assert say({"sound": "owl", "at": "go"}) == [] and say({"sound": "owl", "at": [1, 3], "to": "end"}) == []
    assert say({"sound": "cow"}) and say({"sound": "owl", "at": "gone"}) and say({"sound": "owl", "at": 2}) and say({"sound": "owl", "level": 3})


def test_every_sound_in_the_demo_is_there_and_used():
    book = json.loads((DEMO / "book.json").read_text())
    used = {use["sound"] for scene in book["scenes"] for use in scene["sounds"]}
    assert used == set(book["sounds"]), used ^ set(book["sounds"])
    if (DEMO / "sounds").exists():  # the skill ships without the clips
        assert not [n for n in used if not foley.kept(DEMO, n).exists()]
    assert not [m for scene in book["scenes"] for level, _, m in foley.problems(book, scene) if level == "error"]


def test_every_set_and_look_in_the_demo_exists():
    book = json.loads((DEMO / "book.json").read_text())
    kit = (ROOT / "player" / "kit.js").read_text()
    for scene in book["scenes"]:
        assert (DEMO / "sets" / f"{scene['set']}.js").exists(), scene["set"]
        source = (DEMO / "sets" / f"{scene['set']}.js").read_text()
        for cue in scene["cues"]:
            assert f"'{cue}'" in source, f"{scene['set']}.js never uses the cue {cue}"
    for person in book["characters"].values():
        assert f"  {person['look']['coat']}: {{" in kit, person["look"]["coat"]


def test_the_acting_guide_lists_the_tags_the_checker_allows():
    guide = (ROOT / "references" / "acting.md").read_text()
    table = {name.strip(): float(limit) for limit, names in re.findall(r"^\| ([\d.]+) \| ([a-z, ]+) \|$", guide, re.M) for name in names.split(",")}
    assert table == lint.SUPPORTED, set(table.items()) ^ set(lint.SUPPORTED.items())
    known = lint.EMOTIONS.keys() | lint.BURSTS | lint.RESET
    for tag in re.findall(r"(?<!\[)\[([a-z_]+)(?::[\d.]+)?\](?!\])", guide.split("Unknown names are skipped")[0].split("## 3.")[0] + guide.split("## 4.")[1]):
        assert tag in known, tag


def test_the_demo_quotes_in_the_acting_guide_are_real():
    guide = re.sub(r"\s+", " ", (ROOT / "references" / "acting.md").read_text())
    lines = [ln["text"] for s in json.loads((DEMO / "book.json").read_text())["scenes"] for ln in s["lines"]]
    for quote in ("[afraid] It is fear, Mr. Holmes. It is terror.", "You have **not**.", "What has she been **saying** to you?", "Holmes, the **busybody**!",
                  "the Roylotts of Stoke Moran.[[mhm]] My sister died", "Your conversation is most entertaining."):
        assert quote in guide and any(quote in t for t in lines), quote


def test_a_clip_says_where_it_is_loud():
    t = np.arange(4 * foley.RATE) / foley.RATE
    knock = np.where((t > 1) & (t < 1.5) | (t > 3) & (t < 3.2), np.sin(2 * np.pi * 300 * t) * 0.5, 0)
    with tempfile.TemporaryDirectory() as tmp:
        for name, x in {"knock": knock, "rain": np.sin(2 * np.pi * 300 * t) * 0.5, "empty": knock * 1e-4}.items():
            sound.encode(np.stack([x, x], 1).astype(np.float32), foley.RATE, Path(tmp) / f"{name}.flac", ["-c:a", "flac"])
        said = {name: foley.events(Path(tmp) / f"{name}.flac") for name in ("knock", "rain", "empty")}
    assert said["knock"].startswith("loud at 1.0 to 1.5 s, 3.0 to 3.2 s"), said
    assert "steady" in said["rain"] and "silent" in said["empty"], said


def test_a_tag_right_after_a_pause_is_reported():
    book = json.loads((DEMO / "book.json").read_text())
    said = lambda b: [where for _, where, m in audiobook.check(b, DEMO) if "a pause starts a new recording" in m]
    assert not said(book)
    line = next(i for i, ln in enumerate(book["scenes"][0]["lines"]) if i and "pause" not in ln and ln["text"].startswith("["))
    book["scenes"][0]["lines"][line]["pause"] = 1.2
    assert said(book) == [f"lady line {line}"]


def test_a_sound_without_a_prompt_is_your_own_recording():
    with tempfile.TemporaryDirectory() as tmp:
        assert foley.generate({"sounds": {"rain": {"seconds": 12}}}, Path(tmp)) == {}
        assert not list((Path(tmp) / "sounds" / "takes").iterdir())


if __name__ == "__main__":
    failed = 0
    for name, test in [(k, v) for k, v in globals().items() if k.startswith("test_")]:
        try:
            test()
            print("ok  ", name)
        except Exception as err:  # noqa: BLE001
            failed += 1
            print("FAIL", name, "-", type(err).__name__, err)
    sys.exit(1 if failed else 0)
