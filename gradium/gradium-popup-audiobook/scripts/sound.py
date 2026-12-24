"""Audio work around the render: levels, stereo, mouth data, encoding, and the word check."""

import base64
import difflib
import json
import os
import re
import subprocess
import urllib.parse
import urllib.request

import numpy as np

FPS = 50  # mouth frames per second in the player data
ACTIVE = 0.012  # RMS above this is speech (full scale = 1)
TARGET = 0.085  # speech RMS every voice is brought to, so no character is quieter than another
KNEE, PEAK = 0.7, 0.84  # the limiter starts here, and nothing gets louder than -1.5 dBFS
STT_URL = "https://api.gradium.ai/api/speech/asr"
UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["_", "_", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def pcm(track):
    return np.frombuffer(track, dtype="<i2").astype(np.float32) / 32768


def frames_rms(x, rate, fps=FPS):
    step = rate // fps
    x = x[: len(x) // step * step].reshape(-1, step)
    return np.sqrt((x**2).mean(axis=1))


def pitch(x, rate, low=65, high=420):
    """The middle pitch of a stretch of speech in Hz, from the frames that have one. 0 if there are too few."""
    step = max(1, rate // 12000)
    x, rate = x[: len(x) // step * step].reshape(-1, step).mean(axis=1), rate / step
    size, hop, found = int(rate * 0.08), int(rate * 0.02), []
    floor = 0.12 * np.percentile(np.abs(x), 99) if len(x) else 0
    for i in range(0, len(x) - size, hop):
        frame = x[i:i + size] - x[i:i + size].mean()
        if np.abs(frame).max() < floor:
            continue
        spectrum = np.fft.rfft(frame * np.hanning(size), 2 * size)
        echo = np.fft.irfft(spectrum * spectrum.conj())
        lags = echo[int(rate / high):int(rate / low)] / (echo[0] + 1e-12)
        if lags.max() > 0.45:
            found.append(rate / (int(lags.argmax()) + int(rate / high)))
    return round(float(np.median(found))) if len(found) >= 5 else 0


def level(x, rate):
    """Bring a voice to the common speech level. One gain for the whole scene, so shouts stay louder than whispers."""
    rms = frames_rms(x, rate)
    speech = rms[rms > ACTIVE]
    if not len(speech):
        return x
    return x * float(np.clip(TARGET / np.sqrt((speech**2).mean()), 0.35, 3.0))


def stereo(voices, pans):
    """Constant-power pan of each mono voice (-1 left, 1 right), with a soft limiter on the sum."""
    out = np.zeros((len(voices[0]), 2), np.float32)
    for x, pan in zip(voices, pans):
        angle = (pan + 1) * np.pi / 4
        out[:, 0] += x * np.cos(angle) * np.sqrt(2)
        out[:, 1] += x * np.sin(angle) * np.sqrt(2)
    return limit(out)


def limit(out):
    over = np.abs(out) > KNEE
    out[over] = np.sign(out[over]) * (KNEE + (PEAK - KNEE) * np.tanh((np.abs(out[over]) - KNEE) / (PEAK - KNEE)))
    return out


def handy(n):
    """The next length a Fourier transform is quick at."""
    power = 2 ** max(0, int(np.ceil(np.log2(max(1, n)))) - 3)
    return int(-(-n // power) * power)


def tilt(x, rate, hz):
    """Everything above `hz` fades out, 12 dB per octave: a sound behind a wall or far away."""
    size = handy(len(x))
    f = np.fft.rfftfreq(size, 1 / rate)[:, None]
    return np.fft.irfft(np.fft.rfft(x, size, axis=0) / (1 + (f / hz) ** 2), size, axis=0)[: len(x)].astype(np.float32)


def mouth(x, rate):
    """Two bytes per 20 ms: how open the mouth is (loudness) and how wide (hiss against hum)."""
    rms = frames_rms(x, rate)
    top = np.percentile(rms[rms > ACTIVE], 92) if (rms > ACTIVE).any() else 1
    opened = np.clip((rms - ACTIVE / 2) / top, 0, 1) ** 0.7
    step = rate // FPS
    y = x[: len(x) // step * step].reshape(-1, step)
    crossings = (np.diff(np.signbit(y), axis=1) != 0).mean(axis=1)
    wide = np.clip(crossings / 0.18, 0, 1) * (opened > 0.05)
    pack = lambda a: base64.b64encode((a * 255).astype(np.uint8).tobytes()).decode()
    return {"open": pack(opened), "wide": pack(wide)}


def snap(start, x, rate, limit=2.5):
    """Word times touch each other, so the first word of a line can be stamped inside the pause before it.
    Move it to where this voice really starts."""
    a, b = int(start * rate), int((start + limit) * rate)
    loud = np.flatnonzero(frames_rms(x[a:b], rate) > ACTIVE)
    return round(start + (loud[0] / FPS if len(loud) else 0), 2)


def encode(samples, rate, path, args):
    raw = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
    channels = 1 if samples.ndim == 1 else samples.shape[1]
    names = ["-af", "channelmap=0|1|2:channel_layout=3.0"] if channels == 3 else []  # FLAC knows no "2.1"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar", str(rate), "-ac", str(channels),
                    "-i", "pipe:0", *names, *args, str(path)], input=raw, check=True)


def decode(path, rate, channels, mono=False):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), *(["-ac", "1"] if mono else []), "-f", "f32le", "-ar", str(rate), "pipe:1"],
                         capture_output=True, check=True).stdout
    return list(np.frombuffer(raw, "<f4").reshape(-1, channels).T.copy())


# --- did every word come out? -------------------------------------------------------------------------------

def _number(n):
    if n < 20:
        return [UNITS[n]]
    return [TENS[n // 10]] + ([UNITS[n % 10]] if n % 10 else [])


def plain_words(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower().replace("’", "'").replace("'", "")):
        out += _number(int(w)) if w.isdigit() and int(w) < 100 else [w]
    return out


def transcribe(mono, rate, language="en"):
    wav = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", "pipe:0",
                          "-ar", "24000", "-f", "wav", "pipe:1"],
                         input=(np.clip(mono, -1, 1) * 32767).astype("<i2").tobytes(), capture_output=True, check=True).stdout
    query = urllib.parse.urlencode({"json_config": json.dumps({"language": language})})
    request = urllib.request.Request(f"{STT_URL}?{query}", data=wav, headers={
        "x-api-key": os.environ["GRADIUM_API_KEY"], "Content-Type": "audio/wav"})
    with urllib.request.urlopen(request, timeout=300) as response:
        messages = [json.loads(line) for line in response if line.strip()]
    return " ".join(m["text"] for m in messages if m.get("type") == "text")


def word_errors(script, heard):
    """(word error rate, [what was heard differently]). Speech-to-text makes mistakes of its own, so use this to
    compare takes and to know where to listen, not as a verdict."""
    a, b = plain_words(script), plain_words(heard)
    errors, missing = 0, []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal" and "".join(a[i1:i2]) != "".join(b[j1:j2]):  # "cross bar" and "crossbar" sound the same
            errors += max(i2 - i1, j2 - j1)
            if i2 == i1:
                missing.append(f"extra words after {a[i1 - 1] if i1 else 'the start'} (heard: {' '.join(b[j1:j2])})")
            else:
                missing.append(" ".join(a[i1:i2]) + (f" (heard: {' '.join(b[j1:j2])})" if j2 > j1 else ""))
    return errors / max(1, len(a)), missing
