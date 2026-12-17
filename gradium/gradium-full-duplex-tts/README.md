# gradium-full-duplex-tts

An agent skill for [Gradium Full-Duplex TTS](https://docs.gradium.ai/guides/full-duplex-tts): point your
coding agent at this folder and ask it to "run the Full-Duplex TTS hello world" or "make a two-host podcast
from this article".

It works with any agent that reads the `SKILL.md` format.

| Agent | Put this folder at |
| --- | --- |
| Claude Code, for one project | `.claude/skills/gradium-full-duplex-tts/` |
| Claude Code, for all projects | `~/.claude/skills/gradium-full-duplex-tts/` |
| Codex, for one repository | `.agents/skills/gradium-full-duplex-tts/` |
| Codex, for all projects | `~/.codex/skills/gradium-full-duplex-tts/` |
| Any other agent | Anywhere; tell it to read `SKILL.md` first |

From a clone of [gradium-ai/skills](https://github.com/gradium-ai/skills):

```bash
cp -R gradium/gradium-full-duplex-tts ~/.claude/skills/
```

You need a Gradium API key in `GRADIUM_API_KEY` (create one in [Studio](https://studio.gradium.ai)) and
either [uv](https://docs.astral.sh/uv/) or Python 3.10+ with `pip install "websockets>=14"`.

Try it without an agent:

```bash
uv run scripts/duplex.py hello
```

## Prompts to start with

Run the hello world first, then make it yours:

```text
Use the gradium-full-duplex-tts skill. First run its hello world and tell me where the audio file is so I can listen. Then write a 45-second conversation between two hosts about [your topic], lint it, render two takes, and tell me which lines have a listener reaction or a cut-in.
```

If the skill is not installed, point the agent at the folder:

```text
Read SKILL.md in the gradium-full-duplex-tts folder and follow it. My key is in GRADIUM_API_KEY. Run the hello world, then make a two-host podcast from this article: [URL or file].
```

To build an app on it:

```text
Using the gradium-full-duplex-tts skill, build [a small web app / a CLI] that takes [input] and returns a two-voice conversation about it, with a caption for each word. Start from scripts/duplex.py and the content-to-podcast recipe, and pass every generated line through the linter before voicing.
```

Why they are worded this way:

- Asking where the audio file is makes the agent hand you the clip. A transcript cannot tell you how it sounds.
- Two takes, because the output differs from run to run.
- The linter is named because one malformed tag from a script-writing model ends the whole session.

## What is inside

| File | For |
| --- | --- |
| `SKILL.md` | What the agent reads first: the hello world, the ten writing rules, what to do when it fails |
| `scripts/duplex.py` | The client: lint, render with retries, per-speaker tracks, mix, line-aligned transcript |
| `scripts/lint.py` | Finds markup that would end the session or sound bad; `--fix` repairs what is safe |
| `scripts/hello.json` | The hello world script |
| `scripts/hello_world.mjs` | The same hello world in one Node file |
| `references/writing.md` | How to write lines the voices speak well, with the reasons |
| `references/api.md` | Messages, config keys, errors, limits, voices |
| `references/recipes.md` | Content to podcast, streaming from an LLM, captions and video |
