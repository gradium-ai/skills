# Recipe video example

One video made with the `gradium-recipe-video` skill: the butter chicken
recipe from a home recipe collection, turned into a 94 second vertical
tutorial in Hindi. A spoken Hindi script was written in nine scenes and voiced
scene by scene with Pooja, a Gradium Hindi voice. Each scene got one cartoon
picture from FLUX schnell on fal.ai, with a shared style and seed. The skill's
scripts then added the step titles and Devanagari captions and joined the
scenes with slow zooms.

The file here is a 480 px preview re-encoded for the repository; the skill
renders at 1080x1920.

| Clip | Recipe | Length | What to look for |
| --- | --- | --- | --- |
| [butter-chicken-hindi.mp4](butter-chicken-hindi.mp4) | Butter chicken for two | 94 s | Natural spoken Hindi with numbers and spoon sizes said as words; captions timed to the speech and shaped correctly in Devanagari; one consistent cartoon style across all nine steps |

Scenes: intro, ingredients, marinate, fry the chicken, onion and tomato,
simmer, blend, butter and cream, serve.

To make your own, install the `gradium` plugin and the skill, then ask:

```text
Make a short Hindi video tutorial of my butter chicken recipe, cartoon style.
```

The skill voices the first scene as an audition before the rest, shows you a
contact sheet of the pictures, and checks frames of the finished video before
handing it over.
