#!/usr/bin/env python3
"""Assemble a vertical recipe video: slow-zoom images + rendered captions + Gradium voiceover.

Requires: ffmpeg, and Google Chrome or Chromium (no Python packages).

Usage:
  python assemble.py <project_dir> [output.mp4]

Captions are rendered as transparent PNGs by headless Chrome because many ffmpeg
builds ship without drawtext/libass, and Chrome shapes complex scripts (Devanagari,
Arabic, ...) correctly where Pillow without raqm breaks conjuncts.
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

W, H, FPS, TAIL = 1080, 1920, 30, 0.6
DEFAULT_FONT = "'Kohinoor Devanagari', 'ITF Devanagari', 'Noto Sans Devanagari', sans-serif"


def find_chrome() -> str | None:
    for c in (os.environ.get("CHROME_BIN", ""),
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium",
              shutil.which("google-chrome") or "", shutil.which("google-chrome-stable") or "",
              shutil.which("chromium") or "", shutil.which("chromium-browser") or ""):
        if c and Path(c).exists():
            return c
    return None


def css(cfg: dict) -> str:
    font = cfg.get("font", DEFAULT_FONT)
    accent, shadow = cfg.get("accent", "#FFB627"), cfg.get("accent_shadow", "#C2410C")
    return f"""
html,body{{margin:0;width:{W}px;height:{H}px;background:transparent;overflow:hidden;font-family:{font}}}
.title{{position:absolute;top:110px;left:40px;right:40px;text-align:center}}
.pill{{display:inline-block;background:{accent};color:#2B1406;border-radius:36px;padding:22px 46px 14px;
  font-size:74px;font-weight:700;box-shadow:0 10px 0 {shadow};border:5px solid #2B1406}}
.en{{margin-top:26px;display:inline-block;background:rgba(255,248,235,.92);color:#2B1406;border-radius:22px;
  padding:10px 26px;font-family:-apple-system,Helvetica,Arial,sans-serif;font-size:36px;font-weight:600}}
.cap{{position:absolute;bottom:170px;left:60px;right:60px;text-align:center}}
.cap span{{display:inline-block;background:rgba(20,10,4,.78);color:#fff;border-radius:26px;
  padding:26px 34px 16px;font-size:58px;line-height:1.45;font-weight:600}}
"""


def chunks(text: str, limit: int = 46) -> list[str]:
    """Split narration into caption-sized pieces: at sentence ends first, then at commas."""
    sentences = [s.strip() for s in re.split(r"(?<=[।!?.])\s+", text) if s.strip()]
    out = []
    for s in sentences:
        if len(s) <= limit:
            out.append(s)
            continue
        cur = ""
        for part in re.split(r"(?<=[,،、])\s+", s):
            if cur and len(cur) + len(part) + 1 > limit:
                out.append(cur)
                cur = part
            else:
                cur = f"{cur} {part}".strip()
        if cur:
            out.append(cur)
    return out


def caption_times(captions: list[str], speech: float, total: float) -> list[tuple[float, float]]:
    """Time each caption in proportion to its length; the last one holds to the end."""
    weights = [len(c) for c in captions]
    t, spans = 0.0, []
    for i, w in enumerate(weights):
        d = speech * w / sum(weights)
        spans.append((t, t + d if i < len(weights) - 1 else total))
        t += d
    return spans


def wav_seconds(path: Path) -> float:
    """Duration from the bytes actually present, so a streamed WAV with placeholder
    sizes (0xFFFFFFFF) can't pass for a 12-hour clip."""
    with wave.open(str(path)) as w:
        frame_bytes = w.getsampwidth() * w.getnchannels()
        present = max(0, (path.stat().st_size - 44) // frame_bytes)
        return min(w.getnframes(), present) / w.getframerate()


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 1
    project = Path(sys.argv[1]).expanduser().resolve()
    cfg = json.loads((project / "scenes.json").read_text(encoding="utf-8"))
    final = (Path(sys.argv[2]).expanduser().resolve() if len(sys.argv) > 2
             else project / f"{cfg.get('output_name', 'recipe_video')}.mp4")
    build = project / "build"
    ov, cl = build / "overlays", build / "clips"
    ov.mkdir(parents=True, exist_ok=True)
    cl.mkdir(parents=True, exist_ok=True)
    chrome = find_chrome()
    if not chrome:
        print("Chrome or Chromium not found (set CHROME_BIN)", file=sys.stderr)
        return 1
    style = css(cfg)

    def render(name: str, body: str) -> Path:
        out, page = ov / f"{name}.png", ov / f"{name}.html"
        doc = f"<!doctype html><meta charset=utf-8><style>{style}</style><body>{body}</body>"
        if out.exists() and page.exists() and page.read_text(encoding="utf-8") == doc:
            return out
        page.write_text(doc, encoding="utf-8")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        f"--window-size={W},{H}", "--default-background-color=00000000",
                        f"--screenshot={out}", page.as_uri()], check=True, capture_output=True)
        return out

    clips = []
    for i, s in enumerate(cfg["scenes"]):
        sid = s["id"]
        audio, img = build / "audio" / f"{sid}.wav", build / "img" / f"{sid}.jpg"
        missing = [p for p in (audio, img) if not p.exists()]
        if missing:
            print(f"missing {missing[0]} (import its MCP audio with import_audio.py and draw its image with generate_images.py first)", file=sys.stderr)
            return 1
        speech = wav_seconds(audio)
        total = speech + TAIL
        sub = f"<br><div class=en>{html.escape(s['subtitle'])}</div>" if s.get("subtitle") else ""
        title = render(f"{sid}_title",
                       f"<div class=title><div class=pill>{html.escape(s['title'])}</div>{sub}</div>")
        caps = chunks(s["narration"])
        spans = caption_times(caps, speech, total)
        pngs = [render(f"{sid}_cap{j}", f"<div class=cap><span>{html.escape(c)}</span></div>")
                for j, c in enumerate(caps)]

        frames = int(total * FPS)
        zoom = f"1+0.12*on/{frames}" if i % 2 == 0 else f"1.12-0.12*on/{frames}"  # alternate in/out
        graph = [f"[0:v]scale={W*2}:{H*2},zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':"
                 f"y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
                 f"fade=t=in:st=0:d=0.25,fade=t=out:st={total - 0.25:.3f}:d=0.25[bg]",
                 "[bg][1:v]overlay=0:0[v0]"]
        inputs = ["-loop", "1", "-i", str(img), "-i", str(title)]
        for k, (png, (a, b)) in enumerate(zip(pngs, spans)):
            inputs += ["-i", str(png)]
            graph.append(f"[v{k}][{k + 2}:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[v{k + 1}]")
        inputs += ["-i", str(audio)]
        graph.append(f"[{len(pngs) + 2}:a]apad=pad_dur={TAIL},aresample=48000[a]")
        out = cl / f"{sid}.mp4"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", *inputs,
                        "-filter_complex", ";".join(graph), "-map", f"[v{len(pngs)}]", "-map", "[a]",
                        "-t", f"{total:.3f}", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-ac", "2",
                        str(out)], check=True)
        clips.append(out)
        print(f"clip {sid}  {total:.1f}s  {len(caps)} captions")

    lst = build / "concat.txt"
    lst.write_text("".join(f"file '{c}'\n" for c in clips), encoding="utf-8")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "concat",
                    "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(final)],
                   check=True)
    print("done", final)
    return 0


if __name__ == "__main__":
    sys.exit(main())
