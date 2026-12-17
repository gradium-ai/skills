# /// script
# requires-python = ">=3.10"
# dependencies = ["websockets>=14"]
# ///
"""Voice a script with Gradium Full-Duplex TTS: two or three voices in one session, who hear each other.

    uv run duplex.py hello                       # the bundled hello world -> ./hello-out/
    uv run duplex.py render script.json --out out/ [--takes 2]

(Without uv: pip install "websockets>=14", then python duplex.py ...)

Needs GRADIUM_API_KEY in the environment. Optional: GRADIUM_TTS_URL, GRADIUM_TTS_MODEL.

Writes, per take: mix.wav, speaker_<n>.wav (same length, sample-aligned), words.json (every word with its
time and speaker) and transcript.txt. Prints the transcript and how much the voices overlapped.

Importable: `await render(voices, lines, config)` where `lines` is a list or an async iterator of
(speaker, text), so a script can be streamed in while an LLM is still writing it.
"""

import array
import asyncio
import base64
import json
import os
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import lint  # noqa: E402

URL = os.environ.get("GRADIUM_TTS_URL", "wss://api.gradium.ai/api/speech/tts")
MODEL = os.environ.get("GRADIUM_TTS_MODEL", "full-duplex-tts")
ATTEMPTS = 4
READY_S = 30  # no answer to setup
QUIET_S = 20  # no message at all mid-render
STALL_S = 6  # words still owed and none heard: the worker has stalled (healthy gaps peak near 3.5 s)
STALL_WORDS = 6
BUSY = ("no worker", "capacity", "busy", "overloaded", "try again", "concurrency", "too many")


def events(text):
    """(own, reactions): the word events a line comes back as. The speaker's stream echoes the line's tokens
    ([laughter] included; emotion tags and breaks are not echoed); each [[reaction]] is one event on the
    listener's stream, however many words it has."""
    own = lint.BREAK.sub(" ", lint.REACTION.sub(" ", text))
    own = lint.TAG.sub(lambda m: m.group(0) if m.group(1) in lint.BURSTS else " ", own).split()
    return own, lint.REACTION.findall(text)


class Retry(Exception):
    """The session failed for a reason that a new session may not hit: busy workers, a stall."""


class Refused(Exception):
    """The API refused the input or the key. Retrying the same thing will fail the same way."""


async def _aiter(lines):
    if hasattr(lines, "__aiter__"):
        async for item in lines:
            yield item
    else:
        for item in lines:
            yield item


async def _session(voices, lines, config, on_word):
    import websockets

    key = os.environ.get("GRADIUM_API_KEY", "").strip()
    if not key:
        raise Refused("GRADIUM_API_KEY is not set")
    n = len(voices)
    setup = {
        "type": "setup",
        "model_name": MODEL,
        "voice_id": voices[0],
        "additional_voice_ids": list(voices[1:]),
        "output_format": "pcm",
        "json_config": {"separate_output_streams": True, **config},
        "log_level": "warning",  # the server then says which tags it skipped or clamped
    }
    tracks = [bytearray() for _ in range(n)]
    words, logs = [], []
    state = {"owed": 0, "sent_all": False, "last": time.monotonic(), "rate": 48000}

    async def send_lines(ws):
        async for speaker, text in _aiter(lines):
            await ws.send(json.dumps({"type": "text", "text": text, "speaker_id": int(speaker)}))
            state["owed"] += sum(map(len, events(text)))
            state["last"] = time.monotonic()
        await ws.send(json.dumps({"type": "end_of_stream"}))
        state["sent_all"] = True

    try:
        async with websockets.connect(URL, additional_headers={"x-api-key": key}, max_size=None) as ws:
            await ws.send(json.dumps(setup))
            sender, wait = None, READY_S
            try:
                while True:
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=min(wait, 1.0))
                    except asyncio.TimeoutError:
                        quiet = time.monotonic() - state["last"]
                        if sender is None and quiet > READY_S:
                            raise Retry("no answer from the server")
                        if state["sent_all"] and state["owed"] - len(words) >= STALL_WORDS and quiet > STALL_S:
                            raise Retry(f"the voices stalled after {len(words)} of {state['owed']} words")
                        if sender is not None and quiet > QUIET_S and state["sent_all"]:
                            raise Retry("the render went quiet")
                        if sender is not None and sender.done() and sender.exception():
                            raise sender.exception()
                        continue
                    msg = json.loads(raw)
                    kind = msg.get("type")
                    state["last"] = time.monotonic()
                    if kind == "ready":
                        state["rate"] = int(msg.get("sample_rate") or 48000)
                        sender = asyncio.create_task(send_lines(ws))  # text goes only after ready
                    elif kind == "audio":
                        s = int(msg.get("stream_id", 0))
                        if s < n:  # with two voices the server can open a silent third stream: ignore it
                            tracks[s] += base64.b64decode(msg["audio"])
                    elif kind == "text":
                        s = int(msg.get("stream_id", 0))
                        if s < n and str(msg.get("text", "")).strip():
                            word = {"text": msg["text"].strip(), "start_s": msg.get("start_s") or 0.0,
                                    "stop_s": msg.get("stop_s") or 0.0, "speaker": s}
                            words.append(word)
                            if on_word:
                                on_word(word)
                    elif kind == "log":
                        logs.append(str(msg.get("message", "")).split("\n", 1)[0].split(", available", 1)[0])
                    elif kind == "error":
                        message = str(msg.get("message", "")).split("\n", 1)[0]  # a support footer follows
                        if any(b in message.lower() for b in BUSY):
                            raise Retry(message)
                        raise Refused(message)
                    elif kind == "end_of_stream":
                        break
            finally:
                if sender is not None and not sender.done():
                    sender.cancel()
    except (Retry, Refused):
        raise
    except Exception as err:  # refused handshake, dropped socket
        text = str(err)
        if "401" in text or "403" in text or "1008" in text:
            raise Refused("Gradium rejected the API key") from None
        if "1003" in text or "unknown model" in text.lower():
            raise Refused(f"this key has no access to the model {MODEL!r}") from None
        raise Retry(text or type(err).__name__) from None
    length = max(len(t) for t in tracks)
    tracks = [bytes(t) + bytes(length - len(t)) for t in tracks]  # same length, so their sum is the mix
    return {"tracks": tracks, "words": words, "logs": logs, "sample_rate": state["rate"]}


async def render(voices, lines, config=None, on_word=None, fix=True):
    """One conversation in one session (the voices only hear each other inside a session).

    voices: two or three voice ids; index = speaker number.
    lines: list or async iterator of (speaker, text). A list is linted first and retried on a busy server;
           a live iterator cannot be replayed, so it gets one attempt.
    config: json_config extras, e.g. {"turn_gap": 4, "padding_bonus": -0.75}.
    Returns {"tracks": [pcm16 bytes per speaker], "words": [...], "logs": [...], "sample_rate": int}.
    """
    config = dict(config or {})
    replayable = not hasattr(lines, "__aiter__")
    if replayable:
        lines = [(s, lint.fix_text(t) if fix else t) for s, t in lines]
        issues = lint.check_script({"voices": voices, "lines": [{"speaker": s, "text": t} for s, t in lines]})
        errors = [f"line {i + 1}: {m}" if i is not None else m for level, i, m in issues if level == "error"]
        if errors:
            raise Refused("the script would end the session:\n  " + "\n  ".join(errors))
    elif fix:
        source = lines

        async def cleaned():
            async for s, t in source:
                yield s, lint.fix_text(t)

        lines = cleaned()
    last = ""
    for attempt in range(1, (ATTEMPTS if replayable else 1) + 1):
        try:
            return await _session(voices, lines, config, on_word)
        except Retry as err:
            last = str(err)
            print(f"  attempt {attempt} failed ({last})", file=sys.stderr)
            if attempt < ATTEMPTS and replayable:
                await asyncio.sleep(2 * attempt)
    raise RuntimeError(f"the render did not finish: {last}")


# --- output -------------------------------------------------------------------------------------------------

def mix(tracks):
    """The conversation: the sample-aligned tracks summed and clipped."""
    out = array.array("h", tracks[0])
    for t in tracks[1:]:
        other = array.array("h", t)
        out = array.array("h", (max(-32768, min(32767, a + b)) for a, b in zip(out, other)))
    return out.tobytes()


def overlap(tracks, rate, frame_s=0.02, floor=350):
    """(seconds two voices sound at once, seconds anyone speaks), measured on the audio. Word timestamps
    cannot show this: they never overlap, each word starts where the previous one stops, across speakers too."""
    step = int(rate * frame_s)
    active = []
    for t in tracks:
        a = array.array("h", t)
        active.append([sum(map(abs, a[i:i + step])) / step > floor for i in range(0, len(a) - step, step)])
    frames = list(zip(*active))
    return sum(sum(f) >= 2 for f in frames) * frame_s, sum(any(f) for f in frames) * frame_s


def listeners(lines, n):
    """Who says each line's [[reaction]]: the last other speaker before it; on the first turn, the next speaker."""
    out, seen = [], []
    for speaker, _ in lines:
        out.append(next((x for x in reversed(seen) if x != speaker), (speaker + 1) % n))
        seen.append(speaker)
    return out


def align(words, lines, n):
    """Tag every word with the script line it belongs to ("line") and mark reactions ("reaction": True).
    Each stream returns its words in script order, so counting is enough. Returns False, and tags nothing,
    if the server split the words differently from us (it can, around numbers)."""
    queues = [[w for w in words if w["speaker"] == s] for s in range(n)]
    pos, plan = [0] * n, []
    for i, ((speaker, text), who) in enumerate(zip(lines, listeners(lines, n))):
        own, react = events(text)
        for s, k, flag in ((speaker, len(own), False), (who, len(react), True)):
            plan.append((s, pos[s], k, i, flag))
            pos[s] += k
    if pos != [len(q) for q in queues]:
        return False
    for s, start, k, i, flag in plan:
        for w in queues[s][start:start + k]:
            w["line"] = i
            if flag:
                w["reaction"] = True
    return True


def transcript(words, names, lines=None):
    """One row per line with its start time; the listener's reactions sit in (parentheses) where they landed."""
    if lines and align(words, lines, len(names)):
        rows, prev_last = [], None
        for i, (speaker, _) in enumerate(lines):
            mine = sorted((w for w in words if w.get("line") == i), key=lambda w: w["start_s"])
            own = [w for w in mine if not w.get("reaction")]
            if not own:
                continue
            said = " ".join(f"({w['text']})" if w.get("reaction") else w["text"].replace("**", "") for w in mine)
            early = prev_last is not None and own[0]["start_s"] < prev_last
            rows.append(f"{own[0]['start_s']:6.2f}s  {names[speaker]:<8} {said}{'   <- cuts in' if early else ''}")
            prev_last = own[-1]["start_s"]
        return "\n".join(rows)
    rows, cur = [], None  # no script to align to: runs of words in the order they were spoken
    for w in sorted(words, key=lambda w: w["start_s"]):
        if not cur or w["speaker"] != cur[0]:
            cur = (w["speaker"], w["start_s"], [])
            rows.append(cur)
        cur[2].append(w["text"])
    return "\n".join(f"{at:6.2f}s  {names[s]:<8} {' '.join(text)}" for s, at, text in rows)


def save(result, names, out, lines=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rate = result["sample_rate"]

    def wav(path, pcm):
        with wave.open(str(path), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(rate)
            f.writeframes(pcm)

    for i, t in enumerate(result["tracks"]):
        wav(out / f"speaker_{i}.wav", t)
    wav(out / "mix.wav", mix(result["tracks"]))
    text = transcript(result["words"], names, lines)  # also tags each word with its line
    (out / "words.json").write_text(json.dumps(result["words"], ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "transcript.txt").write_text(text + "\n", encoding="utf-8")
    both, any_ = overlap(result["tracks"], rate)
    seconds = len(result["tracks"][0]) / 2 / rate
    print(text)
    print(f"\n{seconds:.1f} s of audio, {len(result['words'])} words, voices overlapping for {both:.1f} s -> {out}/mix.wav")
    for line in dict.fromkeys(result["logs"]):
        print(f"server: {line}")
    return {"seconds": seconds, "overlap_s": both}


async def main(argv):
    if not argv or argv[0] in {"-h", "--help"} or argv[0] not in {"hello", "render"}:
        print(__doc__)
        return 0
    here = Path(__file__).parent
    path = here / "hello.json" if argv[0] == "hello" else Path(argv[1])
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else Path("hello-out" if argv[0] == "hello" else path.stem + "-out")
    takes = int(argv[argv.index("--takes") + 1]) if "--takes" in argv else 1
    script = json.loads(path.read_text(encoding="utf-8"))
    voices = script["voices"]
    names = script.get("names") or [f"speaker {i}" for i in range(len(voices))]
    lines = [(ln.get("speaker", ln.get("speaker_id")), ln["text"]) for ln in script["lines"]]
    for level, i, msg in lint.check_script(script):
        print(f"{level}: {'script' if i is None else f'line {i + 1}'}: {msg}", file=sys.stderr)
    try:
        for k in range(1, takes + 1):
            result = await render(voices, lines, script.get("config"))
            save(result, names, out / f"take{k}" if takes > 1 else out, lines)
    except (Refused, RuntimeError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    if takes > 1:
        print(f"\n{takes} takes written. The output differs from run to run: listen and keep the one you prefer.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
