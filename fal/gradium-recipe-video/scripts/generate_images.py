#!/usr/bin/env python3
"""Draw one cartoon picture per scene with FLUX schnell on fal.ai.

Requires: pip install requests

Usage:
  export FAL_KEY=...
  python generate_images.py <project_dir>
  python generate_images.py <project_dir> --force 03_onions   # redo one scene

Reads <project_dir>/scenes.json and writes <project_dir>/build/img/<id>.jpg. Images that
already exist are skipped, so a rerun only fills gaps. The voiceover does not come from
here: every scene's speech is generated with the Gradium MCP (see SKILL.md).

Optional env: FAL_IMAGE_MODEL (default fal-ai/flux/schnell).
"""
import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import requests

FAL_MODEL = os.environ.get("FAL_IMAGE_MODEL", "fal-ai/flux/schnell")
IMAGE_SIZE = {"width": 768, "height": 1344}  # 9:16, about 1 MP: ~$0.003 per image on schnell


def image_body(cfg: dict, scene: dict) -> dict:
    return {
        "prompt": f"{scene['prompt']}. {cfg['style']}",
        "image_size": IMAGE_SIZE,
        "num_inference_steps": 4,
        "num_images": 1,
        # One seed for the whole video keeps the look consistent; a scene may override it.
        "seed": scene.get("seed", cfg.get("seed", 1234)),
        "enable_safety_checker": True,
    }


def make_image(cfg: dict, scene: dict, path: Path, key: str) -> str:
    r = requests.post(f"https://fal.run/{FAL_MODEL}", json=image_body(cfg, scene),
                      headers={"Authorization": f"Key {key}"}, timeout=180, allow_redirects=False)
    if r.status_code != 200:
        raise RuntimeError(f"image failed for {scene['id']}: HTTP {r.status_code}")
    url = r.json()["images"][0]["url"]
    if urlparse(url).scheme != "https":
        raise RuntimeError(f"image for {scene['id']}: refusing non-https download URL")
    img = requests.get(url, timeout=180)  # no credential on the download
    img.raise_for_status()
    path.write_bytes(img.content)
    return f"img ok  {scene['id']}"


def main() -> int:
    p = argparse.ArgumentParser(description="Draw recipe-video scene images on fal")
    p.add_argument("project")
    p.add_argument("--force", nargs="*", default=[], metavar="SCENE_ID", help="regenerate these scenes")
    args = p.parse_args()

    key = os.environ.get("FAL_KEY")
    if not key:
        print("FAL_KEY is not set", file=sys.stderr)
        return 1
    project = Path(args.project).expanduser().resolve()
    cfg = json.loads((project / "scenes.json").read_text(encoding="utf-8"))
    img_dir = project / "build" / "img"
    img_dir.mkdir(parents=True, exist_ok=True)

    jobs = []
    for scene in cfg["scenes"]:
        path = img_dir / f"{scene['id']}.jpg"
        if scene["id"] in args.force:
            path.unlink(missing_ok=True)
        if not path.exists():
            jobs.append((scene, path))

    failed = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(make_image, cfg, scene, path, key) for scene, path in jobs]
        for f in futures:
            try:
                print(f.result())
            except Exception as exc:  # report every failure, keep the successes
                failed += 1
                print(f"ERROR {exc}", file=sys.stderr)
    print(f"{len(jobs) - failed} generated, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
