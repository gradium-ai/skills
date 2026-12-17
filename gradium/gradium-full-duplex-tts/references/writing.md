# Writing a script the voices speak well

The API accepts almost any text. Most of what makes a conversation sound real, or fake, is decided in the
script. These rules come from listening tests on podcasts, commentary and short shows made with this model.
Each one says why, so you can judge the cases it does not cover.

## Contents

1. Shape of the conversation
2. Punctuation and numbers
3. Listener reactions `[[...]]`
4. Emotions `[...]`
5. Laughter
6. Stress `**...**`
7. Pauses and pace
8. Cutting in and self-corrections
9. Names and other languages
10. A good and a bad version of the same exchange

## 1. Shape of the conversation

- **One to three sentences per line, under about 35 words.** After about ten seconds of one voice the
  delivery goes flat. Turn a long explanation into an exchange: the other speaker asks, doubts or adds.
- **About 9 to 10 speaker changes a minute** is what real two-person conversation has. Mix very short lines
  (three words) with longer ones.
- **A short reply adds something**: a question, a doubt, a detail ("Wait, six hours?"). An empty "Totally."
  or "Fair enough." sounds scripted.
- **Open on the subject.** Not "Welcome to the show, today we will discuss".
- **End plainly.** A witty last line or a callback joke sounds forced when voiced. Let it wind down.
- **Give each speaker an attitude** (one curious, one dry, one excitable) so they are not interchangeable.
- **Write the way people talk**: contractions, sentences that start with "so", "and", "but", phrases like
  "I mean", "honestly", "right?".
- **No written hesitation sounds in a speaker's own line**: "um", "uh", "er", "hmm", stutters and repeated
  words ("it, it, it") are often rendered as odd noises. This model is the exception to the usual advice to
  add fillers to TTS text. Spoken phrases ("I mean", "well") are fine.

## 2. Punctuation and numbers

- **Only `.` `,` `?` `!`**. Commas and full stops are where a speaker breathes and where another can come in.
- **No quote marks**: the voice stops for most of a second before and after a quote. Paraphrase instead.
- **No colons, semicolons, brackets, dashes or ellipses.** Rewrite as two sentences or a comma.
- **Numbers the way a transcript of speech shows them**, because that is the text the model learned from:
  words below ten, digits from 10. "three teams", "12,000 users", "2.9 million", "$50", "15%", "2026",
  "the 90s", "20th". Spell out decimals below one ("zero point three five").
- **Avoid long digit strings** (phone numbers, order codes). They are where the model makes most of its
  mistakes. Say them in short groups of words, or leave them out.
- **Units, symbols and formulas in words.** "GPT 4", not "GPT4".
- No markdown, links or emoji.

## 3. Listener reactions `[[...]]`

The feature that single-voice TTS cannot do: the listener says "mhm" on their own track while the speaker
keeps going.

- Write it inside the **speaker's** line, touching the word it lands on: `each other[[mhm]] which is`.
- Put it **where a phrase ends**: at a comma, or before a word that starts a new clause ("and", "but",
  "which", "so", a subject pronoun). In the middle of a phrase it cuts the speaker off.
- With or without a comma before it both work; without is the form that tested best
  (`for an hour[[oh wow]] which felt illegal`).
- **One to two words** (three in French): mhm, yeah, right, oh wow, no way, really. Anything longer is a
  turn: send it as the other speaker's own line.
- **Never `[[ha]]` or `[[haha]]`**: silent about half the time, robotic the rest, and the word still shows
  up in the transcript. `[[laughter]]` is read aloud as the word "laughter".
- For a thinking sound use `[[hmm]]` or `[[mm-hmm]]` from the listener.
- **Four or five a minute**, in lines of ten or more words. On every sentence the listener sounds impatient.
- **Who says it**: with two speakers, the other one. With three, whoever spoke just before this line; on the
  very first line, the next speaker in number order. To pick the reactor, give them the line before.
- Three things end the session: a reaction at the start of a line, two on one word, and a tag or `<`, `>`,
  `~` inside one. `lint.py` catches all three.
- It will not come out the same every time: usually a true overlap, sometimes a quick exchange at the
  comma, now and then swallowed. If one matters, render two takes.

## 4. Emotions `[...]`

- A lowercase tag before the words it applies to: `[surprised] Wait, you can hear me?`
- The 38 names: affectionate, afraid, amused, angry, apologetic, assertive, bored, calm, confused, crying,
  curious, disappointed, disgusted, dramatic, embarrassed, encouraging, envious, excited, flirtatious,
  frustrated, grateful, guilty, happy, hesitant, laughing, mumbling, nostalgic, playful, proud, relieved,
  sad, sarcastic, screaming, shouting, singing, soothing, surprised, whispering.
- **An unknown name is skipped silently** (the line is spoken plainly). That includes capitals and names
  from other products (`[whisper]`, `[cheerful]`). Set `log_level: "warning"` to be told.
- **A tag ends when another speaker starts.** Each turn states its own. Inside a turn, `[none]` resets.
- **Use them on about one line in five.** For news and explainers, none at all often sounds best. On every
  line the speakers sound like they are acting.
- **The words must carry the feeling.** `[angry] They kept us outside for an hour!` works; `[angry]` on a
  neutral sentence sounds odd. Put the tag right before the words that carry it.
- **What lands most clearly** in listening tests: whispering, shouting, screaming, excited, surprised,
  angry, sad, bored, hesitant, mumbling, dramatic, flirtatious, disappointed, sarcastic. For everyday
  conversation `[curious]`, `[surprised]` and `[amused]` do most of the work. Soothing, assertive,
  frustrated and relieved are subtle: let the words do it.
- **Strength** is a number after the name: `[sad:0.5]` is weaker, `[dramatic:1.5]` stronger. `1` is the
  emotion's usual strength, the same as no number, and each emotion has its own highest level (2 for
  dramatic, 1.5 for many, 1 for sad, angry, sarcastic and others: see the docs table). A larger number is
  brought down to it. Start with no number: each emotion already uses the strength that sounds best.
- **Only a number works.** A word (`[sad:low]`, `[sad:high]`) ends the session, and the old signs
  (`[sad+]`, `[sad++]`) are ignored like an unknown name.
- **Do not combine an emotion and `[laughter]` in one line.** The result is over the top.
- Some voices take emotions better than others. If a tag does nothing, try another voice before a larger
  number.

## 5. Laughter

- `[laughter]` is the only sound tag that works reliably. `[breath]`, `[throatclearing]` and `[lipsmack]`
  are accepted but usually produce nothing. There is no `[groan]`, `[sigh]` or `[laughs]`.
- It lasts about a second, in the voice of the line's speaker, and takes no strength: `[laughter:2]` ends
  the session.
- **Place it at the start of a line**, as the reaction to what the other speaker just said, or right before
  a sentence's final punctuation (`toaster [laughter].`).
- **Not at the end of your own turn**: that is laughing at your own joke.
- One per line, two or three per minute at most.

## 6. Stress `**...**`

- `I said the **blue** folder.` One to three words, closed inside the turn.
- Use it on the word that carries a contrast, a few times per minute.
- It is also the fix when the model stresses the wrong word ("**stone** transport", "a glass **counter**").

## 7. Pauses and pace

- **Set the pace for the whole session, not line by line**: `turn_gap` and `padding_bonus` in the setup
  (see `api.md`). `{"turn_gap": 4, "padding_bonus": -0.75}` gives quick hand-overs and pauses close to real
  conversation; it is the default in `hello.json`.
- `<break time="0.3s"/>` exists but is the least reliable markup: it sometimes comes out as a filler sound
  or no pause. Use at most one or two per script, 0.2 to 0.4 s inside a line or up to 2 s at the start of a
  reply for a deliberate beat, and never next to a number.

## 8. Cutting in and self-corrections

- **End a line on `word-`** (a whole word, then a hyphen, nothing after) and the next speaker starts just
  before that word: the two voices overlap. `you just-` then `Jump in. Like that.`
- Once or twice per minute, where one speaker cannot wait. Never on the last line, and never when the same
  speaker has the next line: there is nobody to cut in.
- A hyphen in the middle of a line is a self-correction: `the dock- the docking station`. Use it rarely,
  or the speaker sounds unsure of everything.

## 9. Names and other languages

- Names and acronyms are read as written: "NASA" is a word, "N.A.S.A." is spelled out. Write a name the way
  it should sound, and keep the correct spelling separately for captions.
- Words with two readings can go wrong ("read", "live"). Rephrase if it matters.
- The script's language is the spoken language. Use voices of that language.
- In a script that is not in English, English words and rare names are the most often mispronounced.
  Respell them for the voice (French: "Batchann" for Bachchan) and check the result by transcribing the
  audio with speech-to-text, not by reading the script.

## 10. The same exchange, twice

Reads well, sounds bad:

```json
[
  {"speaker": 0, "text": "Welcome back! Today we're discussing the report: \"State of Remote Work\" — it found that 4 teams out of 10 (roughly 40%) never meet in person..."},
  {"speaker": 1, "text": "[Excited] Um, wow, that's, that's a lot! [laughter:2]"},
  {"speaker": 0, "text": "[[haha]] Indeed; and the punchline is: nobody misses the office. Mic drop."}
]
```

Sounds like two people:

```json
[
  {"speaker": 0, "text": "So that remote work report is out, and four teams in ten never meet in person[[really]] not even once a year."},
  {"speaker": 1, "text": "[surprised] Wait, never? How do they even hire people?"},
  {"speaker": 0, "text": "On video, start to finish. And the part I didn't expect, most of them say they're-"},
  {"speaker": 1, "text": "Happier. Yeah, I believe that."},
  {"speaker": 0, "text": "[laughter] You would. About 70% said they wouldn't go back."}
]
```
