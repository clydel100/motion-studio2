"""Edit a locked-off talking-head clip into a captioned vertical short.

Usage: python3 scripts/edit-talking-head.py WORKDIR [--still T OUT.png ...]
WORKDIR holds raw.mp4, matte.mkv (person alpha), words.json ([start,end,word,p])
and sil.txt (ffmpeg silencedetect output). Writes WORKDIR/final.mp4.
"""
import json, os, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.abspath(sys.argv[1])
FPS, SW, SH, W, H = 25, 720, 1280, 1080, 1920
BLUE, GOLD, IVORY = (18, 63, 112), (255, 223, 98), (248, 246, 239)
TITLE = ["IS THAT GOD", "OR JUST YOU?"]
CTA = ("COMMENT", "“SPEAK, LORD”", "if you’re ready to hear His voice")
CTA_LEN, ZOOM, ANCHOR = 4.6, 1.08, (360, 205)     # zoom anchor = top of the head
BLACK, REG = f"{ROOT}/fonts/Lato-Black.ttf", f"{ROOT}/fonts/Lato-Regular.ttf"

# ---------- timeline ----------
txt = open(f"{D}/sil.txt").read()
sil = list(zip(map(float, re.findall(r"start: ([\d.]+)", txt)), map(float, re.findall(r"end: ([\d.]+)", txt))))
words = [list(w[:3]) for w in json.load(open(f"{D}/words.json"))]
SPEECH_END = sil[-1][0]
fr = lambda t: round(t * FPS)
segs, start = [], fr(sil[0][1] - 0.12)
for a, b in sil[1:-1]:
    keep = 0.34 if b - a > 0.7 else 0.24
    c0, c1 = fr(a + keep / 2), fr(b - keep / 2)
    if c1 - c0 >= 3 and (c0 - start) / FPS >= 1.3:
        segs.append((start, c0)); start = c1
RAW_N = 1531
segs.append((start, RAW_N))
src, zoom = [], []
for i, (a, b) in enumerate(segs):
    src += range(a, b); zoom += [ZOOM if i % 2 else 1.0] * (b - a)
def out_t(t):
    n = 0
    for a, b in segs:
        if t * FPS < a: return n / FPS
        if t * FPS < b: return (n + t * FPS - a) / FPS
        n += b - a
    return n / FPS
T_END = out_t(SPEECH_END)
N = fr(T_END + CTA_LEN)
src += [src[-1]] * (N - len(src)); zoom += [zoom[-1]] * (N - len(zoom)); src, zoom = src[:N], zoom[:N]

# ---------- captions ----------
for w in words:
    for a, b in sil:
        if a - 0.12 <= w[0] < b < w[1] + 0.01: w[0] = b - 0.04
        elif w[0] < a < w[1] <= b + 0.05: w[1] = a
groups, cur = [], []
for i, w in enumerate(words):
    cur.append(w)
    gap = words[i + 1][0] - w[1] if i + 1 < len(words) else 9
    chars = len(" ".join(x[2] for x in cur))
    nxt = len(words[i + 1][2]) if i + 1 < len(words) else 0
    if w[2][-1] in ".,?" or gap > 0.3 or len(cur) == 4 or chars + nxt > 14:
        groups.append(cur); cur = []
caps = []
for i, g in enumerate(groups):
    s = out_t(g[0][0])
    e = min(out_t(g[-1][1]) + 0.3, out_t(groups[i + 1][0][0]) if i + 1 < len(groups) else T_END + 0.1)
    caps.append((s, e, [w[2].strip(".,").replace("'", "’").upper() for w in g], [out_t(w[0]) for w in g]))

# ---------- drawing ----------
def font(p, s): return ImageFont.truetype(p, s)
def finish(im, blur=10, dy=8, alpha=0.6):
    """Add a soft drop shadow; return float premultiplied rgb + alpha."""
    a = im.getchannel("A")
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.paste((8, 20, 40, 255), (0, dy), a.point(lambda v: int(v * alpha)))
    out = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)), im)
    x = np.asarray(out).astype(np.float32) / 255
    return np.dstack([x[..., :3] * x[..., 3:], x[..., 3]])
def text_img(s, f, fill, stroke, pad=40):
    l, t, r, b = f.getbbox(s, stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - l, pad - t), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=BLUE)
    return im
def fit(s, path, width):
    return font(path, int(200 * width / font(path, 200).getlength(s)))
TITLE_L = [(finish(text_img(TITLE[0], fit(TITLE[0], BLACK, 830), IVORY, 11)), 164),
           (finish(text_img(TITLE[1], fit(TITLE[1], BLACK, 960), GOLD, 13)), 314)]
_cap = {}
def cap_img(ws, act):
    k = (tuple(ws), act)
    if k not in _cap:
        s = " ".join(ws); f = font(BLACK, 122)
        if f.getlength(s) > 930: f = fit(s, BLACK, 930)
        im = Image.new("RGBA", (W, 260), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        x0 = x = (W - f.getlength(s)) / 2
        d.text((x, 130), s, font=f, anchor="lm", fill=IVORY, stroke_width=13, stroke_fill=(10, 24, 46))
        for i, w in enumerate(ws):
            d.text((x, 130), w, font=f, anchor="lm", fill=GOLD if i == act else IVORY)
            x += f.getlength(w + " ")
        _cap.clear(); _cap[k] = finish(im)
    return _cap[k]
def cta_img():
    im = Image.new("RGBA", (1000, 480), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 40, 960, 440), 44, fill=BLUE + (255,), outline=GOLD, width=7)
    d.text((500, 118), CTA[0], font=font(BLACK, 76), anchor="mm", fill=IVORY)
    d.text((500, 236), CTA[1], font=fit(CTA[1], BLACK, 800), anchor="mm", fill=GOLD)
    d.text((500, 362), CTA[2], font=font(BLACK, 46), anchor="mm", fill=IVORY)
    return finish(im, 18, 12)
CTA_L = cta_img()
def back(x):                                      # ease-out with a small overshoot
    x = min(max(x, 0), 1) - 1
    return 1 + 2.4 * x**3 + 1.4 * x**2
def over(fr_, layer, cx, cy, sc=1.0, op=1.0, mask=None):
    if op <= 0 or sc <= 0.02: return
    if abs(sc - 1) > 1e-3:
        layer = cv2.resize(layer, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA if sc < 1 else cv2.INTER_LINEAR)
    h, w = layer.shape[:2]; x, y = int(round(cx - w / 2)), int(round(cy - h / 2))
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    L = layer[y0 - y:y1 - y, x0 - x:x1 - x] * op
    if mask is not None: L = L * (1 - mask[y0:y1, x0:x1, None])
    roi = fr_[y0:y1, x0:x1]
    roi[:] = np.clip(roi * (1 - L[..., 3:]) + L[..., :3] * 255, 0, 255).astype(np.uint8)
def compose(n, rgb, matte):
    t = n / FPS
    p = max(0, (t - T_END) / CTA_LEN)
    z = zoom[n] * (1 + 0.05 * p * p * (3 - 2 * p)); k = W / SW * z
    ax, ay = ANCHOR
    M = np.float32([[k, 0, ax * W / SW - ax * k], [0, k, ay * W / SW - ay * k]])
    f = cv2.warpAffine(rgb, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    f = cv2.addWeighted(f, 1.35, cv2.GaussianBlur(f, (0, 0), 1.6), -0.35, 0)
    m = cv2.warpAffine(matte, M, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32) / 255
    for i, (L, cy) in enumerate(TITLE_L):         # rises from behind the head, then stays
        q = back((t - 0.12 - 0.14 * i) / 0.45)
        if t > 0.12 + 0.14 * i: over(f, L, W / 2, cy + (1 - q) * 260, 0.35 + 0.65 * q, 1, m)
    for s, e, ws, ts in caps:
        if s <= t < e:
            act = max([i for i, x in enumerate(ts) if x <= t + 0.02] or [0])
            over(f, cap_img(ws, act), W / 2, 1300, 0.86 + 0.14 * back((t - s) / 0.18))
    c = t - T_END - 0.25
    if c > 0: over(f, CTA_L, W / 2, 1290, 0.5 + 0.5 * back(c / 0.4), min(1, c / 0.12))
    return f
def reader(name, pix, ch, first):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", f"{D}/{name}", "-vf", f"trim=start_frame={first},setpts=PTS-STARTPTS",
                          "-f", "rawvideo", "-pix_fmt", pix, "-"], stdout=subprocess.PIPE)
    size, i, last = SW * SH * ch, first - 1, None
    def get(k):
        nonlocal i, last
        while i < k:
            b = p.stdout.read(size)
            if len(b) < size: break
            i += 1; last = b
        a = np.frombuffer(last, np.uint8)
        return a.reshape(SH, SW, ch) if ch > 1 else a.reshape(SH, SW)
    return get, p
def chunk(a):
    i, n0, n1 = a; cv2.setNumThreads(1)
    r, p1 = reader("raw.mp4", "rgb24", 3, src[n0]); m, p2 = reader("matte.mkv", "gray", 1, src[n0])
    w = subprocess.Popen(f"ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s {W}x{H} -r {FPS} -i - -vf scale=out_color_matrix=bt709:out_range=tv "
                         f"-c:v libx264 -preset fast -crf 17 -threads 1 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 {D}/part{i}.mp4".split(), stdin=subprocess.PIPE)
    for n in range(n0, n1): w.stdin.write(compose(n, r(src[n]), m(src[n])).tobytes())
    w.stdin.close(); assert w.wait() == 0; p1.kill(); p2.kill()
def still(t, out):
    n = min(fr(t), N - 1); r, p1 = reader("raw.mp4", "rgb24", 3, src[n]); m, p2 = reader("matte.mkv", "gray", 1, src[n])
    Image.fromarray(compose(n, r(src[n]), m(src[n]))).save(out); p1.kill(); p2.kill()
def audio():
    sr = 48000; spf = sr // FPS
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f"{D}/raw.mp4", "-ar", str(sr), "-ac", "2", "-f", "f32le", "-"], capture_output=True).stdout, np.float32).reshape(-1, 2)
    fade = np.linspace(0, 1, sr // 100)[:, None]; parts = []
    for a, b in segs:
        s = x[a * spf:b * spf].copy(); s[:len(fade)] *= fade; s[-len(fade):] *= fade[::-1]; parts.append(s)
    y = np.concatenate(parts); y = np.vstack([y, np.zeros((max(0, N * spf - len(y)), 2), np.float32)])[:N * spf]
    y.astype(np.float32).tofile(f"{D}/voice.f32")
    raw = ["-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", f"{D}/voice.f32"]
    q = subprocess.run(["ffmpeg", "-hide_banner", *raw, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    j = json.loads(q[q.rindex("{"):q.rindex("}") + 1])
    ln = (f"loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}")
    ml = CTA_LEN + 1.2; delay = int((N / FPS - ml) * 1000)   # the score's own ending lands on the last frame
    fc = (f"[0:a]{ln},aresample={sr}[v];[1:a]atrim=start={15 - ml},asetpts=PTS-STARTPTS,aresample={sr},aformat=channel_layouts=stereo,"
          f"afade=t=in:d=1.6,volume=0.55,adelay={delay}:all=1[m];[v][m]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.84:level=0[a]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *raw, "-i", f"{ROOT}/audio/devotional-score.wav", "-filter_complex", fc, "-map", "[a]", f"{D}/mix.wav"], check=True)

if __name__ == "__main__":
    print(f"{len(segs)} segments, speech ends {T_END:.2f}s, total {N/FPS:.2f}s")
    if "--still" in sys.argv:
        a = sys.argv[3:]
        for t, o in zip(a[::2], a[1::2]): still(float(t), o)
        sys.exit()
    for c in caps: print(f"{c[0]:.2f}-{c[1]:.2f}", " ".join(c[2]))
    k = 4; e = [N * i // k for i in range(k + 1)]
    with ProcessPoolExecutor(k + 1) as ex:
        A = ex.submit(audio); list(ex.map(chunk, [(i, e[i], e[i + 1]) for i in range(k)])); A.result()
    open(f"{D}/parts.txt", "w").write("".join(f"file part{i}.mp4\n" for i in range(k)))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", f"{D}/parts.txt", "-i", f"{D}/mix.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", f"{D}/final.mp4"], check=True)
