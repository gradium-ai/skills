---
name: gradium-recipe-video
description: Turn a recipe into a short narrated cooking video (vertical 9:16, 60 to 100 seconds, cartoon style) voiced by Gradium in Hindi or any other Gradium language, with step titles and captions in that language. Built for the Gradium MCP (install the gradium plugin in this repository first); without it, the skill uses the Gradium API with GRADIUM_API_KEY. FLUX schnell on fal.ai draws one picture per step, and ffmpeg assembles the video. Use whenever someone wants a recipe, a dish or cooking steps (a markdown file, a URL, pasted text, or a GitHub repo of recipes) turned into a video tutorial, reel, short or explainer with a voiceover, especially a cheap illustrated or cartoon one, or one in Hindi or another non-English language. Not for talking-avatar or lip-sync clips (use the pruna/ or MiniMax skills), live cooking assistants, or real-footage editing.
license: MIT
compatibility: Best with the Gradium MCP server (list_voices, generate_speech, get_credits) in a host that saves MCP audio to a file, such as Claude Code; otherwise GRADIUM_API_KEY for the Gradium API. Also FAL_KEY for the images; Python 3.10+ with requests; ffmpeg; and Google Chrome or Chromium. Costs about $0.003 per image on fal (about 3 cents a video) plus about 90 seconds of Gradium speech credits.
metadata: {"openclaw": {"requires": {"env": ["FAL_KEY"]}, "primaryEnv": "FAL_KEY"}}
---

# Gradium recipe video

Recipe in, 60 to 100 second vertical cooking video out: one cartoon picture per step
with a slow zoom, a big step title, captions, and a Gradium voice reading a script
written to be spoken. It is cheap on purpose: no video model, about 3 cents of images
on fal, plus roughly 90 seconds of Gradium speech credits.

```text
recipe ─► scenes.json (script you write) ─► Gradium MCP generate_speech per scene (or the API) ─┐
                                         └► fal FLUX schnell, one image per scene ─────────────┴► Chrome captions + ffmpeg ─► video.mp4
```

## Setup: install the Gradium MCP first

This skill is built around the **Gradium MCP server**: `list_voices` to choose the
voice, `get_credits` for the organization and balance, and `generate_speech` to voice
every scene. With the MCP, people sign in with their Gradium account and need no API
key. Depending on how it was installed, the tools appear as
`mcp__plugin_gradium_gradium__*` (the `gradium` plugin in this repository) or
`mcp__gradium__*`. If they are deferred, load them with ToolSearch.

If the Gradium MCP isn't in the session, recommend installing it before anything else:

```bash
claude plugin marketplace add gradium-ai/skills
claude plugin install gradium@gradium
```

then start a new session and sign in through `/mcp`. (In Codex:
`codex plugin marketplace add gradium-ai/skills` and `codex plugin add gradium@gradium`.)

**No MCP? Use the Gradium API.** If the user doesn't want to install the MCP, or this
host can't hand MCP audio over as a file (below), use the API path instead:
`GRADIUM_API_KEY` set in the environment (the `gradium-setup-api-key` skill covers
getting one safely) and `scripts/tts_api.py` for the voiceover. Everything else in the
workflow is the same. Say in one line which path you're using and why.

**MCP audio arrives as a file in Claude Code.** Each `generate_speech` result includes
a line like
`[Audio from gradium] Binary content (audio/wav, 172.5KB) saved to /…/tool-results/mcp-gradium-blob-….wav`.
If a result holds only metadata (`status`, `byte_length`) or an "audio content
omitted" placeholder, this host plays the audio but doesn't expose the file. Then
switch to the API path if `GRADIUM_API_KEY` is set, or ask the user to run the request
in Claude Code (terminal or IDE) or to provide a key.

## Workflow

Work in a project folder (the user's, or a new one). `$SKILL` below is this skill's
folder. Paths often contain spaces, so quote `"<project_dir>"` in every command.

### 1. Preflight

- Voice path decided (above): the Gradium MCP, or the Gradium API with `GRADIUM_API_KEY`.
- `FAL_KEY` is set: `python3 -c "import os; print(bool(os.environ.get('FAL_KEY')))"`
  prints `True`; never print the value.
  If it's missing, ask the user rather than switching image providers.
- `python3 -c "import requests"`, `which ffmpeg`, and Chrome or Chromium installed
  (set `CHROME_BIN` if it's somewhere unusual). ffmpeg doesn't need drawtext or libass:
  captions are drawn by Chrome.

### 2. Get the recipe

A markdown file, a URL (fetch it), pasted text, or a GitHub repo of recipes (clone it
shallow and list the files; for example `timpratim/MealsforTwo` keeps one recipe per
markdown file). If the user didn't name a dish, pick one that suits the language (an
Indian dish for Hindi) and say which one and why in one line.

### 3. Pick the voice

- With the MCP: `list_voices` with `language` set (e.g. `hi`) and `limit` 50. If it
  asks for an organization, show the names and ask; then pass that `org_uid` on every
  call. `get_credits` if the balance might be low: a full video uses about 1.5 minutes
  of speech.
- With the API: no voice browsing here; use a known voice_id (below) or the one the
  user gives.
- For a tutorial, prefer a warm, friendly, cheerful catalog voice with a low rank.
  For Hindi, **Pooja** (`gsox1UEAgSpx2IQE`) has worked well; Sunita (chatty) and Priya
  (bright, welcoming) are good alternatives. Honour any voice, gender or age the user
  asks for.

### 4. Write `scenes.json`

Read [references/script-writing.md](references/script-writing.md) first and copy the
shape of [assets/example_scenes_chole_hi.json](assets/example_scenes_chole_hi.json).
Summary: 6 to 9 scenes (intro, ingredients, one per method step, serve), 2 to 4 short
spoken sentences each, numbers as words, one polite register, exact quantities and
times from the recipe, English image prompts that describe only what is in the frame.

### 5. Voice the scenes

**With the Gradium MCP (main path).** Start with the first scene as an audition:

1. Call `generate_speech` with the chosen `voice_id`, the `org_uid`, and the first
   scene's `narration`. Find the saved file path in the result (no path: see Setup).
2. Import it: `python $SKILL/scripts/import_audio.py "<project_dir>" 01_intro "<saved.wav>"`.
   The MCP's WAV is streamed with placeholder header sizes, so this rewrites it as a
   standard WAV, checks that it decodes, and prints its real length.
3. You can't judge how a voice sounds, so don't claim it sounds right. If the user is
   present, give them the imported file to play (on macOS, `afplay` it) and let them
   swap the voice or wording now, before every scene is paid for. If they're away,
   carry on.
4. Every other scene, in order: one `generate_speech` call with the same `voice_id` and
   `org_uid` and that scene's `narration`, then `import_audio.py` with that scene's id
   and the saved path.

**With the Gradium API (no MCP).** Audition the first scene alone, then voice the rest:

```bash
python $SKILL/scripts/tts_api.py "<project_dir>" --only 01_intro
python $SKILL/scripts/tts_api.py "<project_dir>"
```

The second run skips scenes that already have audio. Files are repaired and checked
the same way as MCP imports. `--force <id>` redoes one scene.

Either way, each clip is billed: don't retry a failed or uncertain generation
automatically (say which scene failed and ask), and after editing one scene's
narration, regenerate only that scene. Start the images (step 6) in the background
meanwhile; they don't depend on the voice.

### 6. Draw the images (fal)

```bash
python $SKILL/scripts/generate_images.py "<project_dir>"
```

Writes `build/img/<id>.jpg` in parallel and skips existing images. To redo one:
`python $SKILL/scripts/generate_images.py "<project_dir>" --force 03_onions`.

### 7. Look at the images before assembling

```bash
python $SKILL/scripts/preview.py "<project_dir>" images
```

Read `build/contact.jpg` (the grid fits every scene). Regenerate a scene if it shows
the wrong dish or ingredient, any text or lettering, or a clearly broken hand or
object: tweak its `prompt` or give that scene its own `"seed"` in scenes.json, then
rerun step 6 with `--force <id>`. Minor oddities are fine for a cheap video; mention
them to the user.

### 8. Assemble

```bash
python $SKILL/scripts/assemble.py "<project_dir>"
```

Per scene: slow zoom (alternating in and out), the title pill with the English
subtitle, captions timed by text length, the voice plus 0.6 s of air, short fades.
Then all scenes are joined into `<output_name>.mp4` (1080×1920, H.264 and AAC).

### 9. Check

- `ffprobe` the duration: it should be the sum of the scene lengths that
  `import_audio.py` printed, plus 0.6 s per scene.
- `python $SKILL/scripts/preview.py "<project_dir>" frames`, then read
  `build/frames.jpg` (one frame per scene). Check that captions render as real script
  (joined letters and vowel signs in Devanagari, not boxes or broken glyphs) and that
  titles and captions fit.
- If `GRADIUM_API_KEY` is set, read a few clips back through Gradium STT to catch
  wrong or missing words (the MCP has no speech-to-text tool; run from the project
  folder):
  `python $SKILL/scripts/stt_check.py hi build/audio/02_*.wav build/audio/06_*.wav`.
  Digits ("15"), dropped commas and nukta spelling (जरा for ज़रा) are normal STT output.
  Without a key, say the speech wasn't machine-checked.

### 10. Deliver

Give the user the mp4. Report: the recipe and why it was picked, the voice, whether it
went through the Gradium MCP (and which organization) or the API, scene count and length, what it cost (images ≈
$0.003 each on FLUX schnell, plus the speech seconds), and any image flaws you saw.
Note that caption timing is estimated from text length, not word timestamps.

## Known pitfalls

- **Gradium WAVs (MCP and API) have placeholder sizes.** Never copy one straight into
  `build/audio`; always go through `import_audio.py` (`tts_api.py` does it for you). A raw file makes duration readers see about
  12 hours, and the render runs for ages.
- **Many ffmpeg builds lack `drawtext`/`subtitles`**, and Pillow without raqm breaks
  Devanagari conjuncts. That's why captions are rendered by Chrome; keep it that way.
- **FLUX writes gibberish text** unless the style says "no text, no letters, no
  words", and ingredient flat lays need "no labels, no chalkboard" on top of that.
- **Keep one seed and one style suffix** across scenes so the pictures look like one
  video; override the seed only for the scene you're retrying.
- **Fonts**: the default caption font list covers Devanagari on macOS (Kohinoor) and
  Linux (Noto Sans Devanagari, from `fonts-noto`). Set `font` in scenes.json for other
  scripts.
- **`generate_speech` takes up to 9,000 characters** and has no speed, emotion or
  language controls: the voice choice and the wording carry the delivery.

## Going further (only if asked)

The still images can be animated with a cheap image-to-video model on fal, scene by
scene, keeping the same audio and overlays. That costs about 10× more than the images,
so offer it rather than doing it by default.
