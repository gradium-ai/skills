---
name: gradium-full-duplex-tts
description: Build with Gradium Full-Duplex TTS (model `full-duplex-tts`, formerly multi-stream or multi-speaker TTS), the WebSocket API that voices a script as a conversation between two or three AI voices that hear each other, with overlaps, listener reactions ("mhm", "oh wow"), interruptions, emotions and laughter. Use this skill whenever the user wants to try, test or build on that API, and for anything it is the right tool for, even when they do not name it, for example an AI podcast or two-host show from an article, PDF, repo or feed, a NotebookLM-style audio overview, multi-voice dialogue or commentary, AI characters or NPCs talking to each other, or a conversation that should not sound like spliced single-voice clips. Also use it to write or fix a script for these voices (tags, pacing, why a session failed, why it sounds robotic).
---

# Gradium Full-Duplex TTS

One WebSocket session generates two or three voices at the same time. Each voice hears the others, which
is why they can answer fast, react with "mhm" while the other keeps talking, and cut each other off. You
send a script line by line with a speaker number; you get audio (mixed, or one aligned track per speaker)
and every word with its time and speaker.

The API is small. The quality of the result is decided almost entirely by the script, so this skill is
mostly about writing one the voices speak well, and about not sending markup that ends the session.

## Hello world (do this first)

Needs `GRADIUM_API_KEY` in the environment (keys: https://studio.gradium.ai). Check that it is set by
name only; never print it or ask for it in chat.

```bash
uv run scripts/duplex.py hello
```

Without `uv`: `pip install "websockets>=14"` then `python scripts/duplex.py hello`. In a JavaScript
project: `npm install ws && node scripts/hello_world.mjs`.

It voices `scripts/hello.json`, an 18-second exchange that contains one of each thing single-voice TTS
cannot do, and writes `hello-out/`:

- `mix.wav`: the conversation. **Have the user listen to it**; you cannot judge audio by reading.
- `speaker_0.wav`, `speaker_1.wav`: one track per voice, same length, sample-aligned.
- `words.json`: every word with `start_s`, `speaker`, its script `line`, and `reaction: true` for a
  listener reaction.
- `transcript.txt`: one row per line. A reaction shows in (parentheses) inside the speaker's line, and
  `<- cuts in` marks a line that started before the previous one finished.

What to point out to the user in the output: the `(mhm)` said by the listener mid-sentence, the line that
cuts in, the laugh, and the printed "voices overlapping for N s". The result differs a little on every
run. If the overlap came out as a quick exchange instead, run it again.

Then make it theirs: copy `hello.json`, rewrite the lines on a subject the user cares about following the
rules below, and run `uv run scripts/duplex.py render their.json --takes 2`.

## The script format

```json
{
  "voices": ["4SZHfMpw-p46Ywgs", "ShNU5dzYbQnT1B5z"],
  "names": ["Harper", "Nolan"],
  "config": {"turn_gap": 4, "padding_bonus": -0.75},
  "lines": [
    {"speaker": 0, "text": "So this is the whole idea[[mhm]] two voices in one session."},
    {"speaker": 1, "text": "[surprised] Wait, that's it?"}
  ]
}
```

`voices[0]` is speaker 0. Two or three voices. `config` is passed to the API as `json_config`
(`references/api.md` explains each key; the values above are a good default for conversation).

## Writing lines: the rules that matter most

Read `references/writing.md` before writing more than a few lines; it has the reasons, the full tag list
and a before/after example. The short version:

1. **Short turns.** One to three sentences, under about 35 words, and switch speakers often. One voice
   going past ten seconds turns flat.
2. **Punctuation is only `.` `,` `?` `!`** No quote marks (the voice stops around them), colons,
   semicolons, brackets, dashes or ellipses.
3. **No written "um", "uh", "hmm" or stutters** in a speaker's own line. They come out as noises. This
   differs from the usual advice for TTS text.
4. **Numbers as a transcript would show them**: words below ten, digits from 10 (`12,000`, `$50`, `15%`).
   Avoid phone numbers and codes.
5. **Listener reactions** go in the speaker's line, touching the word where a phrase ends:
   `each other[[mhm]] which is`. One or two words (mhm, yeah, right, oh wow). Never `[[ha]]` or
   `[[haha]]`. About four or five a minute.
6. **Emotions sparingly**: a lowercase tag such as `[surprised]` on about one line in five, on words that
   carry the feeling. A tag ends when the next speaker starts.
7. **`[laughter]` is the only sound tag that works.** Put it at the start of a line, as a reaction.
8. **To cut in**, end a line on a whole word and a hyphen (`you just-`); the next speaker starts over it.
9. **`**word**`** stresses a word. Use it for contrast, a few times a minute.
10. **End plainly.** Punchline endings sound forced.

## Always lint before voicing

```bash
python scripts/lint.py script.json          # report
python scripts/lint.py script.json --fix    # also apply the safe repairs to the file
```

A few mistakes are refused by the API and end the whole session: a reaction at the start of a line, two
reactions on one word, a tag inside a reaction, a strength on a sound (`[laughter:2]`), a word as an emotion's strength (`[sad:high]`; only a number works, `[sad:0.5]`), a `speaker` out of range. The linter reports these as errors and everything
that merely sounds bad as warnings. `duplex.py` runs it too and refuses to send a script with errors. When
an LLM writes the script, pass every line through `lint.fix_text` before sending: writers produce
malformed markup often enough that an unchecked script will eventually kill a session.

## When something goes wrong

- **"No worker currently available" or a concurrency error**: the service is busy or the plan's sessions
  are in use. `duplex.py` waits and retries; run one session at a time.
- **The socket is open but nothing arrives**: a stalled worker. `duplex.py` detects it and renders again.
- **Every line in the same voice, no error**: the field must be named `speaker_id` and be a number.
- **A tag did nothing**: unknown or capitalised emotion names are skipped silently. The client sets
  `log_level: "warning"` and prints what the server skipped as `server: ...` lines.
- **A name or number is said wrong**: respell it the way it should sound, or stress the right word with
  `**`; then check by transcribing the track, not by rereading the script.
- **It sounds like two people reading**: turns are too long, there are no reactions, or every line has an
  emotion. Reread the ten rules.
- Other errors and limits: `references/api.md`.

## Building something on it

- `scripts/duplex.py` is importable: `await duplex.render(voices, lines, config)` returns the tracks and
  words. `lines` can be an async iterator, so a script can be streamed in while an LLM is still writing
  it. `duplex.save()` writes the files.
- `references/recipes.md`: content to podcast (with a writer prompt), live streaming from an LLM, captions
  and per-character video, three speakers.
- `references/api.md`: every message and config key, errors, limits, voices.
- Public docs, the source of truth when they disagree with this skill:
  https://docs.gradium.ai/guides/full-duplex-tts

Three habits that hold for every project: voice a conversation in one session (voices only hear each
other inside one, and stitched segments sound fake); render two takes for anything that will be published;
and have a person listen before it ships.

Use voices from the library or the user's own. Do not clone a real person's voice, or script invented
quotes for a real person, without their consent.
