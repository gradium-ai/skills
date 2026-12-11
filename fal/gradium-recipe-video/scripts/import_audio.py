#!/usr/bin/env python3
"""Bring one Gradium MCP speech file into the project as a scene's voiceover.

Requires: ffmpeg.

Usage:
  python import_audio.py <project_dir> <scene_id> <wav_saved_by_the_mcp>

The Gradium MCP's generate_speech returns a streamed WAV whose RIFF and data sizes are
placeholders (0xFFFFFFFF), so readers that trust the header think a 2-second clip lasts
12 hours. This rewrites it as a standard PCM WAV at build/audio/<scene_id>.wav, checks
that every frame decodes, and prints the real duration.
"""
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

MAX_SECONDS = 120  # one scene's narration; longer means a bad file or a wrong scene


def normalize(src: Path, dst: Path) -> float:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "scene.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(src), "-map", "0:a:0",
                        "-c:a", "pcm_s16le", "-f", "wav", str(out)], check=True)
        check = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(out),
                                "-map", "0:a:0", "-f", "framemd5", "-"],
                               capture_output=True, text=True)
        if check.returncode != 0 or not any(line and not line.startswith("#")
                                            for line in check.stdout.splitlines()):
            raise ValueError("the audio does not decode")
        with wave.open(str(out)) as w:
            seconds = w.getnframes() / w.getframerate()
        if not 0 < seconds <= MAX_SECONDS:
            raise ValueError(f"unexpected duration {seconds:.1f}s")
        dst.write_bytes(out.read_bytes())
    return seconds


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        return 1
    project, scene_id, src = Path(sys.argv[1]).expanduser().resolve(), sys.argv[2], Path(sys.argv[3])
    if not src.is_file():
        print(f"no file at {src}", file=sys.stderr)
        return 1
    try:
        seconds = normalize(src, project / "build" / "audio" / f"{scene_id}.wav")
    except (ValueError, subprocess.CalledProcessError) as exc:
        print(f"{scene_id}: not imported: {exc}", file=sys.stderr)
        return 1
    print(f"audio ok  {scene_id}  {seconds:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
