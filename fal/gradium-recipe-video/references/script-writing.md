# Writing the scenes.json script

Read this before writing `scenes.json`. A worked Hindi example is in
[`assets/example_scenes_chole_hi.json`](../assets/example_scenes_chole_hi.json): copy its shape.

## Schema

```json
{
  "recipe": "Dish name (source)",
  "language": "hi",                       // Gradium language code, also used by stt_check.py
  "voice_id": "<from the Gradium MCP list_voices>",
  "voice_name": "Pooja",
  "font": "'Kohinoor Devanagari', 'ITF Devanagari', 'Noto Sans Devanagari', sans-serif",  // caption CSS font-family
  "output_name": "chole_hindi_tutorial",  // final file name, no extension
  "style": "<one style suffix appended to every image prompt>",
  "seed": 1234,                           // optional; same seed keeps the look consistent
  "scenes": [
    {
      "id": "01_intro",                   // sortable, unique; used for file names
      "title": "झटपट छोले",                 // big on-screen title, target language, short
      "subtitle": "Easy Chole · Meals for Two",  // small English line: step name · time
      "narration": "<what the voice says, target language>",
      "prompt": "<English image prompt: what is in the picture>"
    }
  ]
}
```

## Scene plan (6 to 9 scenes, 60 to 100 s total)

1. **Intro**: dish name, who it serves, total time. The finished dish as the picture.
2. **Ingredients**: the short list a viewer must shop for. Mention anything they must
   not throw away (aquafaba, pasta water). Flat lay picture.
3. **One scene per method step** (merge tiny steps, split none). Title like
   "स्टेप 1 · प्याज़ भूनिए"; subtitle with the English step name and the time from the
   recipe, e.g. "Caramelize the onions · 15 min".
4. **Serve**: rest time, garnish, a warm sign-off. Picture of people enjoying it.

Keep every number, time and quantity from the recipe exactly; the narration is a
retelling, not a new recipe. Drop the science asides and the notes section unless
one is a real tip a home cook needs.

- **Missing facts stay missing.** If the recipe gives no servings or total time, leave
  them out of the intro rather than inventing them ("for two" is fair for MealsforTwo).
- **Alternatives** ("2 tbsp malt vinegar / 1.5 tbsp white vinegar"): narrate the first
  option and put the swap in that scene's English subtitle line if it fits.
- **Too many quantities in one step** (5 or more): name the key ones in the narration
  and keep the scene under ~15 s; a long list of numbers is hard to follow by ear.

## Narration: write it to be spoken

A TTS reads text exactly as written, so write for the ear, not the page. For recipe
narration that means:

- **One scene = 2 to 4 short sentences, about 8 to 15 seconds.** Longer scenes drag
  on one still image.
- **Numbers as words**, in the target language: "पंद्रह मिनट", not "15 मिनट". Ranges
  as "दस से बारह" or "तीन चार". No digits, fractions, "tbsp", "°C" or "~" in
  narration (they are fine in the English subtitle line).
- **Spoons**: tbsp is "बड़ा चम्मच", tsp is "छोटा चम्मच" (एक बड़ा चम्मच घी, आधा छोटा
  चम्मच हल्दी). A bare "चम्मच" loses the difference. Grams as "तीन सौ ग्राम".
- **Talk to the viewer**, one consistent register. Hindi: the warm polite
  imperative (डालिए, भूनिए, कीजिए, खाइए); don't mix it with करो or करें.
- **Everyday words over textbook ones.** Hindi home cooks say प्याज़, टमाटर, मिक्सी,
  कढ़ाई, आँच, तड़का, and English loanwords like कैन, पैन, मैश are normal. Avoid
  शुद्ध Sanskritised vocabulary nobody uses in a kitchen.
- **Signposts** carry the viewer between scenes: "सबसे पहले", "इस बीच", "अब",
  "और अब, आख़िरी जादू", "बस".
- **Punctuation is pacing.** End sentences with । (or . for Latin scripts), use
  commas for breaths, one mark per pause, never stacked. Captions are split at
  these marks, so they also decide where captions break.
- A rhetorical question helps once: "तो चाहिए क्या?"

## Titles and captions

- Title: 2 to 5 words in the target language. It sits on a pill at the top.
- The caption text is the narration itself (split automatically), so there is
  nothing extra to write. Keep sentences under ~45 characters between commas so a
  caption fits on 2 lines.

## Image prompts

- Write prompts in English (FLUX follows English best) and describe **only what is
  in the frame**: vessel, food, its colour and state, one action ("ghee being poured
  over"). The shared `style` suffix handles the look.
- Default style (cute flat cartoon, cozy Indian home kitchen). Change the kitchen
  for other cuisines ("cozy Italian home kitchen"). Keep "no text, no letters, no
  words" in the style: FLUX renders garbled text otherwise.
- **Ingredient flat lays pull in labels and chalkboards**, even with the style's
  "no text". Add to that scene's prompt: "plain unlabeled jars and packets, no labels,
  no signs, no chalkboard".
- Match the cut of meat to the recipe ("boneless chicken breast pieces"), or FLUX
  draws drumsticks.
- Name the regional vessel (kadhai, tawa, pressure cooker) so it doesn't default to
  a Western pan.
- Keep hands out of close-ups when you can ("a wooden spatula stirring" rather than
  "a hand stirring"): schnell draws hands badly.

## Other languages

Pick a caption font that covers the script:

| Language | `font` |
|---|---|
| Hindi, Marathi (Devanagari) | `'Kohinoor Devanagari', 'ITF Devanagari', 'Noto Sans Devanagari', sans-serif` |
| Arabic | `'Geeza Pro', 'SF Arabic', 'Noto Sans Arabic', sans-serif` |
| Japanese | `'Hiragino Sans', 'Noto Sans CJK JP', sans-serif` |
| Korean | `'Apple SD Gothic Neo', 'Noto Sans CJK KR', sans-serif` |
| Latin scripts (en, fr, de, es, pt, it, ...) | `-apple-system, 'Helvetica Neue', Arial, sans-serif` |

Apply the same spoken-style rules in the target language (numbers as words, one
register, everyday kitchen words).
