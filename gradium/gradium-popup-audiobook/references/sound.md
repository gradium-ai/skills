# Background sound

Optional. A book lists its clips once and each scene says where they go. `scripts/audiobook.py sounds` has the
[Codex CLI](https://developers.openai.com/codex) make them with OpenAI's Sound model, and `export` lays them under
the voices. The voices are never changed: `audio/SCENE/mix.flac` stays voices only.

You need Codex signed in to a paid ChatGPT plan. The clips count against that plan's limits. **Without Codex**, use recordings you
have the rights to: save one as `sounds/takes/NAME-1.wav`, list it as `"NAME": {"seconds": 12}` without a prompt, and go on with `export`.

```json
"sounds": {
  "fire": {"seconds": 100, "prompt": "A lively coal fire burning in the open grate of a small Victorian fireplace, recorded close up: ..."},
  "whistle": {"seconds": 12, "take": 3, "prompt": "A man whistles softly with his lips, one long low breathy note, ..."}
},
"scenes": [{
  "id": "lady", "lead": 2.0, "tail": 2.8,
  "sounds": [
    {"sound": "fire", "at": "start", "to": "storm", "until": 2, "level": -22, "fade": [1.5, 2.5], "pan": 0.3},
    {"sound": "whistle", "at": [21, 12], "shift": -0.2, "cut": [8.45, 10.15], "speed": 0.6, "level": -2, "muffle": 4000, "pan": 0.45}
  ]
}]
```

| | |
| --- | --- |
| `at` | when it starts: a cue's name, a line, `[line, word]`, `"start"` or `"end"` |
| `to` | makes it a bed that runs until then, repeating itself if it has to. Without `to` it plays once |
| `shift`, `until` | seconds added to `at` and to `to` |
| `level` | dB against speech. Beds -20 to -28, events 0 to -16. Every clip is first brought to the same loudness, so a quiet clip is no problem |
| `duck` | how many dB it sinks while someone speaks: 5 for beds, 0 for events |
| `cut` | the part of the clip to use, in seconds; `null` for its end |
| `fade` | seconds in and out |
| `pan` | -1 left to 1 right. Match the stage |
| `speed` | below 1 is slower and lower, which makes a thing sound bigger and heavier |
| `muffle` | in Hz: everything above fades, for a sound behind a wall or far away |
| `lead`, `tail` | on the scene: seconds of background before the first word and after the last |

## Choose what to hear

- **The text decides.** Use what the author wrote: the parish clock, the hiss like steam, the poker in the fireplace.
  Check the year. No engines in 1883.
- **One quiet bed per place**, so the ear knows where it is, and change it when the story moves.
- **Few events, each on its word.** Put a sound in the breath after the word that names it, not on top of it. If the
  picture moves too, hang both on the same cue.
- **Use silence.** Where the text says "I could not hear a sound", stop the bed.
- **Repeat a clue exactly.** The whistle in scene 1 and scene 3 is the same clip.
- Leave out what the actors already do: breaths, laughs, screams in dialogue.

## Write prompts that work

These come from the 28 clips in the example:

- Ask for a close, clear recording and make the distance here, with `level` and `muffle`. "Faint", "muffled" and
  "silence until" gave clips that were almost silent.
- Give single sounds 8 to 12 seconds and ask for the sound two or three times, with the times. Then `cut` the best one.
  Clips of 3 seconds came out empty.
- Say what it must not be: "no glass, no coins". A thrown poker came back as breaking glass until the prompt said so.
- When a sound comes back wrong, ask for a common sound that resembles it. "A man bends a steel rod" came back as rattling;
  "a rusty iron gate hinge under heavy load", slowed to 0.8, works as a poker bending.
- Pitch and weight are quicker to fix with `speed` than with a new prompt: the whistle went from 1,566 Hz to 940 Hz at 0.6.
- Listen to the end of long clips. The night wind started to sound like passing cars near the end, so the scenes stop at 72 seconds.
- A clip takes up to 180 seconds and nothing can be edited afterwards, only made again:
  `sounds BOOK --sound owl --takes 2`, then `"take": 2`.

## Check it

`sounds` prints where each clip is loud ("loud at 0.4 to 1.2, 5.0 to 5.6 s"), which is enough to choose a `cut` without hearing it.
`words BOOK --scene ID` gives the time of every word, so you can work out `shift`.

`export` prints how far the voices sit above the background and the three words that come closest, and warns about words
a sound covers. Aim for 15 dB or more in the middle and listen to any word under 6 dB.

Numbers do not tell you that a match sounds like a lock. You cannot hear that, so say so, and give the user the clips in `sounds/takes/`
with one question: what is this? Then have them listen to the finished scene.

Every clip carries an inaudible SynthID watermark, and OpenAI's
[system card](https://deploymentsafety.openai.com/sound) describes what the model refuses.
