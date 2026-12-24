# Gradium Skills

Agent Skills for building voice products with [Gradium](https://gradium.ai):
text-to-speech, speech-to-text, live translation, voice cloning, talking
video, and live avatars. They work with Claude Code, Codex, OpenClaw, and any
agent that reads the `SKILL.md` format.

Skills are grouped by the tool they drive:

```text
gradium/     Gradium voice API: TTS, Full-Duplex TTS, pop-up audiobooks, STT, translation, cloning, SDK, docs, migration
pruna/       Gradium voices driving Pruna AI talking-video models
fal/         Gradium voices with fal.ai: MiniMax lip-sync clips, illustrated recipe videos
live-avatar/ Gradium voice agents with a live avatar face, one folder per face provider:
  lemonslice/  LemonSlice face animated from a still image (LiveKit Agents)
  tavus/       Tavus Phoenix face, photoreal and video-trained (LiveKit Agents), with a live pipeline panel
  heygen/      HeyGen LiveAvatar face in LITE mode (own orchestrator, no LiveKit project needed)
plugins/     The gradium plugin for Claude Code and Codex, using the hosted Gradium MCP
```

Each skill is a self-contained folder with a `SKILL.md` and, where useful,
`references/` for deeper detail and `scripts/` that run standalone. Endpoints,
field names, and behavior notes were checked against the live APIs.

## Skills

### `gradium/` — the voice API

| Skill | What it does |
| --- | --- |
| `gradium-text-to-speech` | Text in, speech out. REST for files, WebSocket for streaming LLM output. Speed, pauses, pronunciation fixes, word timestamps, telephony formats. Ships `tts.py` and the flagship voice catalog. |
| `gradium-full-duplex-tts` | A script in, a conversation out: two or three voices in one WebSocket session who hear each other, with listener reactions ("mhm"), cut-ins, emotions and laughter. A one-command hello world, a linter that catches the markup that ends a session, writing rules for scripts that sound like people talking, and recipes for podcasts from content, live streaming from an LLM, and captions. Ships `duplex.py`, `lint.py` and a Node hello world. |
| `gradium-popup-audiobook` | A book, story or PDF in, a pop-up audiobook out: a voice for every character with Full-Duplex TTS, emotion tags, background sound, and paper characters performing the scenes in a 3D pop-up book. Writes an `.m4b` with chapters, a static web player and an `.mp4` to share. Includes a guide to directing voices with emotion tags, a check that every line is the author's wording, take selection, and a finished example. Ships `audiobook.py` and `film.py`; needs `uv` and `ffmpeg`, Chrome for pictures and video, and the Codex CLI for generated background sound. |
| `gradium-speech-to-text` | Audio in, text out. Batch and realtime, semantic turn-taking for voice agents, keyword boosting so product names come out right, SRT subtitles. Ships `transcribe.py`. |
| `gradium-speech-translation` | Speech in one language, speech out in another. Dubbing, live interpretation, and re-voicing a recording. Ships `s2s.py`. |
| `gradium-voice-cloning` | Clone a voice from about ten seconds of audio and manage the voice library. Includes consent guidance. |
| `gradium-video-dub` | Translate a video (a file, or a LinkedIn, YouTube, or X post) between English, French, German, Spanish, and Portuguese, then burn in translated subtitles or dub it in the speaker's own cloned voice, timed to the speaker. Covers old burned-in subtitles. Ships scripts for each step from download to final render; needs `ffmpeg` with libass and rubberband, plus `gradium` and `numpy`. |
| `gradium-sdk` | The Python SDK (`pip install gradium`): async client, call shapes, result objects, CLI. |
| `gradium-api` | Wire-level REST and WebSocket reference for any language or edge runtime, plus error shapes. |
| `gradium-docs` | Maps a task to the exact page on docs.gradium.ai so an agent fetches one page instead of crawling. |
| `gradium-setup-api-key` | Check, obtain, and validate an API key without ever pasting it into chat. Browser token pattern. |
| `migrate-to-gradium` | Move an ElevenLabs, Cartesia, or Deepgram integration to Gradium with minimal adapter changes. |

### `pruna/` — talking video

| Skill | What it does |
| --- | --- |
| `gradium-pruna-video` | Pipe a Gradium voice (flagship or cloned) into Pruna's `p-video-avatar` and `p-video` models to make a portrait or scene talk. Ships `voice_video.py` for the full pipeline and `grade_render.py` for frame-by-frame quality checks. |
| `gradium-pruna-designed-avatar` | Design a brand-new Gradium voice to match a portrait, audition and approve it, then render a reviewed talking-avatar clip or a small avatar-video product with Pruna `p-video-avatar`. Non-realtime; includes quality and safety checks. |

### `fal/` — fal.ai clips and illustrated videos

| Skill | What it does |
| --- | --- |
| `gradium-minimax-designed-avatar` | The designed-avatar flow on MiniMax H3 Max lip-sync (`minimax/h3-max/lip-sync/image-to-video` on fal.ai): design and audition a Gradium voice for a portrait, speak the script with it, then lip-sync the portrait in one 5 to 14.8 second generation. Ships `minimax_avatar.py` with `design`, `promote`, `discard`, and `render` subcommands that pad, clip-check, price, submit, poll, and validate. Best for short social, product, and explainer clips; use the Pruna skills for longer takes. |
| `gradium-recipe-video` | Turn a recipe into a 60 to 100 second vertical cooking video in Hindi or any Gradium language: a spoken script voiced scene by scene, a cartoon picture per step from FLUX schnell on fal.ai, step titles and captions, slow zooms. About 3 cents of images per video plus the speech seconds. Built for the Gradium MCP: install the `gradium` plugin first; without it, the skill uses the Gradium API with `GRADIUM_API_KEY`. Ships scripts to import and repair Gradium WAVs, voice scenes through the API, draw the images, preview, and assemble; needs `ffmpeg` and Chrome or Chromium. |

### `live-avatar/` — live avatars

| Skill | What it does |
| --- | --- |
| `gradium-live-avatar-agent` | `live-avatar/lemonslice/`. Scaffold a realtime voice agent from an image, a voice description, and a role. Gradium handles voice design, STT, and TTS; LiveKit orchestrates the call; LemonSlice animates the face. Includes security and privacy requirements for hosted deployments. |
| `gradium-tavus-live-avatar` | `live-avatar/tavus/`. The same stack with a Tavus Phoenix face through Tavus's echo-mode LiveKit PAL: the most photoreal, video-trained custom faces and 24 kHz audio passthrough. Documents face and PAL provisioning, Tavus billing, and an explicit end-conversation teardown. Every generated project includes a live pipeline panel beside the avatar: one sentence per stage (you, Gradium hears you, the LLM thinks, Gradium speaks, Tavus shows the face) and the time from your pause to the avatar's first word. |
| `gradium-heygen-live-avatar` | `live-avatar/heygen/`. Gradium's take on HeyGen's [LiveAvatar × GPT-Live demo](https://github.com/heygen-com/liveavatar-gpt-live-demos): Gradium streaming STT with semantic turn-taking and streaming TTS, any OpenAI-compatible LLM, and a HeyGen LiveAvatar in LITE mode as the face, with tool calls rendered as on-screen cards. Ships a runnable `orchestrator.py` plus an avatar-first web client; needs no LiveKit project of your own. |

The LemonSlice and Tavus skills share one shape: the LiveKit worker, Gradium
STT and TTS, a server-side token endpoint, and an avatar-first call page. Only
the face layer changes. The Tavus skill was exercised end to end (build from
the skill alone, then a live call) before publication.

### Skills built by partners

These live in other repositories and are maintained by their authors.

| Skill | Built by | What it does |
| --- | --- | --- |
| [`design-voice`](https://github.com/pipecat-ai/pipecat-examples/tree/main/gradium-voice-designer) | The [Pipecat](https://pipecat.ai) team | Design a custom Gradium voice from a character image (or a few questions), audition three takes, keep the winner as a permanent `voice_id`, then generate a Pipecat agent (Gradium STT and TTS with OpenAI, Gemini, or Anthropic as the LLM) and a web client from the Pipecat UI registry. In `pipecat-examples/gradium-voice-designer/`. |

## Requirements

| Folder | Environment variables | Also needs |
| --- | --- | --- |
| `gradium/` | `GRADIUM_API_KEY` | Python 3.10+, `requests`, `websockets`; `ffmpeg` recommended; `gradium-popup-audiobook` runs with `uv`, uses Chrome for pictures and video, and the Codex CLI for generated background sound |
| `pruna/` | `GRADIUM_API_KEY`, `PRUNA_API_KEY` | `ffprobe` for media validation; `ffmpeg` for grading renders |
| `fal/` | `GRADIUM_API_KEY`, `FAL_KEY` | Python 3.10+, `requests`; `ffmpeg` and `ffprobe` for audio preparation and validation; `gradium-recipe-video` uses the Gradium MCP for speech (or `GRADIUM_API_KEY` without it) and needs Chrome or Chromium |
| `live-avatar/lemonslice/` | `GRADIUM_API_KEY`, `LEMONSLICE_API_KEY`, `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | A LiveKit project; an LLM via LiveKit Inference or an OpenAI-compatible endpoint |
| `live-avatar/tavus/` | `GRADIUM_API_KEY`, `TAVUS_API_KEY`, `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | Same as above; a LiveKit Cloud (or public) server, since Tavus's avatar joins from its hosted service |
| `live-avatar/heygen/` | `GRADIUM_API_KEY`, `LIVEAVATAR_API_KEY`, `LLM_MODEL` (+ `LLM_BASE_URL`, `LLM_API_KEY`) | Python 3.10+, `requests`, `websockets`; any OpenAI-compatible LLM endpoint |

Pruna renders, MiniMax renders on fal ($0.05 to $0.32 per output second by
resolution), LemonSlice sessions, Tavus conversations, and LiveAvatar
sessions consume paid credits on those platforms (LiveAvatar sandbox sessions
are free; Tavus includes 25 free minutes). Each live avatar skill's
`references/avatar-provisioning.md` (Tavus) or provider docs say where credits
are bought.
Keep every key server-side. The `gradium-setup-api-key` skill covers safe
handling.

For the tested standalone-script environment, install `pip install -r requirements.txt`
in a virtual environment. Each skill remains independently copyable; its script
dependencies are documented locally. Keep private media in an ignored `outputs/`
directory and use `--out` to select the destination.

## Gradium MCP plugin

The `gradium` plugin connects Claude Code or Codex to the hosted Gradium MCP at
`https://mcp.gradium.ai/mcp` and adds four skills: setup, credits, voice
selection, and speech generation. You sign in with your Gradium account, so you
don't need an API key.

```bash
# Claude Code
claude plugin marketplace add gradium-ai/skills
claude plugin install gradium@gradium

# Codex
codex plugin marketplace add gradium-ai/skills
codex plugin add gradium@gradium
```

Start a new session after installing. Details are in
[plugins/README.md](plugins/README.md) and the
[Gradium MCP docs](https://docs.gradium.ai/integrations/mcp).

## Install

Copy a skill folder into your agent's skills directory. The folder name is the
skill name.

```bash
# Claude Code
mkdir -p ~/.claude/skills
cp -R gradium/gradium-text-to-speech ~/.claude/skills/
cp -R live-avatar/tavus/gradium-tavus-live-avatar ~/.claude/skills/

# Codex
mkdir -p ~/.codex/skills
cp -R gradium/gradium-text-to-speech ~/.codex/skills/
```

Then ask for what you want in plain language:

```text
Generate a voiceover for this script with a British male voice, slightly slower.
Transcribe call.wav and make sure it spells "Gradium" correctly.
Dub intro.mp4 into French using the speaker's own cloned voice.
```

The `agents/openai.yaml` files are Codex UI metadata. Other agents can ignore
them.

## Examples

One prompt per skill and what comes back.

| Skill | Try asking | You get |
| --- | --- | --- |
| `gradium-text-to-speech` | "Narrate docs/intro.md with a warm Irish voice, slightly slower, as an Opus file." | `intro.ogg` plus word timestamps if you want captions |
| `gradium-full-duplex-tts` | "Run the Full-Duplex TTS hello world, then make a 45-second two-host conversation about this article." | `mix.wav`, one track per voice, and every word with its time and speaker |
| `gradium-popup-audiobook` | "Turn chapter 3 of this PDF into a pop-up audiobook, and give me a 30-second clip of the best moment." | `audiobook.m4b`, a web player with a set per scene, pictures of every scene to check, and an MP4 |
| `gradium-speech-to-text` | "Transcribe call.wav and make sure it spells Gradium and Mbappé right." | A transcript with those names boosted, optionally an SRT |
| `gradium-speech-translation` | "Dub intro.mp4 into French in the speaker's own voice." | A French audio track in a cloned voice, plus the translated script |
| `gradium-voice-cloning` | "Clone my voice from sample.wav and use it for the narration." | A permanent `voice_id` after a consent check, wired into TTS |
| `gradium-video-dub` | "Dub this LinkedIn video into English in the speaker's own voice." | A reviewed translation script and `final.mp4` with the dub and matching subtitles burned in |
| `gradium-sdk` | "Write a FastAPI endpoint that streams Gradium TTS for LLM output." | Async SDK code using the realtime call shape |
| `gradium-api` | "Call Gradium TTS from a Cloudflare Worker in TypeScript, no SDK." | Raw `fetch` and WebSocket code with the exact message grammar |
| `gradium-docs` | "Which Gradium page covers Twilio audio formats?" | The one docs URL, fetched as markdown |
| `gradium-setup-api-key` | "My Gradium calls return 401." | A key check, the fix, and a credits readout as proof |
| `migrate-to-gradium` | "Switch our ElevenLabs TTS adapter to Gradium." | The smallest provider-layer diff and a smoke test |
| `gradium-pruna-video` | "Make portrait.png say this script in my cloned voice." | A lip-synced MP4 and two frame montages for grading |
| `gradium-pruna-designed-avatar` | "Design a voice to fit this portrait and render the script." | An auditioned voice, one reviewed render (see below) |
| `gradium-minimax-designed-avatar` | "Make a 12-second clip of this portrait introducing our app, with a calm older voice, using MiniMax on fal." | An auditioned voice, a script trimmed to fit 14.8 s, and one validated MiniMax render |
| `gradium-recipe-video` | "Make a short Hindi video tutorial of the chole recipe in my recipes repo, cartoon style." | A spoken Hindi script voiced through the Gradium MCP (or the API), auditioned on the first scene, and a captioned 9:16 video with one illustrated scene per step |
| `gradium-live-avatar-agent` | "Build a live avatar language tutor from this image." | A LiveKit worker, token server, and avatar-only web client |
| `gradium-heygen-live-avatar` | "Recreate HeyGen's LiveAvatar demo with a Gradium voice and put key terms on screen." | A Python orchestrator, a browser call surface with cards, and a sandbox session to try first |
| `gradium-tavus-live-avatar` | "Let me talk to Celine, the Tavus stock face, with a Gradium voice." | A LiveKit worker on Tavus's stock LiveKit PAL, a token server, and a call page with the live pipeline panel |

### Designed-avatar renders

Three clips made with `gradium-pruna-designed-avatar`. Click a poster to play.
Details in [examples/pruna-designed-avatar/](examples/pruna-designed-avatar/).

| Maya, support agent (25 s) | Arthur, insurance guide (35 s) | Fictional creator demo (24 s) |
| --- | --- | --- |
| [![Maya, a support agent avatar](examples/pruna-designed-avatar/support-agent-maya.jpg)](examples/pruna-designed-avatar/support-agent-maya.mp4) | [![Arthur, an insurance guide avatar](examples/pruna-designed-avatar/insurance-guide-arthur.jpg)](examples/pruna-designed-avatar/insurance-guide-arthur.mp4) | [![A creator avatar filming a mirror selfie](examples/pruna-designed-avatar/supplement-testimonial.jpg)](examples/pruna-designed-avatar/supplement-testimonial.mp4) |

Every portrait and voice is AI-generated; no real person is depicted. These are
fictional scripted performances, not real customer experiences or product claims.
The creator clip and poster carry that disclosure within the assets themselves.

### MiniMax designed-avatar render

One clip made with `gradium-minimax-designed-avatar`, from voice design to a
graded render, entirely through the bundled script. Details in
[examples/minimax-designed-avatar/](examples/minimax-designed-avatar/).

| Callum, Highlands guide (13 s) |
| --- |
| [![Callum, a Highlands tour guide avatar](examples/minimax-designed-avatar/highland-guide-callum.jpg)](examples/minimax-designed-avatar/highland-guide-callum.mp4) |

The portrait is synthetic and Callum is fictional. MiniMax renders one
generation of up to 14.8 seconds, which is why this clip is short.

### Recipe video

One video made with `gradium-recipe-video`: butter chicken for two, in Hindi,
voiced by Pooja through Gradium with a cartoon picture per step from FLUX
schnell. Click the poster to play. Details in
[examples/gradium-recipe-video/](examples/gradium-recipe-video/).

| Butter chicken, Hindi (94 s) |
| --- |
| [![A cartoon bowl of butter chicken with the Hindi title बटर चिकन](examples/gradium-recipe-video/butter-chicken-hindi.jpg)](examples/gradium-recipe-video/butter-chicken-hindi.mp4) |

## Run the scripts without an agent

```bash
export GRADIUM_API_KEY=...
python gradium/gradium-text-to-speech/scripts/tts.py "Hello, world!" --out hello.wav
python gradium/gradium-speech-to-text/scripts/transcribe.py hello.wav --language en
python gradium/gradium-speech-translation/scripts/s2s.py hello.wav --to fr \
    --voice YhIHaAfQ0cQPDV9R --out bonjour.wav
```

`examples/generate.sh` runs every audio script against the live API and doubles
as a smoke test. See [examples/README.md](examples/README.md).

The MiniMax clip pipeline is four subcommands of one script, so the user can
listen to the audition before anything is promoted or rendered:

```bash
export GRADIUM_API_KEY=... FAL_KEY=...
S=fal/gradium-minimax-designed-avatar/scripts/minimax_avatar.py
python $S design "Calm, older, reassuring; measured pace." --out audition.wav   # prints vox_emb_...
python $S promote vox_emb_... --name "Arthur"                                   # prints the voice_id
python $S render "Hi, I'm Arthur. Let's set up your policy." \
    --image portrait.png --voice <voice_id> --out arthur.mp4
```

The HeyGen live avatar is a server, not a one-shot script:

```bash
cd live-avatar/heygen/gradium-heygen-live-avatar/scripts
cp .env.example .env            # GRADIUM_API_KEY, LIVEAVATAR_API_KEY, LLM_MODEL, ...
python orchestrator.py --check  # validates the configuration
python orchestrator.py          # open http://127.0.0.1:8787 and press Start
```

Set `LIVEAVATAR_SANDBOX=1` for a free one-minute session while wiring things up.

## Contributing

Run the validator and offline regression tests before opening a pull request.
The validator checks skill packaging and common secret patterns; it is not a
complete secret scanner. CI also runs Gitleaks on history and the working tree,
and pip-audit on the resolved standalone-script dependencies.

```bash
python scripts/validate_repo.py
python -m unittest discover -s tests
```

Refresh dependencies with `uv pip compile requirements.in --python-version 3.10 -o requirements.txt`,
then run the tests and `pip-audit -r requirements.txt`. LiveKit and other packages
used by generated applications need their own resolved lockfiles and audits.

New skills go under the folder of the tool they primarily drive. Keep one
canonical copy of each skill; do not add per-agent duplicates.

## Security

Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).
Never commit a real `.env` or API key. Clone or imitate a voice only with the
speaker's consent.

## Support and license

- Docs: [docs.gradium.ai](https://docs.gradium.ai), with an agent-friendly index
  at [docs.gradium.ai/llms.txt](https://docs.gradium.ai/llms.txt)
- Contact: support@gradium.ai
- License: [MIT](LICENSE)

Pruna AI, MiniMax, fal, LemonSlice, HeyGen, LiveAvatar, Tavus, LiveKit, Pipecat,
ElevenLabs, Cartesia, and Deepgram are trademarks of their respective owners. This repository is maintained by Gradium
and is not affiliated with or endorsed by those companies.
