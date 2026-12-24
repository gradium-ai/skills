# gradium-popup-audiobook

An agent skill that turns a book, story or PDF into a pop-up audiobook: a voice for every character with
[Gradium Full-Duplex TTS](https://docs.gradium.ai/guides/full-duplex-tts), emotion tags, background sound, and paper characters who
perform the scenes in a 3D pop-up book. You get an `.m4b`, a web player and an `.mp4`.

Point your coding agent at this folder and ask it to "turn story.pdf into a pop-up audiobook". It works with any agent that reads the
`SKILL.md` format.

| Agent | Put this folder at |
| --- | --- |
| Claude Code, for one project | `.claude/skills/gradium-popup-audiobook/` |
| Claude Code, for all projects | `~/.claude/skills/gradium-popup-audiobook/` |
| Codex, for one repository | `.agents/skills/gradium-popup-audiobook/` |
| Codex, for all projects | `~/.codex/skills/gradium-popup-audiobook/` |
| Any other agent | Anywhere; tell it to read `SKILL.md` first |

From a clone of [gradium-ai/skills](https://github.com/gradium-ai/skills):

```bash
cp -R gradium/gradium-popup-audiobook ~/.claude/skills/
```

You need a Gradium API key in `GRADIUM_API_KEY` (create one in [Studio](https://studio.gradium.ai)), [uv](https://docs.astral.sh/uv/) and
ffmpeg. Google Chrome draws the pictures and the video. Generated background sound needs the
[Codex CLI](https://developers.openai.com/codex) on a paid ChatGPT plan; without it, use your own recordings or voices only.

## Without an agent

The example is *The Speckled Band* by Arthur Conan Doyle: three scenes, four voices, three sets. Its 28 background clips are not included, so
make them first, or delete the `sounds` lists from `book.json` to hear the voices alone.

```bash
uv run scripts/audiobook.py check examples/speckled-band/book.json
uv run scripts/audiobook.py voice examples/speckled-band/book.json
uv run scripts/audiobook.py sounds examples/speckled-band/book.json
uv run scripts/audiobook.py export examples/speckled-band/book.json
uv run scripts/audiobook.py serve examples/speckled-band/out/player
```

[references/acting.md](references/acting.md) is worth reading on its own if you write scripts for these voices: every emotion tag, how far it goes,
where to put it, and what to change when a line comes out wrong.

## Licenses

Code: MIT. [Three.js](player/vendor/three-LICENSE.txt) is MIT and [IBM Plex](player/fonts/OFL.txt) is under the SIL Open Font License. The story is
in the public domain (text from Wikisource).

Use books that are in the public domain, that you wrote, or that you have a license for.
