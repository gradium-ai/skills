# /// script
# requires-python = ">=3.10"
# ///
"""Check a Full-Duplex TTS script before it is voiced.

    python lint.py script.json          # report; exit code 1 if a line would end the session
    python lint.py script.json --fix    # also rewrite the file with the safe fixes applied

An ERROR is markup the API refuses: it ends the whole session, and the audio made so far is lost.
A WARNING is accepted by the API but is known to sound bad, or to do nothing.

Importable: check_script(script) -> [(level, line_index, message)], fix_text(text) -> text.
"""

import json
import re
import sys

# Emotions and the highest level each one takes, from docs.gradium.ai/guides/conversation-tags.
SUPPORTED = {"affectionate": 1.5, "angry": 1, "assertive": 1, "disappointed": 1.5, "disgusted": 1, "dramatic": 2,
             "embarrassed": 1.3, "flirtatious": 1.5, "frustrated": 1.5, "guilty": 1, "happy": 1.5, "hesitant": 1,
             "playful": 1, "sad": 1, "sarcastic": 1, "screaming": 1.5, "shouting": 1, "soothing": 1, "surprised": 1.5,
             "whispering": 1.3}
EXPERIMENTAL = {"apologetic": 1, "bored": 1.5, "calm": 1.5, "confused": 1.5, "curious": 1, "encouraging": 1.5,
                "excited": 1.5, "mumbling": 1, "nostalgic": 1.5, "proud": 1, "relieved": 1.5}
EMOTIONS = {**SUPPORTED, **EXPERIMENTAL, "afraid": 1}  # not documented, but there is no other tag for open fear
# Names from older lists. The server takes them without a word, and the line comes out much like an untagged one.
RETIRED = {"amused": "playful, sarcastic or [laughter]",
           "crying": "sad", "envious": "disappointed", "grateful": "affectionate", "laughing": "[laughter]", "singing": "nothing"}
RESET = {"none", "neutral"}
BURSTS = {"laughter", "breath", "throat_clear", "sigh", "cough", "sneeze", "sniff"}
WEAK_BURSTS = BURSTS - {"laughter"}
RENAMED = {"laugh": "laughter", "laughs": "laughter", "throatclearing": "throat_clear", "sighs": "sigh"}
# Reactions that were silent in half or more of 172 test takes.
QUIET_REACTIONS = {"right", "indeed", "yes", "i see", "go on", "dear me"}
MAX_SPEAKERS = 3
MAX_WORDS = 35  # per line; past about ten seconds of one voice the delivery goes flat
ROBOTIC = {"ha", "haha", "hah", "hahaha", "heh"}
FILLERS = {"um", "uh", "er", "erm", "uhm", "euh", "hmm", "hm"}

TAG = re.compile(r"(?<!\[)\[([^\[\]]*)\](?!\])")
REACTION = re.compile(r"\[\[([^\[\]]*)\]\]")
BREAK = re.compile(r"<break\s+time\s*=\s*\"([0-9.]+)s\"\s*/>")
ANY_ANGLE = re.compile(r"<[^>]*>")
TAG_PARTS = re.compile(r"([A-Za-z_]+)\s*(?::\s*([A-Za-z0-9.]+)|([+-]+))?")


def spoken(text, reactions=False):
    """The words a line is spoken as, markup removed. With reactions=True the listener's words count too."""
    text = REACTION.sub(lambda m: f" {m.group(1)} " if reactions else " ", text)
    text = TAG.sub(" ", ANY_ANGLE.sub(" ", text)).replace("**", "")
    return re.findall(r"[^\W_][\w'’.-]*", text)


def _tag_issue(inner):
    """(level, message) for one [tag], or None when it is fine."""
    m = TAG_PARTS.fullmatch(inner.strip())
    if not m:
        return "warning", f"[{inner}] is not a tag the model knows; it is ignored"
    name, level, signs = m.group(1), m.group(2), m.group(3)
    low = name.lower()
    if low in BURSTS:
        if level or signs:
            return "error", f"[{inner}]: a sound takes no strength; write [{low}]"
        if name != low:
            return "warning", f"[{inner}] must be lowercase or it is ignored"
        if low in WEAK_BURSTS:
            return "warning", f"[{low}] is experimental and may make no sound; only [laughter] is reliable"
        return None
    if low in RESET:
        return None if name == low and not (level or signs) else ("warning", f"write [{low}] plainly, in lowercase")
    if low in RETIRED:
        return "warning", f"[{low}] is no longer a supported emotion and is hardly heard; use {RETIRED[low]}"
    if low not in EMOTIONS:
        return "warning", f"[{inner}] is not in the emotion list; it is ignored and the line is spoken plainly"
    if name != low:
        return "warning", f"[{inner}] must be lowercase or it is ignored"
    if signs:
        return "warning", f"[{inner}] is ignored; a strength is a number, as in [{low}:{EMOTIONS[low]:g}]"
    if level:
        if not re.fullmatch(r"\d+(\.\d+)?|\.\d+", level):
            return "error", f"[{inner}]: a strength is a number, as in [{low}:{EMOTIONS[low]:g}]"
        if float(level) > EMOTIONS[low]:
            return "warning", f"[{inner}]: the highest level of {low} is {EMOTIONS[low]:g}"
    if low == "hesitant":
        return "warning", "[hesitant] adds um and uh that are not in the script; for a book, use [guilty] or [embarrassed]"
    if low == "afraid":
        return "warning", "[afraid] is undocumented and often faint; right for open fear, but record extra takes and have someone listen"
    if low in EXPERIMENTAL:
        return "warning", f"[{low}] is experimental and less convincing; prefer one of: {', '.join(SUPPORTED)}"
    return None


def check_line(text):
    """[(level, message)] for one line of text."""
    out = []
    add = lambda level, msg: out.append((level, msg))  # noqa: E731
    bare = text.strip()
    if not spoken(bare):
        add("error", "the line has no words to speak")
    # Listener reactions.
    if re.match(r"(?:\s|\[[^\[\]]*\](?!\])|<[^>]*>)*\[\[", bare):
        add("error", "a line cannot start with a [[reaction]]; attach it to the word it lands on")
    if re.search(r"\]\]\s*\[\[", bare):
        add("error", "a word takes one [[reaction]] at most")
    elif re.search(r"\s\[\[", bare):
        add("warning", "a [[reaction]] should touch the word before it, with no space: hour[[oh wow]]")
    for m in REACTION.finditer(bare):
        inner = m.group(1)
        words = inner.split()
        if not words or re.search(r"[<>~\[\]*]", inner):
            add("error", f"[[{inner}]]: plain words only inside a reaction, no tag, < > ~ or *")
        elif inner.strip().lower() in BURSTS:
            add("warning", f"[[{inner}]] is read aloud as the word; drop it or use a spoken reaction")
        elif {re.sub(r"\W", "", w.lower()) for w in words} & ROBOTIC:
            add("warning", f"[[{inner}]] is often silent or robotic; use mhm, oh wow or quite so")
        elif re.sub(r"[^\w ]", "", inner.lower()).strip() in QUIET_REACTIONS:
            add("warning", f"[[{inner}]] is silent in about half of the takes or more; mhm, oh wow and quite so nearly always sound")
        elif len(words) > 3:
            add("warning", f"[[{inner}]] is too long for a reaction; send it as the other speaker's own line")
    if re.search(r"\[\[[^\]]*$|\[\[[^\]]*\](?!\])", REACTION.sub("", bare)):
        add("error", "a [[reaction]] is not closed")
    # Tags.
    rest = REACTION.sub(" ", bare)
    tags = [m.group(1) for m in TAG.finditer(rest)]
    for inner in tags:
        issue = _tag_issue(inner)
        if issue:
            add(*issue)
    names = [TAG_PARTS.match(t.strip()).group(1).lower() for t in tags if TAG_PARTS.match(t.strip())]
    laughs = names.count("laughter")
    if laughs > 1:
        add("warning", "more than one [laughter] in a line; keep one")
    if laughs and re.search(r"\[laughter\]\s*[.!?]*\s*$", rest) and len(spoken(rest)) > 0:
        add("warning", "a [laughter] that ends the turn sounds like laughing at your own joke; open the next line with it")
    if re.search(r"\[sarcastic[^\]]*\]\s*\[laughter\]", rest):
        add("warning", "[sarcastic] right before [laughter] comes out shrill; keep one")
    # Stress, pauses, punctuation.
    if rest.count("**") % 2:
        add("error", "a ** stress span is not closed")
    for m in re.finditer(r"\*\*([^*]+)\*\*", rest):
        if len(m.group(1).split()) > 3:
            add("warning", f"**{m.group(1)}**: stress one to three words")
    no_break = BREAK.sub(" ", rest)
    if ANY_ANGLE.search(no_break):
        add("warning", 'the only angle-bracket tag is <break time="0.3s"/>; anything else is read or dropped')
    for m in BREAK.finditer(rest):
        seconds = float(m.group(1))
        if not 0.1 <= seconds <= 2:
            add("warning", f"a break of {seconds}s is outside the 0.1 to 2 second range")
    if re.search(r"\d\s*<break|/>\s*\d", rest):
        add("warning", "a break next to a number often comes out as a filler sound; move it")
    plain = " ".join(spoken(rest))
    if len(plain.split()) > MAX_WORDS:
        add("warning", f"{len(plain.split())} words in one line; split it and let the other speaker react (aim under {MAX_WORDS})")
    stripped = TAG.sub(" ", no_break)
    if re.search(r"[\"“”«»]", stripped):
        add("warning", "quote marks make the voice stop before and after the quote; remove them")
    if re.search(r"[;:()…]|\.{2,}|—|–", stripped):
        add("warning", "use only . , ? ! as punctuation; rewrite colons, semicolons, brackets, dashes and ellipses")
    if re.search(r"https?://|www\.|[#`_|]", stripped):
        add("warning", "links and markdown are read aloud or mangled; say it in words")
    if {w.lower().strip(".,?!") for w in stripped.split()} & FILLERS:
        add("warning", "written um, uh or hmm in the speaker's own line often comes out as a noise; drop it, or give hmm to the listener as a [[reaction]]")
    if re.search(r"\b\d{7,}\b|\b(?:\d[ -]){6,}\d\b", stripped):
        add("warning", "long digit strings (phone numbers, codes) are the model's weakest spot; say them in groups of words")
    if re.search(r"\b[A-Za-z]+\d+\b", stripped):
        add("warning", "a word that mixes letters and digits may be misread; write GPT 4, not GPT4")
    if re.search(r"(?:\s-|--|-[.,!?])\s*$", stripped):
        add("warning", "to let the next speaker cut in, end on word- with nothing after the hyphen")
    return out


def _lines(script):
    lines = script["lines"] if isinstance(script, dict) else script
    return [(ln.get("speaker", ln.get("speaker_id")), str(ln.get("text", ""))) for ln in lines]


def check_script(script):
    """[(level, line_index or None, message)] for a whole script: {"voices": [...], "lines": [{"speaker", "text"}]}."""
    out = []
    lines = _lines(script)
    voices = script.get("voices") if isinstance(script, dict) else None
    speakers = len(voices) if voices else max([s for s, _ in lines if isinstance(s, int)] + [1]) + 1
    if speakers > MAX_SPEAKERS:
        out.append(("error", None, f"{speakers} voices; a session takes two or three"))
    if speakers < 2:
        out.append(("error", None, "a session needs at least two voices"))
    emotional = laughs = breaks = 0
    for i, (speaker, text) in enumerate(lines):
        if isinstance(speaker, bool) or not isinstance(speaker, int):
            out.append(("error", i, f"speaker must be a whole number, got {speaker!r}"))
        elif not 0 <= speaker < speakers:
            out.append(("error", i, f"speaker {speaker} is out of range for {speakers} voices"))
        out += [(level, i, msg) for level, msg in check_line(text)]
        rest = REACTION.sub(" ", text)
        names = [m.group(1).strip().split(":")[0].rstrip("+-").lower() for m in TAG.finditer(rest)]
        emotional += any(n in EMOTIONS for n in names)
        laughs += names.count("laughter")
        breaks += len(BREAK.findall(rest))
        if rest.rstrip().endswith("-"):
            nxt = lines[i + 1][0] if i + 1 < len(lines) else None
            if nxt is None or nxt == speaker:
                out.append(("warning", i, "the line ends on a hyphen but nobody follows to cut in; end it normally"))
    n = len(lines)
    if n >= 6 and emotional > n / 3:
        out.append(("warning", None, f"{emotional} of {n} lines carry an emotion; about one in five sounds natural, more sounds acted"))
    if laughs > max(2, n // 8):
        out.append(("warning", None, f"{laughs} [laughter] tags; two or three per minute at most"))
    if breaks > 1:
        out.append(("warning", None, f"{breaks} break tags; they are the least reliable markup, keep one and use turn_gap for pace"))
    return out


def fix_text(text):
    """The safe repairs: nothing here changes the words, only markup and punctuation the voice trips on."""
    held = []

    def hold(m):
        held.append(m.group(0))
        return f"\x00{len(held) - 1}\x00"

    text = BREAK.sub(hold, text)
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    text = re.sub(r"\s*[\"“”«»]\s*", " ", text)
    text = re.sub(r"\s*(?:…|\.{2,}|—|–|;)\s*", ", ", text)
    text = re.sub(r"\s*[()]\s*", ", ", text)
    text = re.sub(r"(?<=\w):(?=\s)", ",", text)

    def tag(m):
        inner = m.group(1).strip()
        parts = TAG_PARTS.fullmatch(inner)
        if not parts:
            return " "
        name, level = parts.group(1).lower(), parts.group(2)
        name = RENAMED.get(name, name)
        if name in BURSTS or name in RESET:
            return f"[{name}]"
        if name not in EMOTIONS:
            return " "
        if level and re.fullmatch(r"\d+(\.\d+)?|\.\d+", level):
            return f"[{name}:{min(float(EMOTIONS[name]), float(level)):g}]"
        return f"[{name}]"  # words and signs as levels end the session or lose the tag

    reactions = []
    text = REACTION.sub(lambda m: reactions.append(m.group(1)) or f"\x01{len(reactions) - 1}\x01", text)
    text = TAG.sub(tag, text)

    def reaction(m):
        inner = re.sub(r"[<>~\[\]*]", "", reactions[int(m.group(1))]).strip()
        ok = inner and inner.lower() not in BURSTS and len(inner.split()) <= 3
        return f"[[{inner}]]" if ok else ""

    text = re.sub(r"\s+(?=\x01)", "", text)  # a reaction touches its word
    text = re.sub(r"\x01(\d+)\x01", reaction, text)
    text = re.sub(r"^((?:\s|\[[^\[\]]*\](?!\]))*)\[\[[^\[\]]*\]\]", r"\1", text)  # none at the start of a line
    text = re.sub(r"(\]\])(?:\s*\[\[[^\[\]]*\]\])+", r"\1", text)  # one per word
    text = re.sub(r"\x00(\d+)\x00", lambda m: held[int(m.group(1))], text)
    if text.count("**") % 2:
        text = text.replace("**", "")
    text = re.sub(r"\s{2,}", " ", text)
    text = re.sub(r"\s+([,.!?])", r"\1", text)
    text = re.sub(r",(?:\s*,)+", ",", text)
    text = re.sub(r"([.!?]),", r"\1", text)
    text = re.sub(r"^(\s*(?:\[[^\[\]]*\]\s*)*)[,.]\s*", r"\1", text)
    text = re.sub(r"(?:\s+-+|-{2,}|-[.,!?]+)\s*$", "-", text) if re.search(r"\w(?:\s+-+|-{2,}|-[.,!?]+)\s*$", text) else text
    return text.strip()


def main(argv):
    if not argv or argv[0] in {"-h", "--help"}:
        print(__doc__)
        return 0
    path, fix = argv[0], "--fix" in argv
    with open(path, encoding="utf-8") as f:
        script = json.load(f)
    if fix:
        for ln in script["lines"] if isinstance(script, dict) else script:
            ln["text"] = fix_text(str(ln.get("text", "")))
        with open(path, "w", encoding="utf-8") as f:
            json.dump(script, f, ensure_ascii=False, indent=2)
            f.write("\n")
    issues = check_script(script)
    for level, i, msg in issues:
        print(f"{level.upper():7} {'script' if i is None else f'line {i + 1}':8} {msg}")
    errors = sum(level == "error" for level, _, _ in issues)
    print(f"{errors} error(s), {len(issues) - errors} warning(s)" if issues else "clean")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
