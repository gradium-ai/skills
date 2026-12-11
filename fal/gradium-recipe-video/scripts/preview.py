#!/usr/bin/env python3
"""Make review sheets to look at with an image-reading tool.

Requires: ffmpeg.

Usage:
  python preview.py <project_dir> images   # build/contact.jpg: every scene image
  python preview.py <project_dir> frames   # build/frames.jpg: one frame from each scene

Grids size themselves to the scene count, so no scene is silently dropped.
"""
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

TAIL = 0.6  # matches assemble.py


def wav_seconds(path: Path) -> float:
    """Duration from the bytes actually present, so a streamed WAV with placeholder
    sizes (0xFFFFFFFF) can't pass for a 12-hour clip."""
    with wave.open(str(path)) as w:
        frame_bytes = w.getsampwidth() * w.getnchannels()
        present = max(0, (path.stat().st_size - 44) // frame_bytes)
        return min(w.getnframes(), present) / w.getframerate()


def layout(n: int, tile_w: int, tile_h: int) -> tuple[int, str]:
    """Columns (max 5) and an xstack layout string for n tiles."""
    cols = min(n, 5)
    return cols, "|".join(f"{(i % cols) * tile_w}_{(i // cols) * tile_h}" for i in range(n))


def mid_times(durations: list[float]) -> list[float]:
    """A timestamp 40% into each scene: the title and an early caption are both on screen."""
    t, out = 0.0, []
    for d in durations:
        out.append(t + d * 0.4)
        t += d
    return out


def stack(inputs: list[str], n: int, tile_w: int, tile_h: int, out: Path) -> None:
    _, lay = layout(n, tile_w, tile_h)
    scaled = ";".join(f"[{i}:v]scale={tile_w}:{tile_h}[t{i}]" for i in range(n))
    pads = "".join(f"[t{i}]" for i in range(n))
    graph = f"{scaled};{pads}xstack=inputs={n}:layout={lay}:fill=white" if n > 1 else "[0:v]scale=288:-1"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *inputs,
                    "-filter_complex", graph, "-frames:v", "1", str(out)], check=True)


def main() -> int:
    if len(sys.argv) < 3 or sys.argv[2] not in ("images", "frames"):
        print(__doc__, file=sys.stderr)
        return 1
    project = Path(sys.argv[1]).expanduser().resolve()
    cfg = json.loads((project / "scenes.json").read_text(encoding="utf-8"))
    ids = [s["id"] for s in cfg["scenes"]]
    build = project / "build"

    if sys.argv[2] == "images":
        inputs = [a for sid in ids for a in ("-i", str(build / "img" / f"{sid}.jpg"))]
        stack(inputs, len(ids), 288, 504, build / "contact.jpg")
        print(build / "contact.jpg", f"({len(ids)} scenes, left to right, top to bottom: {', '.join(ids)})")
    else:
        video = project / f"{cfg.get('output_name', 'recipe_video')}.mp4"
        durations = []
        for sid in ids:
            durations.append(wav_seconds(build / "audio" / f"{sid}.wav") + TAIL)
        inputs = [a for ts in mid_times(durations) for a in ("-ss", f"{ts:.2f}", "-i", str(video))]
        stack(inputs, len(ids), 288, 512, build / "frames.jpg")
        print(build / "frames.jpg", f"({len(ids)} frames, one per scene)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
