#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_sounds.py - make short key sounds (WAV) for a custom keyboard.

  python3 make_sounds.py <folder> [kind ...]

kinds: click soft pop blip thock (all of them when none is given)
Each kind makes two files: <kind>-down.wav (the press) and <kind>-up.wav (the release).

The sounds are made from numbers here (no recordings), so they are yours to use.
They are 16-bit PCM, mono, 44100 Hz, under 0.1 second: the form Unlim plays.
Only the Python standard library is used. The same command always makes the same files.
"""

import math
import os
import struct
import sys

RATE = 44100


class Noise(object):
    """The same white noise every time (a small linear congruential generator)."""

    def __init__(self, seed):
        self.s = seed & 0xffffffff

    def next(self):
        self.s = (1664525 * self.s + 1013904223) & 0xffffffff
        return self.s / 2147483648.0 - 1.0


def env(t, attack, decay):
    """A fast rise and an exponential fall."""
    if t < attack:
        return t / attack
    return math.exp(-(t - attack) / decay)


def render(length, voice):
    n = int(RATE * length)
    out = []
    for i in range(n):
        t = i / RATE
        out.append(voice(t))
    # a short fade at the very end, so nothing clicks when the sound stops
    fade = min(64, n)
    for i in range(fade):
        out[n - fade + i] *= (fade - i) / fade
    return out


def lowpass(samples, a):
    y = 0.0
    out = []
    for x in samples:
        y += a * (x - y)
        out.append(y)
    return out


def click_down():
    nz = Noise(11)
    noise = lowpass([nz.next() for _ in range(int(RATE * 0.06))], 0.55)

    def v(t):
        i = int(t * RATE)
        tick = 0.55 * math.sin(2 * math.pi * 3200 * t) * env(t, 0.0004, 0.004)
        body = 0.45 * math.sin(2 * math.pi * 190 * t) * env(t, 0.001, 0.018)
        hiss = 0.35 * (noise[i] if i < len(noise) else 0) * env(t, 0.0003, 0.006)
        return tick + body + hiss
    return render(0.06, v)


def click_up():
    nz = Noise(23)
    noise = lowpass([nz.next() for _ in range(int(RATE * 0.04))], 0.6)

    def v(t):
        i = int(t * RATE)
        tick = 0.35 * math.sin(2 * math.pi * 4100 * t) * env(t, 0.0003, 0.003)
        hiss = 0.22 * (noise[i] if i < len(noise) else 0) * env(t, 0.0002, 0.004)
        return tick + hiss
    return render(0.04, v)


def soft_down():
    def v(t):
        return 0.5 * math.sin(2 * math.pi * 880 * t) * env(t, 0.002, 0.016) + 0.2 * math.sin(2 * math.pi * 1760 * t) * env(t, 0.001, 0.006)
    return render(0.07, v)


def soft_up():
    def v(t):
        return 0.28 * math.sin(2 * math.pi * 1320 * t) * env(t, 0.002, 0.010)
    return render(0.05, v)


def pop_down():
    def v(t):
        # the pitch slides from 420 Hz up to 1320 Hz in 30 ms (the phase is the sum of the pitch over time)
        phase = 2 * math.pi * (420 * t + 900 * (t * t / 0.06 if t < 0.03 else 0.015 + (t - 0.03)))
        return 0.55 * math.sin(phase) * env(t, 0.002, 0.02)
    return render(0.08, v)


def pop_up():
    def v(t):
        phase = 2 * math.pi * (1300 * t + 1500 * t * t)
        return 0.3 * math.sin(phase) * env(t, 0.001, 0.008)
    return render(0.04, v)


def square(freq, t):
    return 1.0 if math.sin(2 * math.pi * freq * t) >= 0 else -1.0


def blip_down():
    def v(t):
        f = 880 if t < 0.025 else 1320
        return 0.22 * square(f, t) * (1.0 if t < 0.05 else max(0.0, 1 - (t - 0.05) / 0.02))
    return render(0.07, v)


def blip_up():
    def v(t):
        return 0.14 * square(660, t) * (1.0 if t < 0.02 else max(0.0, 1 - (t - 0.02) / 0.01))
    return render(0.035, v)


def thock_down():
    nz = Noise(37)
    noise = lowpass([nz.next() for _ in range(int(RATE * 0.09))], 0.25)

    def v(t):
        i = int(t * RATE)
        body = 0.6 * math.sin(2 * math.pi * 120 * t) * env(t, 0.002, 0.03)
        knock = 0.35 * (noise[i] if i < len(noise) else 0) * env(t, 0.0005, 0.012)
        return body + knock
    return render(0.09, v)


def thock_up():
    def v(t):
        return 0.3 * math.sin(2 * math.pi * 210 * t) * env(t, 0.001, 0.012)
    return render(0.05, v)


KINDS = {"click": (click_down, click_up), "soft": (soft_down, soft_up), "pop": (pop_down, pop_up),
         "blip": (blip_down, blip_up), "thock": (thock_down, thock_up)}


def wav_bytes(samples):
    peak = max(1e-9, max(abs(s) for s in samples))
    scale = min(1.0, 0.95 / peak)
    pcm = b"".join(struct.pack("<h", int(round(max(-1.0, min(1.0, s * scale)) * 32767))) for s in samples)
    fmt = struct.pack("<HHIIHH", 1, 1, RATE, RATE * 2, 2, 16)
    body = b"WAVE" + b"fmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", len(pcm)) + pcm
    return b"RIFF" + struct.pack("<I", len(body)) + body


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if len(argv) >= 2 else 2
    folder = argv[1]
    kinds = argv[2:] or sorted(KINDS)
    for k in kinds:
        if k not in KINDS:
            print("unknown kind: %s (kinds: %s)" % (k, " ".join(sorted(KINDS))))
            return 2
    os.makedirs(folder, exist_ok=True)
    for k in kinds:
        for part, make in zip(("down", "up"), KINDS[k]):
            path = os.path.join(folder, "%s-%s.wav" % (k, part))
            with open(path, "wb") as f:
                f.write(wav_bytes(make()))
            print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
