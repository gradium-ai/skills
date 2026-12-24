# Directing the voices

A Full-Duplex voice acts what the line says. Tags sharpen that, they do not replace it. So direct in this order: the
words, who says them to whom, punctuation and stress, and only then a tag. The limits come from
the public docs, the rest from comparing takes. The examples are quoted from `examples/speckled-band/book.json`.

## Contents

1. Find the direction in the text
2. From the author's words to a tag
3. Every tag, and how far it goes
4. Where to put a tag
5. An arc for the scene
6. The rest of the toolbox: stress, cut-ins, laughs, reactions, silence
7. Judge the takes
8. When a line comes out wrong

## 1. Find the direction in the text

The author already directed the scene. "In a low voice", "he yelled", "she raised her veil, trembling" are cut from the
script because the voice shows them, so each one has to come back as a tag, a stress or a pause. Go through the chapter
once only for these, and write down line, feeling and strength before you add any markup.

Then leave most lines alone. The example has 80 lines and tags on 21 of them, in 14 different feelings. Aim for about
one in five, and one in three at most in a scene that is all quarrel. When every line has a tag nobody sounds upset any more, because
there is no normal to compare with. If the author gives more directions than that, tag the lines where the feeling **changes** and let the
words carry the ones between. If the user asks for more emotion, choose stronger tags and better moments before you add more of them.

## 2. From the author's words to a tag

| The author wrote | Write | Notes |
| --- | --- | --- |
| shouted, roared, thundered | `[shouting]` | Short lines. Three to eight words shout better than a paragraph |
| yelled, screamed in rage, shrieked | `[screaming]` | Once per scene, at the peak |
| furious, but holding it in | `[angry]` | Alone it can come out as quiet menace. For open rage use `[shouting]` or `[frustrated]` |
| in terror, trembling, pale | `[afraid]` | The fear is audible. See below |
| whispered, under his breath | `[whispering]` | Secrecy, not fear. `[whispering:1.3]` for a true whisper |
| coldly, with contempt | `[disgusted]` or `[sarcastic]` | |
| gently, reassuring | `[soothing]` | Best said to someone who has just been upset |
| sobbed, wept | `[sad]` | There is no crying tag. Let the words break off with a cut-in |
| ashamed, stammering | `[embarrassed]` or `[guilty]` | Not `[hesitant]`: it adds "um" and "uh" the author did not write |
| laughed, chuckled | `[laughter]` | At the start of the line that answers the joke |
| astonished | `[surprised]` | |
| solemn, with relish, telling a ghost story | `[dramatic]` | Takes up to `:2` |
| teasing | `[playful]` or `[flirtatious]` | |

**Fear.** `[afraid]` is not on the documented list, so `check` warns about it. Keep it for open fear: it works, but can be faint. Record
extra takes and have someone listen. In the example, `[afraid] It is fear, Mr. Holmes. It is terror.` won over `[whispering]`, which sounded like a secret. Keep
`[whispering]` for people who must not be heard.

## 3. Every tag, and how far it goes

A tag is lowercase, in square brackets. A number after a colon sets the strength: `[dramatic:1.5]`. No number means 1, which
is usually right. A number above the limit is brought down to it, so where the limit is 1 a number can only weaken.

| Limit | Well supported |
| --- | --- |
| 2 | dramatic |
| 1.5 | affectionate, disappointed, flirtatious, frustrated, happy, screaming, surprised |
| 1.3 | embarrassed, whispering |
| 1 | angry, assertive, disgusted, guilty, hesitant, playful, sad, sarcastic, shouting, soothing |

Experimental, sometimes less convincing: bored, calm, confused, encouraging, excited, nostalgic, relieved (1.5);
apologetic, curious, mumbling, proud (1).

- **The strongest seven:** affectionate, disgusted, dramatic, flirtatious, guilty, screaming, whispering.
- **Never a word as strength.** `[sad:high]` ends the session. `[sad+]` and `[Sad]` are skipped without a message.
- **Unknown names are skipped too:** `[cheerful]`, `[whisper]`, `[laughs]`. The line is then spoken plainly. `check` reports them.
- `[laughter]` is the one reliable sound. `[sigh]`, `[breath]`, `[cough]`, `[sniff]`, `[sneeze]` and `[throat_clear]` are often silent.
  Sounds take no strength.

## 4. Where to put a tag

- **Right before the words that carry the feeling**, often in the middle of a line:
  `She suddenly shrieked out, in a voice which I shall never forget. [screaming] Helen! It was the band!`
- **The words have to mean it.** `[angry]` on "The train leaves at nine" sounds odd. If the feeling matters and the words
  are neutral, look for a better line in the chapter.
- **It ends when somebody else speaks.** Give every turn its own tag, or none.
- **`[none]` ends it within a line:** `[sarcastic] He seems a very amiable person. [none] I am not quite so bulky, but ...`
- **One feeling per tag, one or two tags per line.** Never two in a row.
- **Not on the first words of a recording.** A session needs a line to warm up, and a shout that opens it comes out tame. A new recording
  starts at the top of a scene, at every `pause`, and where the tool cuts a long scene (it looks for a plain line there). So put a
  `pause` before a plain line, or open the line with a few untagged words. `check` points out the others.

## 5. An arc for the scene

Decide where the peak is, then keep the strongest tag for it. This is the doctor's visit in the example, line by line:

```text
[shouting]   Which of you is Holmes?                                  he bursts in
(no tag)     I am Dr. Grimesby Roylott, of Stoke Moran.
[angry]      I will do nothing of the kind. ... I have **traced** her.
[screaming]  What has she been **saying** to you?                     the peak
(no tag)     You are Holmes, the **meddler**.
(no tag)     Holmes, the **busybody**!
[shouting]   Holmes, the Scotland Yard Jack in office!
[laughter]   Your conversation is most entertaining.                  Holmes, not him
[angry]      Don't you dare to meddle with my affairs. ...            quieter, and worse
```

What makes it work: the calm answers between the outbursts ("Indeed, Doctor. Pray take a seat."), untagged lines that lean
on `**stress**`, a different feeling for each step up, and a laugh from the other man.

- **Set the pace per scene** with `config.turn_gap`: 4 to 5 for a quarrel, 7 for talk, 10 for suspense. `padding_bonus` from -0.75
  (tight) to 0.
- **Let the background help.** A storm under the scream, and nothing at all under the whisper, carry part of the feeling. See `sound.md`.
- **Cast for the feeling.** Voices differ in how far they go. A voice that stays flat with a tag will stay flat at 1.5:
  change the voice before you raise the number.

## 6. The rest of the toolbox

- **Stress.** `You have **not**.` Put `**` around the word a contrast hangs on. One to three words, a few per scene. It is also the
  fix when the voice leans on the wrong word.
- **A cut-in.** End the line on a whole word and a hyphen, and give the next line to somebody else:
  `as if a mass of metal had fallen-` then `One moment. Are you **sure** about this whistle?` The voices overlap by up to a
  second. One or two per scene. Do not cut a line whose last words the listener needs: they get covered.
- **A listener's reaction.** Inside the speaker's line, touching the end of a phrase: `the Roylotts of Stoke Moran.[[mhm]] My sister died`.
  Whoever had the line before says it. `mhm`, `oh wow` and `quite so` came out audible in 42 of 44 tries; `indeed`, `right`, `yes`,
  `go on` and `dear me` were silent half the time or more. At most three per scene, never at the start of a line.
- **A laugh.** `[laughter]` opens the reply of the person who is amused. Not at the end of one's own line, and not right after
  `[sarcastic]`, which comes out shrill.
- **Silence.** `"pause": 1.4` on a line holds that many seconds before it. Use it where time passes, or before the thing they find. The
  scene is recorded in separate parts on either side of it, so the voices do not hear each other across a pause: two or three per scene.
- **Sentence length.** Fear and rage come in short sentences, calm in longer ones. The author usually did this for you: do not
  join them up.

## 7. Judge the takes

`voice` records three takes of every part and keeps the best by measurement: words that a transcript hears differently, dead air,
clipping, whispers that are not softer and shouts that are neither louder nor higher. It **cannot** hear a dull line, and neither can
you. So for the two or three lines the story hangs on:

1. Record more: `voice BOOK --scene ID --part N` adds three takes.
2. If the direction itself is in doubt, render it both ways and keep both files. "More scared or more secretive?" is a question a person
   answers in five seconds.
3. Give the user the takes by name (`audio/SCENE/takes/`) and say what to listen for. Then `pick BOOK SCENE PART TAKE`.
4. Changing a line records its part again and replaces the old takes. If somebody liked one, copy the files first.

## 8. When a line comes out wrong

| What you get | What to do |
| --- | --- |
| "did not land" on a shout or whisper | More takes of that part. Then a shorter line, then another voice |
| Rage sounds like a polite threat | `[angry]` to `[shouting]` or `[frustrated]`, and cut the line to its angriest sentence |
| Fear sounds secretive | `[whispering]` to `[afraid]` |
| One or more seconds of silence at the same spot in every take | A tag nearby causes it. Remove that tag or move it to the next sentence |
| "um" or "uh" that is not in the script | Remove `[hesitant]` |
| A tag did nothing in any take | Check the spelling, then the words, then try another voice |
| Everything sounds acted | Take tags off until one line in five is left |
| Flat, like reading aloud | Turns are too long. Over about ten seconds a voice goes flat: let somebody else in |
| The same word is wrong in every take | It is mispronounced. Cut it, or respell it the way it sounds |
| The next part starts in another mood | Normal at a join. Start the part on a plain line: put a `pause` there, or move the tag |
