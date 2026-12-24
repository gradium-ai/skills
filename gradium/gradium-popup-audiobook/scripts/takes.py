"""A scene is recorded in parts, each part in a few takes. Here: where to cut, what makes a take good, and
how the kept takes become one scene again.

Why parts: a session that runs past about 80 seconds starts to slip in rhythm, and long ones drift in voice.
Short sessions stay fresh, and a bad line costs one part, not the scene."""

import hashlib
import json
import re

import duplex
import lint
import numpy as np
import sound

PART_WORDS = 165  # about a minute
LEAD_S, TAIL_S, FADE_S = 0.05, 0.08, 0.012  # kept around the speech of a part, and the fade on its edges
LONG_GAP_S = 2.0  # nobody speaks for this long, and the script did not ask for it
QUIET = 0.01  # RMS under this is silence on a raw track
# Only these can be told from the sound. Against the same voice's untagged lines, a whisper is 3 dB softer, and a
# shout is 2 dB louder or a fifth higher.
WHISPER, SHOUTS, WHISPER_DB, SHOUT_DB, SHOUT_PITCH = "whispering", {"shouting", "screaming"}, -3.0, 2.0, 1.2


# --- before the render --------------------------------------------------------------------------------------

def feelings(text):
    """[(emotion, first word, past the last word)] for a line, counted in the words the API sends back."""
    marks, at = [], 0
    for piece in re.split(r"(\[\[[^\[\]]*\]\]|\[[^\[\]]*\])", text):
        tag = re.fullmatch(r"\[([a-z_]+)(?::([0-9.]+))?\]", piece)
        if tag and tag.group(1) in lint.EMOTIONS | dict.fromkeys(lint.RESET):
            off = tag.group(1) in lint.RESET or tag.group(2) and float(tag.group(2)) == 0
            marks.append(("" if off else tag.group(1), at))
        else:
            at += len(duplex.events(piece)[0])
    spans = [("", 0), *marks]
    ends = [m[1] for m in spans[1:]] + [at]
    return [(name, a, b) for (name, a), b in zip(spans, ends) if b > a or name]


def scoped(lines):
    """An emotion stops when someone else speaks, but runs on into the same speaker's next line. Stop it there."""
    out = []
    for i, (speaker, text) in enumerate(lines):
        before = feelings(lines[i - 1][1]) if i and lines[i - 1][0] == speaker else []
        if before and before[-1][0] and feelings(text)[0][0] == "" and not re.match(r"\s*\[(none|neutral)\]", text):
            text = f"[none] {text}"
        out.append((speaker, text))
    return out


def cut(lines, voices, pauses=(), narrators=(), limit=PART_WORDS):
    """[(first line, past the last line)] of each session. `pauses` are lines that must open a part.
    Cuts fall where a listener expects a beat (around the narrator) and not before a line that opens with an
    emotion, never inside an interruption, and never where they would change who says a [[reaction]]."""
    count = [len(lint.spoken(text)) for _, text in lines]
    who = duplex.listeners(lines, voices)

    def price(a, b):
        words = sum(count[a:b])
        if words > limit and b - a > 1 or any(a < p < b for p in pauses):
            return None
        near = duplex.listeners(lines[a:b], voices)
        if any(lint.REACTION.search(lines[i][1]) and near[i - a] != who[i] for i in range(a, b)):
            return None
        beat = 0
        if a:
            if lines[a - 1][1].rstrip().endswith("-"):
                return None
            if a not in pauses and not {lines[a - 1][0], lines[a][0]} & set(narrators):
                beat = 0.8 if lines[a - 1][0] == lines[a][0] else 0.3
            if feelings(lines[a][1])[0][0]:
                beat += 1.5  # a session needs a line to warm up: a shout in its first one comes out tame
        return 1 + beat + 0.5 * max(0, 1 - words / limit) ** 2

    best = [(0.0, None)] + [None] * len(lines)
    for b in range(1, len(lines) + 1):
        for a in range(b):
            cost = best[a] and price(a, b)
            if cost and (best[b] is None or best[a][0] + cost < best[b][0]):
                best[b] = (best[a][0] + cost, a)
    if best[-1] is None:
        if limit > 40 * PART_WORDS:
            raise ValueError("a pause cannot fall inside an interruption, or where it changes who says a [[reaction]]")
        return cut(lines, voices, pauses, narrators, limit * 1.3)
    parts, b = [], len(lines)
    while b:
        parts.append((best[b][1], b))
        b = best[b][1]
    return parts[::-1]


def fingerprint(voices, lines, config):
    """The same words, voices and settings give the same name, so an edit only re-records the part it touches."""
    return hashlib.sha1(json.dumps([voices, lines, config or {}], ensure_ascii=False).encode()).hexdigest()[:10]


# --- after the render ---------------------------------------------------------------------------------------

def loudness(x, rate, start, stop):
    rms = sound.frames_rms(x[max(0, int(start * rate)):int(stop * rate)], rate)
    rms = rms[rms > QUIET]
    return round(float(20 * np.log10(np.sqrt((rms**2).mean()))), 1) if len(rms) >= 5 else None


def silent_reactions(words, tracks, rate):
    """The API reports every [[reaction]] as spoken, also the ones that came out silent. Listen for them."""
    out = []
    for w in words:
        if not w.get("reaction"):
            continue
        ends = [o["start_s"] for o in words if o.get("line") == w["line"] and not o.get("reaction")]
        stop = max(w["start_s"] + 0.8, min(w["start_s"] + 2.2, max(ends, default=0)))
        rms = sound.frames_rms(tracks[w["speaker"]][max(0, int((w["start_s"] - 0.1) * rate)):int(stop * rate)], rate)
        if (rms > QUIET).sum() < 5:
            out.append(w)
    return out


def longest_gap(tracks, rate):
    """(seconds, where) of the longest silence between the first and the last sound."""
    loud = np.flatnonzero(np.max([sound.frames_rms(x, rate) for x in tracks], axis=0) > QUIET)
    if len(loud) < 2:
        return 0.0, 0.0
    gaps = np.diff(loud)
    k = int(gaps.argmax())
    return round(float(gaps[k] - 1) / sound.FPS, 2), round(float(loud[k] + 1) / sound.FPS, 2)


def overlap(tracks, rate):
    return round(float((np.sum([sound.frames_rms(x, rate) > QUIET for x in tracks], axis=0) >= 2).sum()) / sound.FPS, 1)


def line_starts(words, tracks, rate):
    """Word times touch each other, so a line's first word can be stamped inside the pause before it. Move it to
    where the voice really starts, and not onto a reaction the same voice gave just before."""
    first, last = {}, {}
    for w in words:
        if "line" in w and not w.get("reaction"):
            first.setdefault(w["line"], w)
            last[w["line"]] = w["start_s"]
    for i, w in first.items():
        reacted = any(o.get("reaction") and o.get("line") == i - 1 and o["speaker"] == w["speaker"] for o in words)
        start = max(w["start_s"], last.get(i - 1, 0) - 0.5) if reacted else w["start_s"]
        w["start_s"] = sound.snap(start, tracks[w["speaker"]], rate)
        w["stop_s"] = max(w["stop_s"], round(w["start_s"] + 0.12, 2))


UNWRITTEN = {"mhm", "hmm", "hm", "mm", "mm hmm", "ha", "aha", "ah", "oh"}


def spoken_by(voice, words):
    """What a transcript of this voice should say. "mhm" and the like are heard, but never written down."""
    return " ".join(w["text"] for w in words if w["speaker"] == voice and not w["text"].startswith("[")
                    and not (w.get("reaction") and w["text"].lower().strip(" ,.!?") in UNWRITTEN))


def only_speech(x, rate, pad=0.25):
    """A voice's track without its long silences: quicker to transcribe, and nothing for it to imagine words in."""
    loud = sound.frames_rms(x, rate) > QUIET
    keep = np.convolve(loud, np.ones(int(2 * pad * sound.FPS) + 1), "same") > 0
    return x[: len(keep) * (rate // sound.FPS)][np.repeat(keep, rate // sound.FPS)]


def spans(words, tracks, rate, lines):
    """How each voice sounds, one row per stretch of one emotion: [voice, line, emotion or "", dB, Hz]."""
    out = []
    for i, (speaker, text) in enumerate(lines):
        own = [w for w in words if w.get("line") == i and not w.get("reaction")]
        for name, a, b in feelings(text):
            if own[a:b]:
                start, stop = own[a]["start_s"], own[b - 1]["stop_s"]
                db = loudness(tracks[speaker], rate, start, stop)
                if db is not None:
                    out.append([speaker, i, name, db, sound.pitch(tracks[speaker][int(start * rate):int(stop * rate)], rate)])
    return out


def normals(takes):
    """Each voice's usual (dB, Hz): the middle of its untagged stretches over every take of the scene."""
    heard = {}
    for t in takes:
        for speaker, _, name, db, hz in t["sound"]:
            if not name and hz:
                heard.setdefault(speaker, []).append((db, hz))
    return {s: tuple(np.median(v, axis=0)) for s, v in heard.items()}


def missed(take, normal):
    """[(line, emotion)] of the whispers and shouts that did not come out as one."""
    out = []
    for speaker, line, name, db, hz in take["sound"]:
        if speaker not in normal:
            continue
        louder, higher = db - normal[speaker][0], hz / normal[speaker][1]
        if name == WHISPER and louder > WHISPER_DB or name in SHOUTS and louder < SHOUT_DB and higher < SHOUT_PITCH:
            out.append((line, name))
    return out


def force(take, normal):
    """How strongly the rage and the whispers are played, where the sound can tell: softer is more for a whisper,
    louder and higher is more for the rest."""
    out = 0.0
    for speaker, _, name, db, hz in take["sound"]:
        if speaker in normal and (name == WHISPER or name in SHOUTS | {"angry", "frustrated"}):
            louder, higher = db - normal[speaker][0], 10 * (hz / normal[speaker][1] - 1)
            out += -louder if name == WHISPER else louder + higher
    return round(out)


def rank(take, normal):
    """Lower is better. Faults first, then words, then the strongest acting, then the liveliest exchange."""
    faults = (not take["matched"]) * 10 + (take["gap"][0] > LONG_GAP_S) * 2 + (take["clipped"] > 20) * 2
    faults += sum(e > 0.15 for e in take["errors"].values()) * 2 + len(take["silent"]) + len(missed(take, normal))
    words = sum(take["wrong"].values())
    return faults, words, take["gap"][0] > 1.2, -force(take, normal), -take["overlap"]


# --- one scene again ----------------------------------------------------------------------------------------

def hand_over(takes):
    """The usual silence between two speakers in these takes, so a join sounds like every other change of voice."""
    gaps = [g for t in takes for g in t["handovers"] if g > 0]
    return float(np.clip(np.median(gaps), 0.2, 0.7)) if gaps else 0.35


def handovers(words, tracks, rate, lines):
    out = []
    for i in range(1, len(lines)):
        a = [w for w in words if w.get("line") == i - 1 and not w.get("reaction")]
        b = [w for w in words if w.get("line") == i and not w.get("reaction")]
        if a and b:
            tail = sound.frames_rms(tracks[lines[i - 1][0]][int(a[-1]["start_s"] * rate):int((a[-1]["start_s"] + 2) * rate)], rate)
            quiet = np.flatnonzero(tail < QUIET)
            quiet = quiet[quiet > 5]
            if len(quiet):
                out.append(round(b[0]["start_s"] - a[-1]["start_s"] - float(quiet[0]) / sound.FPS, 2))
    return out


def join(pieces, rate, gaps):
    """pieces: [(tracks, words)], each trimmed to its speech. gaps: seconds of silence before each piece but the first."""
    voices = len(pieces[0][0])
    out, words, at = [[] for _ in range(voices)], [], 0
    fade = np.linspace(0, 1, int(FADE_S * rate), dtype=np.float32)
    for k, (tracks, said) in enumerate(pieces):
        loud = np.flatnonzero(np.max([sound.frames_rms(x, rate) for x in tracks], axis=0) > QUIET)
        step = rate // sound.FPS
        a = max(0, int(loud[0] * step - LEAD_S * rate))
        b = min(len(tracks[0]), int((loud[-1] + 1) * step + TAIL_S * rate))
        silence = int(max(0, (gaps[k - 1] if k else 0.2) - LEAD_S - (TAIL_S if k else 0)) * rate)
        for v, x in enumerate(tracks):
            x = x[a:b].copy()
            x[: len(fade)] *= fade
            x[-len(fade):] *= fade[::-1]
            out[v] += [np.zeros(silence, np.float32), x]
        move = (at + silence - a) / rate
        words += [{**w, "start_s": max(0.0, w["start_s"] + move), "stop_s": max(0.0, w["stop_s"] + move)} for w in said]
        at += silence + b - a
    return [np.concatenate([*x, np.zeros(int(0.45 * rate), np.float32)]) for x in out], words
