"""Synthesize a royalty-free starter sound-effects pack for reels.

Every sound is generated from math (no samples), so it is ours to use freely.
Usage: python tools/make_sfx.py  -> writes WAV files to assets/sfx/
"""
import math
import random
import subprocess
import tempfile
import wave
from array import array
from pathlib import Path

SR = 48000
OUT = Path(__file__).resolve().parent.parent / "assets" / "sfx"
random.seed(7)


def render(dur, fn):
    n = int(dur * SR)
    return [fn(i / SR) for i in range(n)]


def sweep_phase(t, f0, f1, k):
    """Phase of a tone whose frequency glides exponentially from f0 to f1."""
    return 2 * math.pi * (f1 * t + (f0 - f1) * (1 - math.exp(-k * t)) / k)


def saw(phase, harmonics=8):
    return sum(math.sin(h * phase) / h for h in range(1, harmonics + 1)) * 0.6


class Noise:
    """White noise with a one-pole lowpass so it can be 'darker'."""

    def __init__(self, smooth=0.0):
        self.s = smooth
        self.y = 0.0

    def __call__(self):
        x = random.uniform(-1, 1)
        self.y = self.s * self.y + (1 - self.s) * x
        return self.y


def write(name, samples, post=""):
    peak = max(abs(s) for s in samples) or 1.0
    data = array("h", (int(max(-1, min(1, s / peak)) * 32000) for s in samples))
    with tempfile.TemporaryDirectory() as td:
        raw = Path(td) / "raw.wav"
        with wave.open(str(raw), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(data.tobytes())
        chain = ",".join(f for f in [post, "alimiter=limit=0.9", "aformat=channel_layouts=stereo"] if f)
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", chain,
             "-ar", str(SR), str(OUT / f"{name}.wav")],
            check=True,
        )
    print("made", name)


def boom():  # deep meme "boom" impact
    return render(1.6, lambda t: math.tanh(3 * math.sin(sweep_phase(t, 160, 42, 9))) * math.exp(-2.2 * t))


def whoosh():
    n = Noise(0.92)
    return render(0.7, lambda t: n() * math.sin(math.pi * t / 0.7) ** 3)


def swipe():  # short fast whoosh for transitions
    n = Noise(0.7)
    return render(0.25, lambda t: n() * math.sin(math.pi * t / 0.25) ** 2)


def pop():
    return render(0.12, lambda t: math.sin(sweep_phase(t, 900, 220, 40)) * math.exp(-35 * t))


def ding():
    f = 1318.5
    return render(1.4, lambda t: (math.sin(2 * math.pi * f * t) + 0.4 * math.sin(2 * math.pi * 2.76 * f * t) * math.exp(-6 * t)) * math.exp(-3.2 * t))


def riser():  # tension build before a reveal
    n = Noise(0.5)
    d = 2.5
    return render(d, lambda t: (0.6 * math.sin(2 * math.pi * (120 * t + 260 * t * t / d)) + 0.5 * n()) * (t / d) ** 2)


def impact():  # cinematic hit: noise crack + sub
    n = Noise(0.3)
    return render(1.8, lambda t: n() * math.exp(-18 * t) + math.sin(sweep_phase(t, 90, 38, 5)) * math.exp(-1.8 * t))


def click():
    n = Noise(0.0)
    return render(0.03, lambda t: n() * math.exp(-200 * t))


def error_buzz():
    return render(0.5, lambda t: (1 if math.sin(2 * math.pi * 110 * t) > 0 else -1) * 0.5 * (1 if t < 0.45 else 0))


def sad_trombone():  # "wah wah wah waaah"
    notes = [(293.7, 0.45), (277.2, 0.45), (261.6, 0.45), (246.9, 1.4)]
    out = []
    for i, (f, d) in enumerate(notes):
        last = i == len(notes) - 1
        out += render(d, lambda t, f=f, d=d, last=last: saw(
            2 * math.pi * f * t + (2.2 * math.sin(2 * math.pi * 5.5 * t) * min(1, t * 2) if last else 0))
            * min(1, t * 25) * min(1, (d - t) * 8))
    return out


def glitch():
    out = []
    while len(out) < SR * 0.6:
        f = random.choice([180, 400, 900, 1600, 3000])
        seg = random.uniform(0.015, 0.06)
        out += render(seg, lambda t, f=f: (1 if math.sin(2 * math.pi * f * t) > 0 else -1) * random.choice([0.2, 1]))
    return out


def tick_tock():  # suspense clock, 2 seconds
    out = []
    for i in range(4):
        f = 2500 if i % 2 == 0 else 1900
        hit = render(0.04, lambda t, f=f: math.sin(2 * math.pi * f * t) * math.exp(-120 * t))
        out += hit + [0.0] * int(SR * 0.46)
    return out


SOUNDS = {
    "boom": (boom, "aecho=0.8:0.6:60:0.3"),
    "whoosh": (whoosh, "highpass=f=200,lowpass=f=6000"),
    "swipe": (swipe, "highpass=f=800"),
    "pop": (pop, ""),
    "ding": (ding, "aecho=0.8:0.5:80:0.25"),
    "riser": (riser, "highpass=f=80"),
    "impact": (impact, "aecho=0.8:0.7:90|180:0.35|0.2"),
    "click": (click, "highpass=f=1500"),
    "error_buzz": (error_buzz, "lowpass=f=3000"),
    "sad_trombone": (sad_trombone, "lowpass=f=4000,aecho=0.8:0.4:50:0.2"),
    "glitch": (glitch, "lowpass=f=7000"),
    "tick_tock": (tick_tock, ""),
}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (fn, post) in SOUNDS.items():
        write(name, fn(), post)
