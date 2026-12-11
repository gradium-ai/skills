#!/usr/bin/env python3
"""Transcribe voiceover clips with Gradium STT so they can be compared with the script.

Requires: pip install requests

Usage:
  export GRADIUM_API_KEY=...
  python stt_check.py <language> <clip.wav> [<clip.wav> ...]
  python stt_check.py hi build/audio/02_ingredients.wav build/audio/06_simmer.wav
"""
import json
import os
import sys

import requests


def stt_config(language: str) -> dict:
    # Without a language the server rejects the session; it goes inside json_config.
    return {"language": language, "delay_in_frames": 16}


def transcribe(path: str, language: str, key: str) -> str:
    base = os.environ.get("GRADIUM_BASE_URL", "https://api.gradium.ai/api").rstrip("/")
    with open(path, "rb") as f:
        audio = f.read()
    words = []
    with requests.post(f"{base}/post/speech/asr",
                       params={"json_config": json.dumps(stt_config(language))},
                       data=audio, headers={"x-api-key": key, "Content-Type": "audio/wav"},
                       stream=True, allow_redirects=False, timeout=300) as r:
        if r.status_code != 200:
            raise RuntimeError(f"STT failed: HTTP {r.status_code}")
        for line in r.iter_lines(decode_unicode=True):
            if not line:
                continue
            m = json.loads(line)
            if m.get("type") == "text":
                words.append(m["text"].strip())
            elif m.get("type") == "error":
                raise RuntimeError("STT provider returned an error")
    return " ".join(words)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 1
    key = os.environ.get("GRADIUM_API_KEY")
    if not key:
        print("GRADIUM_API_KEY is not set", file=sys.stderr)
        return 1
    language, files = sys.argv[1], sys.argv[2:]
    for path in files:
        print(f"== {path}\n{transcribe(path, language, key)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
