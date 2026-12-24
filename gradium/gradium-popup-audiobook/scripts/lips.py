"""Lipsync for cut-out mouths: which paper mouth each character wears, 12.5 times a second.

Full-Duplex TTS says when every word starts and ends. This spells each word out as mouth shapes, slides them onto
the actual sound (loudness and hiss, 50 times a second), and picks one mouth per slot, the way a cut-out animator
swaps mouths by hand. Lips that close for m, b and p win their slot, because that is what people notice.

Spelling rules are for English. Other languages in Latin letters come out close; anything else follows loudness.
"""

import re
import unicodedata

import numpy as np

SLOT = 4  # audio frames per mouth: 80 ms

# sound: mouth, how loud it tends to be, how much it hisses, how long against the others
SOUNDS = {
    "A": ("A", 0.85, 0.15, 1.7), "O": ("O", 0.75, 0.10, 1.7), "U": ("U", 0.55, 0.10, 1.4), "E": ("E", 0.60, 0.25, 1.5), "I": ("I", 0.60, 0.20, 1.3),
    "M": ("M", 0.35, 0.10, 0.8), "F": ("F", 0.20, 0.60, 0.8), "L": ("L", 0.50, 0.15, 0.8), "W": ("U", 0.50, 0.10, 0.6), "R": ("U", 0.50, 0.15, 0.5),
    "S": ("E", 0.35, 0.95, 0.9), "T": ("E", 0.30, 0.45, 0.5), "K": ("I", 0.30, 0.30, 0.5), ".": (".", 0.0, 0.0, 0.0),
}
RANK = {"O": 1.4, "A": 1.4, "U": 1.3, "L": 1.0, "E": 0.9, "I": 0.8, ".": 0.7, "M": 0.6, "F": 0.6}  # who wins a shared slot

SPELLING = [  # longest first
    ("eigh", "IE"), ("ough", "O"), ("augh", "O"), ("igh", "AE"), ("tch", "S"), ("oo", "U"), ("ou", "AU"), ("ow", "OU"), ("oa", "O"), ("oi", "OE"), ("oy", "OE"),
    ("ew", "U"), ("ue", "U"), ("ui", "U"), ("ee", "E"), ("ea", "E"), ("ie", "E"), ("ei", "E"), ("ey", "E"), ("ay", "IE"), ("ai", "IE"), ("au", "O"), ("aw", "O"),
    ("ph", "F"), ("gh", ""), ("th", "L"), ("sh", "S"), ("ch", "S"), ("wh", "W"), ("qu", "KW"), ("ck", "K"), ("ng", "K"),
    *zip("abcdefghijklmnopqrstuvwxyz", ["A", "M", "K", "T", "I", "F", "K", "K", "I", "S", "K", "L", "M", "T", "O", "M", "K", "R", "S", "T", "I", "F", "W", "KS", "E", "S"]),
]
WORDS = {
    "a": "I", "i": "AE", "the": "LI", "to": "TU", "do": "TU", "you": "EU", "who": "KU", "two": "TU", "of": "OF", "one": "WIT", "once": "WITS", "was": "WOS", "what": "WOT",
    "said": "SIT", "have": "KAF", "are": "A", "some": "SIM", "come": "KIM", "there": "LI", "their": "LI", "they": "LIE", "were": "WI", "your": "EO", "eye": "AE", "eyes": "AES",
    "could": "KUT", "would": "WUT", "should": "SUT", "mr": "MISTI", "mrs": "MISIS", "dr": "TOKTI", "holmes": "KOMS", "people": "MEML", "women": "WIMIT", "love": "LIF", "promise": "MROMIS", "give": "KIF",
}


def sounds(word):
    """'speckled' -> 'SMIKLT'. Empty when the word has no Latin letters."""
    plain = unicodedata.normalize("NFKD", word.replace("’", "'")).lower()
    plain = re.sub(r"'(s|d|ll|re|ve|m|t)\b", r"\1", plain)
    w = re.sub(r"[^a-z]", "", plain)
    if w in WORDS or not w:
        return WORDS.get(w, "")
    w = re.sub(r"^kn", "n", re.sub(r"^wr", "r", re.sub(r"mb$", "m", w)))
    long = re.search(r"([aiou])[^aeiouwxy]e[sd]?$", w)  # the silent e in "make", "time", "stone"
    if long:
        spoken = {"a": "IE", "i": "AE", "o": "OU", "u": "U"}[long[1]]
        w = w[: long.start()] + spoken + re.sub("e", "", w[long.start() + 1:])
    elif re.search(r"[aeiouy].*[^aeiouy]ed$", w) and not re.search(r"[td]ed$", w):
        w = w[:-2] + "d"
    elif len(w) > 3 and re.search(r"[aeiouy].*[^aeiou]e$", w):
        w = w[:-1]
    w = re.sub(r"([aeiou])r(?![aeiouy])", r"\1", w)  # car, morning, her: the r only colors the vowel
    if w.endswith("y") and len(w) <= 3:
        w = w[:-1] + "AE"  # my, by, try
    out = ""
    while w:
        if w[0].isupper():
            out, w = out + w[0], w[1:]
            continue
        spelled, said = next((s, p) for s, p in SPELLING if w.startswith(s))
        out, w = out + said, w[len(spelled):]
    return re.sub(r"(.)\1+", r"\1", out)


def place(units, loud, hiss, fps, reach=0.24):
    """Slide the sounds onto the audio. units: [(sound, start, end)] in seconds. Returns their end frames.

    Each boundary may move up to `reach` seconds from where the word times put it. Dynamic programming finds the
    set of boundaries where loud sounds sit on loud audio, hissing ones on hiss, and pauses on silence.
    """
    n, band = len(loud), int(reach * fps)
    total = [np.concatenate([[0.0], np.cumsum(x)]) for x in (loud, loud**2, hiss, hiss**2)]
    moves = np.arange(-band, band + 1)
    before, cost, back, spots = np.zeros(len(moves), int), np.zeros(len(moves)), [], []
    for sound, a, b in units:
        _, want, hissing, _ = SOUNDS[sound]
        ends = np.clip(round(b * fps) + moves, 0, n)
        took = ends[:, None] - before[None, :]
        s = [t[ends][:, None] - t[before][None, :] for t in total]
        miss = s[1] - 2 * want * s[0] + want**2 * took + 0.4 * (s[3] - 2 * hissing * s[2] + hissing**2 * took)
        usual, least = (b - a) * fps, 0 if sound == "." else 2 if sound in "AOUEI" else 1
        stretch = 0 if sound == "." else 0.09 * (took - usual) ** 2 / max(usual, 1)  # a sound keeps roughly its length
        step = miss + stretch + cost[None, :]
        step = np.where(took >= least, step, 1e9 + 1e6 * np.maximum(0, least - took))
        pick = step.argmin(axis=1)
        cost = step[np.arange(len(moves)), pick] + 0.0012 * moves**2
        back.append(pick)
        spots.append(ends)
        before = ends
    out, k = [], int(cost.argmin()) if units else 0
    for pick, ends in zip(reversed(back), reversed(spots)):
        out.append(int(ends[k]))
        k = pick[k]
    return out[::-1]


def spell(words):
    """Words with times -> sounds with times, with a pause wherever nobody says anything."""
    units, at = [], 0.0
    for w in sorted(words, key=lambda w: w["a"]):
        if w["t"].startswith("["):
            continue
        a, b = max(w["a"], at), max(w["b"], at + 0.04, w["a"] + 0.04)
        said = sounds(w["t"]) or ("IA" * 9)[: max(1, round((b - a) / 0.14))]
        units.append((".", at, a))
        size, t = sum(SOUNDS[s][3] for s in said), a
        for s in said:
            until = t + (b - a) * SOUNDS[s][3] / size
            units.append((s, t, until))
            t = until
        at = b
    return units


def track(words, loud, hiss, fps):
    """One character's mouths as a string, one letter per slot of 80 ms: . closed, M pressed, I E A O U F L."""
    loud, hiss = np.asarray(loud, float), np.asarray(hiss, float)
    slots = -(-len(loud) // SLOT)
    votes = [{} for _ in range(slots)]
    units, start = spell(words), 0
    for (sound, _, _), end in zip(units, place(units, loud, hiss, fps)):
        shape = SOUNDS[sound][0]
        frames = {k: min(end, (k + 1) * SLOT) - max(start, k * SLOT) for k in range(start // SLOT, min(slots, -(-end // SLOT)))}
        for k, count in frames.items():
            votes[k][shape] = votes[k].get(shape, 0) + count * RANK[shape]
        if shape in "MF" and frames:  # closed lips are seen in exactly one slot, however short the sound
            votes[max(frames, key=frames.get)][shape] += 9
        start = max(start, end)
    out = []
    for k, vote in enumerate(votes):
        level = loud[k * SLOT: (k + 1) * SLOT].max()
        shape = max(vote, key=vote.get) if vote else "."
        if level < 0.07 and shape != "M":
            shape = "."  # silence closes the mouth, whatever the word times say
        elif shape == "." and level > 0.3:
            shape = "I"  # a laugh, a breath, a word that is not in the script
        elif shape == "A" and level < 0.4:
            shape = "I"  # a quiet "ah" is a small one
        out.append(shape)
    for k in range(1, slots - 1):  # one closed slot inside a word is a flicker, not a pause
        if out[k] == "." and out[k - 1] not in ".M" and out[k + 1] not in ".M":
            out[k] = "I"
    return "".join(out)
