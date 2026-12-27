#!/usr/bin/env python3
"""Step 1: decide the cuts. usage: cut.py raw.mp4 workdir  -> workdir/cuts.json, workdir/voice.wav

Removes the hand-picked fillers/false starts below and tightens pauses.
All cut points sit on 30 fps frame boundaries so picture and sound stay locked.
"""
import json, subprocess, sys
import numpy as np

FPS, SR = 30, 48000
START, END = 1.55, 110.60
FILLERS = [            # seconds in the raw clip
    (28.20, 28.80),    # "um"
    (37.27, 37.74),    # "up again,"
    (58.30, 59.36),    # "And so if"
    (61.98, 62.52),    # "and so"
    (64.25, 65.01),    # "in-vite the-" (false start)
    (66.60, 67.66),    # "It is going to-" (false start)
    (82.72, 83.50),    # "okay"
]
QUIET_DB, MAX_PAUSE, TAIL, LEAD = -38, 0.28, 0.11, 0.09

raw, work = sys.argv[1:3]
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", raw, "-vn", "-ac", "1", "-ar", str(SR),
    "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
hop = SR // 100
db = np.array([20 * np.log10(np.sqrt((x[i:i+hop] ** 2).mean()) + 1e-6) for i in range(0, len(x) - hop, hop)])

remove = [(0, START), (END, len(x) / SR)] + FILLERS
i = 0
while i < len(db):
    j = i
    while j < len(db) and db[j] < QUIET_DB: j += 1
    if (j - i) / 100 > MAX_PAUSE: remove.append((i / 100 + TAIL, j / 100 - LEAD))
    i = j + 1
remove.sort()
keep, pos = [], 0.0
for a, b in remove:
    if a > pos: keep.append((round(pos * FPS), round(a * FPS)))
    pos = max(pos, b)
keep = [k for k in keep if k[1] - k[0] >= 4]

fade = int(.008 * SR); out = []
for a, b in keep:
    s = x[a * SR // FPS: b * SR // FPS].copy()
    r = np.linspace(0, 1, fade); s[:fade] *= r; s[-fade:] *= r[::-1]
    out.append(s)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
    "-af", "highpass=f=75,afftdn=nr=8:nf=-50,acompressor=threshold=-24dB:ratio=3:attack=8:release=160:makeup=6,"
           "loudnorm=I=-14:TP=-1.5:LRA=7", "-ar", str(SR), f"{work}/voice.wav"],
    input=np.concatenate(out).astype(np.float32).tobytes(), check=True)
json.dump(keep, open(f"{work}/cuts.json", "w"))
print(len(keep), "segments,", sum(b - a for a, b in keep) / FPS, "s")
