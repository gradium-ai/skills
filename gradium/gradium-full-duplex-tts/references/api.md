# Full-Duplex TTS: the API in one page

The public docs are the source of truth and change faster than this file:
https://docs.gradium.ai/guides/full-duplex-tts (guide), https://docs.gradium.ai/guides/conversation-tags
(tags), https://docs.gradium.ai/api-reference/endpoint/tts-websocket (reference). If the API answers
differently from what is written here, trust the API and the docs.

## Connection

- WebSocket `wss://api.gradium.ai/api/speech/tts`, header `x-api-key: <key>`. Keys come from
  https://studio.gradium.ai.
- It is the same endpoint as single-voice TTS. Full-Duplex adds `additional_voice_ids` in `setup` and
  `speaker_id` on every `text` message.
- One session is one conversation. The voices hear each other only inside a session, so never voice the
  speakers in separate sessions and splice them, and avoid stitching a conversation from several sessions
  when it fits in one.

## What you send

```json
{"type": "setup", "model_name": "full-duplex-tts",
 "voice_id": "4SZHfMpw-p46Ywgs", "additional_voice_ids": ["ShNU5dzYbQnT1B5z"],
 "output_format": "pcm",
 "json_config": {"separate_output_streams": true, "turn_gap": 4, "padding_bonus": -0.75},
 "log_level": "warning"}
{"type": "text", "text": "So this is our hello world.", "speaker_id": 0}
{"type": "text", "text": "[surprised] Wait, already?", "speaker_id": 1}
{"type": "end_of_stream"}
```

- Wait for `ready` before sending `text`.
- `voice_id` is speaker 0; `additional_voice_ids` are speakers 1 and 2. Two or three speakers.
- `speaker_id` is a JSON number on every `text` message. `"1"` in quotes is refused. A misspelled field
  (`speaker`) is ignored without an error and every line goes to speaker 0.
- A new turn starts when `speaker_id` changes. Messages in a row with the same id continue the turn, so a
  line can be streamed in pieces while an LLM writes it. End each piece on a whole word.
- Keep the socket open until the server sends its own `end_of_stream`.

### `json_config`

| Key | What it does |
| --- | --- |
| `separate_output_streams` | `true`: one audio stream per speaker, same length, sample-aligned (sum them for the mix). Without it: one mixed stream. Use `true` unless you only need to play the result. |
| `turn_gap` | How long a speaker may wait before starting, in steps of 80 ms, 0 to 250. Low values (0 to 4) give tight, lively hand-overs, sometimes a slight overlap; 12 to 20 a calmer exchange. Past about 20 the silences stop growing. |
| `padding_bonus` | Pauses inside a turn, -5 to 5, for all speakers at once. `-0.75` is close to real conversation; `-2` is brisk; positive values slow everything down quickly. |
| `cutoff_offset` | Where a cut-in starts after a line ending in `word-`, in 80 ms steps relative to the cut word. Default `-2` (two steps before it); `0` is on it. |
| `language`, `rewrite_rules` | A language code (`"fr"`, `"hi"`): expand digits, dates and symbols with that language's rules. |

The other `json_config` keys of single-voice TTS are accepted too. `only_audio` is not available with
several voices.

## What you receive

| Message | Content |
| --- | --- |
| `ready` | `sample_rate` (48000), `audio_stream_names`, `text_stream_names`. With two voices it can list a third stream: ignore `stream_id` values past your speakers. |
| `audio` | `audio` (base64; raw 16-bit mono PCM when `output_format` is `pcm`) and `stream_id`. Append in arrival order. |
| `text` | One spoken word: `text`, `start_s`, `stop_s`, `stream_id`. |
| `log` | With `log_level: "warning"`: tags that were skipped or clamped. Print these while developing. |
| `error` | `message` (first line is the reason). The session is over. |
| `end_of_stream` | Everything has been sent. |

About the `text` events:

- They echo the script's tokens: `[laughter]` and `**word**` arrive with their markup (emotion tags and
  breaks are not echoed), and a `[[reaction]]` arrives as one event on the listener's `stream_id`, even
  when it is two words. Strip markup before showing captions.
- **Timestamps never overlap.** Each word starts where the previous one stops, across speakers as well, so
  they give the order and approximate onset of words but cannot show a pause or an overlap. Measure overlap
  on the audio tracks (`overlap()` in `duplex.py`).
- A reaction that came out silent is still reported as a word.

## Errors

Refused input (fix the script; a retry fails the same way):

| Message or symptom | Cause |
| --- | --- |
| `place one [[backchannel]] immediately after a spoken word of the turn` | A `[[reaction]]` at the start of a line, or two on one word. A tag or `<` `>` `~` inside one is refused as well. |
| `[laughter] takes no scale, got [laughter:2]` | A strength on a sound tag |
| `invalid emotion scale in [sad:high], expected a number from 0 up` | A word as an emotion's strength. Only a number works: `[sad:0.5]`. `1` is the usual strength; a number above the emotion's highest level is brought down with a `log` warning. |
| `this model takes at most N additional voices` | Too many voices |
| Error about `speaker_id` | Out of range for the number of voices, or not a number |
| `Message validation error` | A malformed message |
| `turn_gap should be between 0 and 250` | Out of range |
| Close code 1003, "Unknown model" | The key has no access to `full-duplex-tts` |
| Close code 1008, HTTP 401 or 403 | Bad API key |
| Every line in the first voice, no error | The field is not named `speaker_id` |

Worth a retry after a few seconds:

| Message | Cause |
| --- | --- |
| `No worker currently available` | The service is busy |
| `Concurrency limit exceeded` | Your plan's sessions are all in use |
| The socket stays open but words stop arriving | A stalled worker. Treat "six or more words still owed and none for six seconds" as a stall, close and render again. For a long script, keep the audio up to the last fully voiced line and send the rest in a new session. |

`Session exceeded maximum duration`: the plan's session limit was reached. Keep what you received and send
the rest in a new session, breaking at a natural change of topic.

## Price and limits (at launch; check the docs)

Free until 31 December 2026, with two or three speakers.

| Plan | Longest session | Sessions at once |
| --- | --- | --- |
| Free | 3 minutes | 1 |
| XS | 10 minutes | 1 |
| S | 20 minutes | 2 |
| M | 30 minutes | 5 |
| L | 60 minutes | 10 |

Generation runs faster than real time (roughly two to four times), and first audio arrives in about a
second, so a live show can play audio as it streams.

## Voices

Any library, cloned or designed voice works. Pairs that work well as two hosts:

| Language | Speaker 0 | Speaker 1 | A third voice |
| --- | --- | --- | --- |
| English | Harper `4SZHfMpw-p46Ywgs` | Nolan `ShNU5dzYbQnT1B5z` | Elsie `7Qu2QSs0IjinH2yU` or Russell `_6Aslh2DxfmnRLmP` |
| French | Chloé `0U9m3ow6wR2h3Cqn` | Max `GOgGAHhzxy2f2knu` | |

For other languages pick voices of that language from the library (https://docs.gradium.ai/guides/voices/overview).
Clone a real person's voice only with their consent.

## Known limits of the model

- Less accurate than single-voice TTS on hard text: digits, codes, rare names, words with two readings.
- Output varies between runs. Render two takes for anything that will be published.
- One voice can come out quieter than the other; level the per-speaker tracks before mixing if so.
- It speaks a script. Something else (an LLM, a person, a game) has to write it.
