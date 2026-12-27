#!/usr/bin/env python3
"""Step 1: decide the cuts. usage: cut.py edits/NAME.json raw.mp4 workdir  -> workdir/cuts.json, workdir/voice.wav

Keeps the hand-picked ranges in the edit file, in that order, and tightens long pauses.
All cut points sit on 30 fps frame boundaries so picture and sound stay locked.
"""
import json, subprocess, sys
import numpy as np

FPS, SR = 30, 48000
QUIET_DB, TAIL, LEAD = -38, 0.11, 0.09
edit = json.load(open(sys.argv[1])); MAX_PAUSE = edit["max_pause"]
raw, work = sys.argv[2:4]
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", raw, "-vn", "-ac", "1", "-ar", str(SR),
    "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
hop = SR // 100
db = np.array([20 * np.log10(np.sqrt((x[i:i+hop] ** 2).mean()) + 1e-6) for i in range(0, len(x) - hop, hop)])

remove = []
i = 0
while i < len(db):
    j = i
    while j < len(db) and db[j] < QUIET_DB: j += 1
    if (j - i) / 100 > MAX_PAUSE: remove.append((i / 100 + TAIL, j / 100 - LEAD))
    i = j + 1
remove.sort()
keep = []
for start, end in edit["keep"]:
    pos = start
    for a, b in remove + [(end, end)]:
        if b <= start or a > end: continue
        if a > pos: keep.append((round(pos * FPS), round(a * FPS)))
        pos = max(pos, b)
keep = [k for k in keep if k[1] - k[0] >= 4]

fade = int(.008 * SR); out = []
for a, b in keep:
    s = x[a * SR // FPS: b * SR // FPS].copy()
    r = np.linspace(0, 1, fade); s[:fade] *= r; s[-fade:] *= r[::-1]
    out.append(s)
out.append(np.zeros(int(edit["hold"] * SR), np.float32))   # silence under the end card
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
    "-af", "highpass=f=75,afftdn=nr=8:nf=-50,acompressor=threshold=-24dB:ratio=3:attack=8:release=160:makeup=6,"
           "loudnorm=I=-14:TP=-1.5:LRA=7", "-ar", str(SR), f"{work}/voice.wav"],
    input=np.concatenate(out).astype(np.float32).tobytes(), check=True)
json.dump(keep, open(f"{work}/cuts.json", "w"))
print(len(keep), "segments,", sum(b - a for a, b in keep) / FPS, "s")
