#!/usr/bin/env python3
"""Fallback voiceover through the Gradium API, for when the Gradium MCP isn't available.

The skill's main path voices each scene with the Gradium MCP (see SKILL.md). Use this
only when the MCP isn't installed, or the host can't save MCP audio to a file.

Requires: pip install requests, ffmpeg

Usage:
  export GRADIUM_API_KEY=...
  python tts_api.py <project_dir> --only 01_intro      # audition: the first scene alone
  python tts_api.py <project_dir>                      # every scene without audio yet
  python tts_api.py <project_dir> --force 03_onions    # redo one scene

Writes <project_dir>/build/audio/<id>.wav with the scenes.json voice_id. Each file goes
through the same repair and decode check as import_audio.py.

Optional env: GRADIUM_BASE_URL (default https://api.gradium.ai/api).
"""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_audio import normalize  # noqa: E402


def tts_body(cfg: dict, scene: dict) -> dict:
    return {"text": scene["narration"], "voice_id": cfg["voice_id"],
            "output_format": "wav", "only_audio": True}


def speak(cfg: dict, scene: dict, dst: Path, key: str) -> float:
    base = os.environ.get("GRADIUM_BASE_URL", "https://api.gradium.ai/api").rstrip("/")
    r = requests.post(f"{base}/post/speech/tts", json=tts_body(cfg, scene),
                      headers={"x-api-key": key}, timeout=180, allow_redirects=False)
    if r.status_code != 200 or not r.content.startswith(b"RIFF"):
        raise RuntimeError(f"HTTP {r.status_code}")
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.wav"
        raw.write_bytes(r.content)
        return normalize(raw, dst)  # API WAVs are streamed with placeholder sizes too


def main() -> int:
    p = argparse.ArgumentParser(description="Voice recipe-video scenes with the Gradium API")
    p.add_argument("project")
    p.add_argument("--force", nargs="*", default=[], metavar="SCENE_ID", help="regenerate these scenes")
    p.add_argument("--only", nargs="*", default=None, metavar="SCENE_ID", help="voice only these scenes")
    args = p.parse_args()

    key = os.environ.get("GRADIUM_API_KEY")
    if not key:
        print("GRADIUM_API_KEY is not set", file=sys.stderr)
        return 1
    project = Path(args.project).expanduser().resolve()
    cfg = json.loads((project / "scenes.json").read_text(encoding="utf-8"))

    failed = 0
    for scene in cfg["scenes"]:
        if args.only is not None and scene["id"] not in args.only:
            continue
        dst = project / "build" / "audio" / f"{scene['id']}.wav"
        if scene["id"] in args.force:
            dst.unlink(missing_ok=True)
        if dst.exists():
            continue
        try:
            print(f"audio ok  {scene['id']}  {speak(cfg, scene, dst, key):.1f}s")
        except Exception as exc:  # report every failure, keep the successes
            failed += 1
            print(f"ERROR {scene['id']}: {exc}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
