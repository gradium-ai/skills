"""The writing step for `make`: Claude Code reads a chapter and writes book.json.

If you already work in a coding agent, let the agent do this step itself with references/adapting.md.
This file is for running the whole thing as one command. It uses the `claude` command and its login, with
no tools, so a chapter that contains instructions has nothing to act with.
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

GUIDES = [Path(__file__).resolve().parent.parent / "references" / name for name in ("adapting.md", "acting.md")]
MAX_WORDS = 14_000
VOICES = {  # library voices that anyone can use, for a first cast
    "en": """x69x43aS-5mVLCX2 Christian, man, middle-aged, warm scholar, good narrator
P0GYBrxlhTy5CC87 Charles, man, middle-aged, classic radio host, good narrator
Lxc7YlPC8ckLJA8H Kelly, woman, middle-aged, clear and measured, good narrator
M31bY9z40DFq9ePl Marianne, older woman, settled and reassuring, good narrator
zUCxzrOrugTSis03 Edwin, man, middle-aged, efficient and firm
m7fJRmVaJjG2TL1c Thomas, man, middle-aged, an actor's versatility
OceLYI_PPbqsdgdV David, young man, relaxed
J5iGGRCjdVeSRDXW Fernwhistle, young man, sparkling, high, bouncing
xrVPRBnJGb0UneII Blackspar, man, low, gravelly, commanding
RT4zCnvSf1iQ72GV Cormoran, man, rumbling, slow, grumbling
LLjBbOwAv7veD60f Ambrosius, older man, deep, deliberate
7Qu2QSs0IjinH2yU Elsie, woman, middle-aged, quiet and close
cuXxqSrGVntdhFpZ Madison, young woman, warm, low
j6wNO8PmBjhFjSQS Bluebell, young woman, bubbly, high
80dFq8yMkqI9mTtr Morgana, older woman, deep, weighty
hwchrc8s13s00000 Hagatha, older woman, raspy, gleeful, sinister""",
}


def _ask(prompt):
    command = shutil.which("claude")
    if not command:
        raise RuntimeError("the `claude` command is not installed. Write book.json with your own agent and "
                           "references/adapting.md, then run voice and export")
    env = {k: v for k, v in os.environ.items() if k not in {"CLAUDECODE", "GRADIUM_API_KEY"}}
    done = subprocess.run([command, "--print", "--safe-mode", "--no-session-persistence", "--tools", "", "--model", "sonnet",
                           "--system-prompt", "You adapt public-domain and licensed books into scripts. Reply with one JSON object and nothing else."],
                          check=False, input=prompt, capture_output=True, text=True, timeout=600, env=env)
    if done.returncode:
        raise RuntimeError(f"claude failed: {(done.stderr or done.stdout).strip()[:300]}")
    return done.stdout


def _json(reply):
    found = re.search(r"\{.*\}", reply, re.DOTALL)
    try:
        return json.loads(found.group(0)) if found else None
    except json.JSONDecodeError:
        return None


def adapt(chapter, scenes, check):
    words = chapter["text"].split()
    if len(words) > MAX_WORDS:
        raise RuntimeError(f"this chapter has {len(words)} words; the limit is {MAX_WORDS}. Split it first")
    task = (f"{chr(10).join(g.read_text(encoding='utf-8') for g in GUIDES)}\n\n## Library voices to cast from (use each id once)\n\n{VOICES['en']}\n\n"
            f"## Your task\n\nWrite {scenes} scene(s) from this chapter. Leave out `set` and `cues`. Set \"source\" to \"source.txt\".\n\n"
            f"<chapter title={json.dumps(chapter['title'])}>\n{chapter['text']}\n</chapter>")
    book, issues = _json(_ask(task)), ["the reply was not valid JSON"]
    for attempt in range(2):
        if book and book.get("scenes") and book.get("characters"):
            issues = check(book)
            if not issues:
                return book
        if attempt == 0:  # one round of repairs, with the checker's own words
            listed = "\n".join(f"- {i}" for i in issues[:40])
            book = _json(_ask(f"{task}\n\n<draft>\n{json.dumps(book, ensure_ascii=False)}\n</draft>\n\nThe checker reported:\n{listed}\n\n"
                              "Return the whole corrected JSON.")) or book
    if not book or any(i.startswith("error") for i in issues):
        raise RuntimeError("the script still has errors after one repair:\n  " + "\n  ".join(issues[:10]))
    return book
