# Recipes

Three things people build first. Each starts from `scripts/duplex.py`.

## 1. Content in, conversation out (podcast from an article, a repo, a changelog)

Pipeline: facts, then a script, then lint, then two takes.

1. **Collect the facts first** and keep them short (a 300-word brief beats the full article). The writer
   invents less when the brief is the only source.
2. **Write the script with the strongest model you have.** Writer quality matters more than any prompt
   wording. If you are a coding agent, write the script yourself following `writing.md`; if the app needs
   an LLM at run time, use the prompt below.
3. **Place listener reactions in code, not in the prompt.** Asked for reactions by name, writers add far
   too many and copy the examples. Ask the writer for none, then insert four or five per minute at clause
   ends of the longer lines (a comma followed by "and", "but", "which", "so"), choosing from a short list
   such as mhm, yeah, right, oh wow.
4. **Clean every line with `lint.fix_text`, then run `lint.check_script`.** Never send writer output
   unchecked: one malformed reaction ends the session.
5. **Render two takes** (`--takes 2`) and keep the better one. To choose automatically, transcribe each
   speaker's track with speech-to-text and keep the take whose transcript is closest to the script.
6. **Captions** come from `words.json`: every word has its speaker and line. Strip `**` and `[laughter]`.

A writer prompt that works (fill the braces; keep the examples, they do more than the rules):

```text
You write a short conversation between {N} hosts about the brief below. Every word is spoken aloud by
voices that hear each other and can talk over each other.

Hosts: speaker 0 is {name}, {attitude}. Speaker 1 is {name}, {attitude}.

They are talking, not reading. Lines are one or two short sentences, sometimes three words, never more
than 35. They react to what was just said, ask each other things and finish each other's thoughts.
The first line goes straight to the subject. The last line is plain: no punchline, no sign-off.

Here is what it sounds like:
{"speaker": 0, "text": "So the big number this year is 12,000 commits, and almost all of them landed after midnight."}
{"speaker": 1, "text": "[surprised] After midnight? Does this person sleep?"}
{"speaker": 0, "text": "Apparently not. And the best part, most of them are-"}
{"speaker": 1, "text": "Typo fixes. I looked."}
{"speaker": 0, "text": "[laughter] Okay, yes. But a lot of typo fixes."}

Markup the voices understand, and nothing else:
- One emotion tag at the start of about one line in five, from: curious, surprised, amused, excited,
  sarcastic, whispering, dramatic, disappointed. Lowercase, in square brackets.
- [laughter] at the start of a line, at most twice.
- **word** to stress one word, at most three times.
- A line that ends on a whole word and a hyphen gets cut off by the next speaker. Once or twice.

Punctuation is only . , ? ! Numbers: words below ten, digits from 10. No quote marks, no um or uh.
Use only facts from the brief.

Return JSON only: {"lines": [{"speaker": 0, "text": "..."}]}. About {words} words.
```

Length: about 2.7 words per second at a lively pace (160 words a minute). The free plan allows three
minutes per session, so about 450 words.

## 2. Streaming a script in while an LLM writes it (live shows, agents talking to each other)

`render()` takes an async iterator, so lines can be sent as they are written and audio starts about a
second after the first words.

```python
import asyncio, duplex

async def lines():
    # Yield (speaker, text) as soon as each sentence is complete. The same speaker twice continues the turn.
    async for speaker, sentence in my_llm_sentences():   # your generator
        yield speaker, sentence

async def main():
    result = await duplex.render(
        ["4SZHfMpw-p46Ywgs", "ShNU5dzYbQnT1B5z"], lines(),
        config={"turn_gap": 4, "padding_bonus": -0.75},
        on_word=lambda w: print(w["speaker"], w["text"]),
    )
    duplex.save(result, ["Harper", "Nolan"], "live-out")

asyncio.run(main())
```

- **Send whole sentences**, never half a word and never half a tag. Buffer the LLM's tokens up to a
  sentence end, clean the sentence with `lint.fix_text` (the default) and send it.
- A live stream cannot be replayed, so `render()` makes one attempt. For a show that must not stop, keep
  the lines you have sent and, on a failure, open a new session from the first line that was not voiced.
- To play audio while it is generated, handle `audio` messages yourself instead of collecting them: the
  message loop in `duplex._session` is the place to add a player or forward chunks to a browser.
- The model is a TTS: for a voice the user can interrupt and talk to, put speech-to-text and an LLM in
  front of it and use these voices for the answer side.

## 3. Using the output: captions, video, per-character animation

- **Karaoke captions**: group `words.json` by `line`, show the speaker's name, highlight words by
  `start_s`. Show a reaction (`"reaction": true`) as a small side caption, not inside the main line.
- **Per-speaker tracks** are the reason to keep `separate_output_streams` on: level or pan each voice, or
  drive one animated character per track. Lip-sync stays clean during overlaps because no track contains
  anyone else's voice.
- **Who is speaking now**: an energy threshold on each track (see `overlap()` in `duplex.py`) is more
  accurate than word timestamps, which never overlap.
- **Commentary over a video**: write lines against timestamps of the footage, render each commented
  stretch as its own short session, and place the tracks on the timeline. Keep each stretch a real
  exchange (three or more lines) so the voices have something to react to.

## Three speakers

Add a third voice id and use `speaker` 2. Two hosts and a guest is the format that works best; four is not
supported. Reactions come from whoever spoke just before the line (see `writing.md`, section 3).
