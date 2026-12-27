#!/usr/bin/env python3
"""Step 4: cut + reframe the raw clip, lay the overlay on top, add the voice.
usage: render.py raw.mp4 workdir out.mp4 [--stills frame,frame,...]"""
import json, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import cv2, numpy as np
FPS, W, H = 30, 1080, 1920
FLYER = [(11.5, 17.1), (33.1, 38.2), (89.6, 94.9)]     # keep in sync with the overlay page
raw, work, out = sys.argv[1:4]
cuts = json.load(open(f"{work}/cuts.json")); idx = json.load(open(f"{work}/ov/index.json"))
src = [f for a, b in cuts for f in range(a, b)]
# Alternate a gentle punch-in at cuts (at most every 3 s) so the jumps read as camera changes.
punch, z, since, prev = [], 0, 0, None
for f in src:
    if prev is not None and f != prev + 1 and since > 3 * FPS: z, since = 1 - z, 0
    punch.append(z); since += 1; prev = f
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def matrix(i):
    t = i / FPS; e = max(ease((t - a + .15) / .5) * ease((b + .25 - t) / .5) for a, b in FLYER)
    s = 1 + .07 * punch[i]; x, y = 560 * (1 - s), 1100 * (1 - s)        # zoom about the face
    s2 = 1.17; x2, y2 = W * (1 - s2), 0                                  # flyer up: slide left and down
    s, x, y = s + (s2 - s) * e, x + (x2 - x) * e, y + (y2 - y) * e
    return np.float32([[s * 1.5, 0, x], [0, s * 1.5, y]])
def compose(i, frame):
    im = cv2.warpAffine(frame, matrix(i), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    ov = cv2.imread(f"{work}/ov/{idx[str(i)]}", cv2.IMREAD_UNCHANGED)
    a = cv2.merge([ov[..., 3]] * 3)
    return cv2.add(cv2.multiply(im, 255 - a, scale=1 / 255), cv2.multiply(ov[..., :3], a, scale=1 / 255))
def reader(first):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(max(0, first / FPS - 1)), "-copyts", "-i", raw, "-vf",
        f"fps={FPS}:start_time={first / FPS}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
def grab(p): return np.frombuffer(p.stdout.read(720 * 1280 * 3), np.uint8).reshape(1280, 720, 3)
def chunk(k, a, b):
    cv2.setNumThreads(1)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-threads", "1",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        f"{work}/part{k}.mp4"], stdin=subprocess.PIPE)
    p, pos = reader(src[a]), src[a]
    for i in range(a, b):
        while pos <= src[i]: fr = grab(p); pos += 1
        enc.stdin.write(compose(i, fr).tobytes())
    enc.stdin.close(); p.kill()
    if enc.wait(): raise RuntimeError("encode failed")
if __name__ == "__main__":
    if "--stills" in sys.argv:
        for i in map(int, sys.argv[-1].split(",")): cv2.imwrite(f"{work}/still{i}.jpg", compose(i, grab(reader(src[i]))))
        sys.exit()
    n = len(src); e = [n * k // 4 for k in range(5)]
    with ProcessPoolExecutor(4) as ex: list(ex.map(chunk, range(4), e, e[1:]))
    open(f"{work}/parts.txt", "w").write("".join(f"file 'part{k}.mp4'\n" for k in range(4)))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", f"{work}/parts.txt", "-i", f"{work}/voice.wav", "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
    print("wrote", out)
