#!/usr/bin/env python3
"""popup-reels: turn a talking-head clip into a split-screen reel with pop-ups.

  reel.py prep  VIDEO --name NAME [--model base.en]   transcribe, extract frames, find the face
  reel.py words NAME                                  print the transcript with times
  reel.py build NAME                                  read reels/NAME.json, resolve timing, cut out speaker, mix sound
  reel.py render NAME [--stills 1.5,8,20] [--range 0-10]

Run from the project folder. Working files go to work/NAME (not committed), videos to out/.
"""
import argparse, json, math, os, re, shutil, subprocess, sys, wave
from pathlib import Path

CACHE = Path(os.environ.get("POPUP_REELS_CACHE", Path.home() / ".cache/popup-reels"))
VENV = CACHE / "venv/bin/python"
if VENV.exists() and Path(sys.prefix) != CACHE / "venv":
    os.execv(str(VENV), [str(VENV), *sys.argv])

import numpy as np

SKILL = Path(__file__).resolve().parent.parent
ROOT = Path.cwd()
W, H, FPS, SR = 1080, 1920, 30, 48000


def sh(*a):
    subprocess.run([str(x) for x in a], check=True)


def die(msg):
    sys.exit(f"ERROR: {msg}")


def load(p):
    try:
        return json.loads(Path(p).read_text())
    except FileNotFoundError:
        die(f"{p} not found")
    except json.JSONDecodeError as e:
        die(f"{p} is not valid JSON: {e}")


# ---------- speaker cut-out ----------
class Matte:
    """MODNet draws crisp edges; Google's selfie segmenter decides what is actually the person,
    so a face or animal in a virtual background is not cut out along with the speaker."""

    def __init__(self):
        import onnxruntime as ort
        from ai_edge_litert.interpreter import Interpreter
        self.s = ort.InferenceSession(str(CACHE / "models/modnet.onnx"), providers=["CPUExecutionProvider"])
        self.inp = self.s.get_inputs()[0].name
        self.t = Interpreter(str(CACHE / "models/selfie.tflite"), num_threads=4)
        self.t.allocate_tensors()

    def classes(self, im):
        """Per-pixel odds, 256x256: background, hair, body skin, face skin, clothes, other."""
        from PIL import Image
        self.t.set_tensor(self.t.get_input_details()[0]["index"], np.asarray(im.resize((256, 256), Image.BILINEAR), np.float32)[None] / 255)
        self.t.invoke()
        r = self.t.get_tensor(self.t.get_output_details()[0]["index"])[0]
        e = np.exp(r - r.max(-1, keepdims=True))
        return e / e.sum(-1, keepdims=True)

    def __call__(self, path, chin=None):
        from PIL import Image, ImageDraw, ImageFilter
        im = Image.open(path).convert("RGB")
        x = (np.asarray(im.resize((384, 672), Image.BILINEAR), np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]
        fine = self.s.run(None, {self.inp: x})[0][0, 0]
        c = self.classes(im)
        g = np.clip((1 - c[..., 0] - .45) / .35, 0, 1)
        ys, xs = np.where(c[..., 3] > .6)
        if len(ys) > 40:  # keep only the shape joined to the face, not other shapes in the background
            blob = Image.fromarray(((g > .2) * 255).astype(np.uint8)).copy()  # floodfill needs a writable image
            k = np.argsort(np.abs(ys - np.median(ys)) + np.abs(xs - np.median(xs)))[0]
            ImageDraw.floodfill(blob, (int(xs[k]), int(ys[k])), 128)
            g = np.where(np.asarray(blob) == 128, g, 0)
        if chin:  # below the chin the crisp matte is reliable on its own, and the segmenter gets blocky
            g = np.maximum(g, np.clip((np.arange(256) - chin * 256 / H) / 6, 0, 1)[:, None])
        g = Image.fromarray((g * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).resize((384, 672), Image.BICUBIC)
        return np.minimum(fine, np.asarray(g, np.float32) / 255)


def find_head(work, n):
    """Typical head box in 1080x1920 pixels, from the face and hair areas."""
    from PIL import Image
    m, got = Matte(), []
    for i in np.linspace(1, n, 12).astype(int):
        c = m.classes(Image.open(work / f"frames/{i:05d}.jpg").convert("RGB"))
        face = c[..., 3] > .5
        ys, xs = np.where(face.sum(1) > 6)[0], np.where(face.sum(0) > 6)[0]
        if len(ys) < 8 or len(xs) < 8:
            continue
        x0, x1 = xs[0], xs[-1]
        hair = np.where((c[:ys[-1], x0:x1, 1] > .5).sum(1) > (x1 - x0) * .25)[0]
        top = min(ys[0], hair[0]) if len(hair) and ys[0] - hair[0] < 60 else ys[0]
        got.append((top, ys[-1], (x0 + x1) / 2, x1 - x0))
    if not got:
        print("No face found; assuming a centered speaker. Set \"head\" in the plan if framing is off.")
        return dict(top=520, bottom=1150, cx=540, w=430)
    t, b, cx, w = np.median(np.array(got), 0)
    return dict(top=float(t * H / 256), bottom=float(b * H / 256), cx=float(cx * W / 256), w=float(w * W / 256))


# ---------- prep ----------
def prep(a):
    src, work = Path(a.video), ROOT / "work" / a.name
    if not src.exists():
        die(f"{src} not found")
    shutil.rmtree(work, ignore_errors=True)
    (work / "frames").mkdir(parents=True)
    vf = f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf", vf, "-q:v", "2", work / "frames/%05d.jpg")
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vn", "-ac", "1", "-ar", SR, work / "voice.wav")
    n = len(list((work / "frames").glob("*.jpg")))
    from faster_whisper import WhisperModel
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(work / "voice.wav"), "-ar", "16000", "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    segs, _ = WhisperModel(a.model, device="cpu", compute_type="int8").transcribe(
        np.frombuffer(raw, np.float32), word_timestamps=True, vad_filter=True)
    words = [dict(text=w.word.strip(), start=round(w.start, 3), end=round(w.end, 3)) for s in segs for w in s.words]
    words = join_hyphens(words)
    (work / "words.json").write_text(json.dumps(words, indent=0))
    head = find_head(work, n)
    (work / "meta.json").write_text(json.dumps(dict(frames=n, duration=n / FPS, head=head)))
    print(f"{n} frames, {n / FPS:.1f}s. Head: { {k: round(v) for k, v in head.items()} }")
    show_words(words)


def join_hyphens(words):
    """Whisper splits "step-by-step" into "step", "-by", "-step"; put such words back together."""
    out = []
    for w in words:
        if w["text"].startswith("-") and len(w["text"]) > 1 and out:
            out[-1].update(text=out[-1]["text"] + w["text"], end=w["end"])
        else:
            out.append(dict(w))
    return out


def show_words(words):
    line, t0 = [], None
    for i, w in enumerate(words):
        t0 = w["start"] if t0 is None else t0
        line.append(w["text"])
        if re.search(r"[.?!]$", w["text"]) or len(line) >= 14 or i == len(words) - 1:
            print(f"{t0:6.2f}  {' '.join(line)}")
            line, t0 = [], None


# ---------- timing ----------
norm = lambda s: re.sub(r"[^a-z0-9']", "", s.lower().replace("’", "'"))


class Clock:
    def __init__(self, words, dur):
        self.words, self.dur = words, dur
        self.toks = [norm(w["text"]) for w in words]

    def find(self, phrase, lo, hi, where):
        want = [x for x in map(norm, phrase.split()) if x]
        for i in range(len(self.toks) - len(want) + 1):
            s = self.words[i]["start"]
            if s >= lo - 0.05 and s < hi and self.toks[i:i + len(want)] == want:
                return s
        said = " ".join(w["text"] for w in self.words if lo - 0.05 <= w["start"] < hi)
        die(f'{where}: the words "{phrase}" are not spoken between {lo:.1f}s and {hi:.1f}s.\n  Spoken there: {said}')

    def at(self, v, lo, hi, where):
        if isinstance(v, (int, float)):
            t = float(v)
        elif re.fullmatch(r"\+\d+(\.\d+)?", v):
            t = lo + float(v)
        else:
            t = max(lo, self.find(v, lo, hi, where) - 0.08)
        if not lo - 0.01 <= t <= hi:
            die(f"{where}: time {t:.2f}s is outside its scene ({lo:.2f}-{hi:.2f}s)")
        return round(t, 3)


SOUND = dict(hero="pop", pills="tick", rows="tick", progress="rise", tile="pop", chat="pop", flip="flap", checklist="tick",
             hub="tick", notifications="ding", media="whoosh", stat="rise", title="hit", carousel="whoosh", orbit="whoosh",
             comment="type", broll="whoosh", button="pop")
SPLIT = {"hero", "pills", "rows", "progress", "tile", "chat", "flip", "checklist", "hub", "notifications", "media", "stat"}
FULL = {"title", "carousel", "orbit", "comment", "broll", "button"}


def resolve(plan, words, dur):
    clk, sfx, scenes = Clock(words, dur), [], plan.get("scenes") or die("plan has no scenes")
    lo = 0.0
    for i, s in enumerate(scenes):
        s["t0"] = 0.0 if i == 0 else clk.at(s["start"] if "start" in s else die(f"scene {i + 1} needs a start"), lo, dur, f"scene {i + 1}")
        lo = s["t0"] + 0.01
    for i, s in enumerate(scenes):
        s["t1"] = scenes[i + 1]["t0"] if i + 1 < len(scenes) else dur
        where = f"scene {i + 1}"
        if s.get("layout") not in ("split", "full"):
            die(f'{where}: layout must be "split" or "full"')
        if i:
            sfx.append(("whoosh", s["t0"] - 0.15))
        ok = SPLIT if s["layout"] == "split" else FULL
        cur = s["t0"]
        for j, c in enumerate(s.get("popups", [])):
            w = f"{where}, popup {j + 1} ({c.get('type')})"
            if c.get("type") not in ok:
                die(f"{w}: not available in a {s['layout']} scene. Choose from: {', '.join(sorted(ok))}")
            c["t"] = clk.at(c["at"], s["t0"], s["t1"], w) if "at" in c else min(cur + 0.4, s["t1"])
            c["tEnd"] = clk.at(c["until"], c["t"], s["t1"], w + " until") if "until" in c else s["t1"]
            sfx.append((SOUND[c["type"]], c["t"]))
            prev = c["t"]
            for k, it in enumerate(c.get("items", [])):
                if isinstance(it, str):
                    it = c["items"][k] = dict(text=it)
                it["t"] = clk.at(it["at"], s["t0"], s["t1"], f"{w}, item {k + 1}") if "at" in it else min(prev + 0.3, s["t1"])
                if "check" in it:
                    it["tCheck"] = clk.at(it["check"], it["t"], s["t1"], f"{w}, item {k + 1} check")
                    sfx.append(("ding", it["tCheck"]))
                if it["t"] > c["t"] + 0.15:
                    sfx.append((SOUND[c["type"]], it["t"]))
                prev = it["t"]
            for key in ("done", "turn"):
                if key in c:
                    c["t" + key.title()] = clk.at(c[key], c["t"], s["t1"], f"{w} {key}")
                    sfx.append(("ding", c["t" + key.title()]))
            cur = c["t"]
    steps = [s["step"] for s in scenes if "step" in s]
    plan["steps"] = plan.get("steps") or (max(steps) if steps else 0)
    return sfx


def captions(words, fix):
    for wrong, right in fix.items():  # phrases of several words, such as "chat GPT" -> "ChatGPT"
        want = [norm(x) for x in wrong.split()]
        i = 0
        while len(want) > 1 and i <= len(words) - len(want):
            run = words[i:i + len(want)]
            if [norm(w["text"]) for w in run] == want:
                tail = re.search(r"\W*$", run[-1]["text"]).group()
                words = words[:i] + [dict(text=right + tail, start=run[0]["start"], end=run[-1]["end"])] + words[i + len(want):]
            i += 1
    out, cur = [], []
    for i, w in enumerate(words):
        bare = re.sub(r"^\W+|\W+$", "", w["text"])
        txt = w["text"].replace(bare, fix[bare]) if bare in fix else w["text"]
        if not txt:
            continue
        cur.append(dict(w, text=txt))
        nxt = words[i + 1] if i + 1 < len(words) else None
        if (not nxt or re.search(r"[.?!,:]$", txt) or len(cur) >= 4
                or sum(len(c["text"]) + 1 for c in cur) + len(nxt["text"]) > 22 or nxt["start"] - w["end"] > 0.45):
            out.append(dict(words=cur, start=cur[0]["start"], end=min(cur[-1]["end"] + 0.35, nxt["start"] if nxt else 1e9)))
            cur = []
    return out


# ---------- icons and media ----------
def icons_and_media(plan, work, plan_dir):
    data = {}
    lucide, simple = CACHE / "node_modules/lucide-static/icons", CACHE / "node_modules/simple-icons"
    meta = None
    media = work / "media"
    shutil.rmtree(media, ignore_errors=True)
    media.mkdir()

    def icon(name):
        nonlocal meta
        if name in data:
            return
        if name.startswith("brand:"):
            slug = name[6:]
            f = simple / f"icons/{slug}.svg"
            if not f.exists():
                die(f'no logo "{slug}". Save the real logo in assets/ and use "icon": "assets/{slug}.png"')
            if meta is None:
                f2 = next((p for p in [simple / "data/simple-icons.json", simple / "_data/simple-icons.json"] if p.exists()), None)
                raw = json.loads(f2.read_text()) if f2 else []
                raw = raw if isinstance(raw, list) else raw["icons"]
                meta = {re.sub(r"[^a-z0-9]", "", x.get("slug", x["title"]).lower()): x["hex"] for x in raw}
            data[name] = dict(svg=f.read_text(), color="#" + meta.get(slug, "111111"))
        elif "/" in name or "." in name:
            data[name] = dict(src=add(name))
        else:
            f = lucide / f"{name}.svg"
            if not f.exists():
                near = [p.stem for p in lucide.glob(f"*{name.split('-')[0]}*.svg")][:12]
                die(f'no icon "{name}". Similar: {", ".join(near) or "none, see lucide.dev/icons"}')
            data[name] = dict(svg=re.sub(r"<!--.*?-->", "", f.read_text(), flags=re.S))

    def add(p):
        f = next((q for q in (ROOT / p, plan_dir / p) if q.exists()), None) or die(f"file not found: {p}")
        k = len(list(media.iterdir()))
        dst = media / f"{k}{f.suffix.lower()}"
        shutil.copy(f, dst)
        return f"media/{dst.name}"

    def walk(o):
        if isinstance(o, dict):
            if o.get("icon"):
                icon(o["icon"])
            if o.get("src"):
                f = next((q for q in (ROOT / o["src"], plan_dir / o["src"]) if q.exists()), None) or die(f"file not found: {o['src']}")
                if f.suffix.lower() in (".mp4", ".mov", ".webm", ".m4v"):
                    d = media / f"v{len(list(media.iterdir()))}"
                    d.mkdir()
                    sh("ffmpeg", "-y", "-loglevel", "error", "-ss", o.get("from", 0), "-i", f, "-t", "20", "-vf",
                       f"fps={FPS},scale='min({W},iw)':-2", "-q:v", "3", d / "%05d.jpg")
                    o["frames"], o["count"] = f"media/{d.name}", len(list(d.iterdir()))
                else:
                    o["url"] = add(o["src"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(plan["scenes"])
    return data


# ---------- sound effects, synthesized so there is nothing to license ----------
def synth(kind):
    rng = np.random.default_rng(7)
    def env(n, a, d):
        t = np.arange(n) / SR
        return np.minimum(1, t / a) * np.exp(-t / d)
    def tone(f0, f1, dur, d, a=0.002):
        n = int(dur * SR); f = np.geomspace(f0, f1, n)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, a, d)
    def noise(dur, lo, hi, shape):
        n = int(dur * SR); X = np.fft.rfft(rng.standard_normal(n)); f = np.fft.rfftfreq(n, 1 / SR)
        X *= np.exp(-((np.log(np.maximum(f, 1)) - np.log(math.sqrt(lo * hi))) / np.log(hi / lo) * 2) ** 2)
        x = np.fft.irfft(X, n); return x / np.abs(x).max() * shape(np.linspace(0, 1, n))
    if kind == "pop":    return tone(320, 760, .12, .035) * .5
    if kind == "tick":   return tone(1500, 1100, .05, .012) * .28
    if kind == "ding":   return (tone(1320, 1320, .5, .13) + .5 * tone(1980, 1980, .5, .1)) * .2
    if kind == "whoosh": return noise(.42, 400, 3500, lambda x: np.sin(np.pi * x) ** 2) * .32
    if kind == "rise":   return tone(260, 620, .5, .3, .15) * .14
    if kind == "hit":    return np.pad(tone(130, 45, .4, .13), 0) * .75 + .12 * noise(.4, 300, 2500, lambda x: np.exp(-x * 14))
    if kind in ("flap", "type"):
        out = np.zeros(int(.75 * SR)); c = noise(.025, 1200, 6000, lambda x: np.exp(-x * 6)) * .22
        for t in np.linspace(0, .68, 9 if kind == "flap" else 7):
            i = int(t * SR); out[i:i + len(c)] += c[:len(out) - i]
        return out


def mix(plan, sfx, work, dur):
    with wave.open(str(work / "voice.wav")) as f:
        v = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float64) / 32768
    n = int(dur * SR)
    v = np.pad(v, (0, max(0, n - len(v))))[:n]
    speech = np.abs(v)[np.abs(v) > .02]
    level = float(np.sqrt((speech ** 2).mean())) if len(speech) else .1
    vol, last, bank, fx = plan.get("sfx", 1.0), {}, {}, np.zeros(n)
    for kind, t in sorted(sfx, key=lambda x: x[1]):
        if vol and t - last.get(kind, -9) >= .12:
            last[kind] = t
            s = bank.setdefault(kind, synth(kind))
            i = max(0, int(t * SR)); s = s[:max(0, n - i)]
            fx[i:i + len(s)] += s
    out = v + fx * vol * level * 2.2
    tmp = work / "mix.wav"
    with wave.open(str(tmp), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((np.clip(out / max(1, np.abs(out).max()), -1, 1) * 32767).astype(np.int16).tobytes())
    loud = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"
    if plan.get("music"):
        m = ROOT / plan["music"]
        if not m.exists():
            die(f"music not found: {m}")
        g = plan.get("musicVolume", 0.12)
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-stream_loop", "-1", "-i", m, "-t", dur, "-filter_complex",
           f"[1:a]volume={g},aformat=channel_layouts=mono[m];[0:a]asplit[v][k];[m][k]sidechaincompress=threshold=0.03:ratio=6:release=400[d];"
           f"[v][d]amix=inputs=2:normalize=0,{loud}[o]", "-map", "[o]", work / "final.wav")
    else:
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", loud, work / "final.wav")


# ---------- build ----------
def build(a):
    work, plan_file = ROOT / "work" / a.name, ROOT / "reels" / f"{a.name}.json"
    meta, words, plan = load(work / "meta.json"), load(work / "words.json"), load(plan_file)
    dur = meta["duration"]
    sfx = resolve(plan, words, dur)
    b = plan.get("brand", "catalyst")
    brand = load(ROOT / b if b.endswith(".json") else SKILL / f"brands/{b}.json")
    icons = icons_and_media(plan, work, plan_file.parent)
    # Cut the speaker out only where something sits behind them.
    need = set()
    for c in (c for s in plan["scenes"] for c in s.get("popups", [])):
        if c["type"] in ("title", "carousel", "orbit", "comment"):
            need |= set(range(int(max(0, c["t"] - .3) * FPS), min(meta["frames"], int((c["tEnd"] + .1) * FPS) + 1)))
    (work / "mattes").mkdir(exist_ok=True)
    todo = [i for i in sorted(need) if not (work / f"mattes/{i + 1:05d}.png").exists()]
    if todo:
        from PIL import Image
        m, prev, last, chin = Matte(), None, None, meta["head"]["bottom"]
        for k, i in enumerate(todo):
            x = m(work / f"frames/{i + 1:05d}.jpg", chin)
            x = np.clip((x - .08) / .84, 0, 1)
            if prev is not None and last == i - 1:  # steady the edge between frames
                x = np.where(np.abs(x - prev) < .35, .65 * x + .35 * prev, x)
            prev, last = x, i
            al = Image.fromarray((x * 255).astype(np.uint8)).resize((540, 960), Image.BICUBIC)
            im = Image.new("LA", al.size, 255); im.putalpha(al)
            im.save(work / f"mattes/{i + 1:05d}.png", compress_level=1)
            if k % 60 == 0:
                print(f"\rCutting out speaker {k + 1}/{len(todo)}", end="", flush=True)
        print()
    mix(plan, sfx, work, dur)
    shutil.copytree(SKILL / "engine", work, dirs_exist_ok=True)
    head = dict(meta["head"], **plan.get("head", {}))
    # A head near the top leaves no space for titles behind it: move the picture down and extend the background up.
    room = plan.get("headroom", int(min(420, 560 - head["top"])) if head["top"] < 430 else 0)
    strip = max(8, int(head["top"] * .55))
    head.update(top=head["top"] + room, bottom=head["bottom"] + room)
    payload = dict(plan=plan, brand=brand, icons=icons, captions=captions(words, plan.get("fix", {})),
                   head=head, room=room, strip=strip, duration=dur, frames=meta["frames"], fps=FPS, mattes=sorted(need))
    (work / "data.js").write_text("window.REEL = " + json.dumps(payload) + ";")
    print("Scenes:")
    for i, s in enumerate(plan["scenes"]):
        print(f"  {i + 1}. {s['t0']:6.2f}-{s['t1']:6.2f} {s['layout']:5} " + ", ".join(f"{c['type']}@{c['t']:.1f}" for c in s.get("popups", [])))
        first = min([c["t"] for c in s.get("popups", [])] + [it["t"] for c in s.get("popups", []) for it in c.get("items", [])], default=s["t1"])
        if s["layout"] == "split" and first - s["t0"] > 1.5:
            print(f"     WARNING: the card sits empty for {first - s['t0']:.1f}s. Add an earlier pop-up or start this scene later.")
        times = sorted([s["t0"], s["t1"]] + [c["t"] for c in s.get("popups", [])] + [it["t"] for c in s.get("popups", []) for it in c.get("items", [])])
        gap, a0 = max((q - p, p) for p, q in zip(times, times[1:]))
        if gap > 5:
            print(f"     WARNING: nothing new on screen for {gap:.1f}s from {a0:.1f}s.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("prep"); q.add_argument("video"); q.add_argument("--name", required=True); q.add_argument("--model", default="base.en")
    for c in ("words", "build", "render"):
        q = sub.add_parser(c); q.add_argument("name")
        if c == "render":
            q.add_argument("--stills"); q.add_argument("--range")
    a = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", a.name):
        die("name may only use letters, digits, - and _")
    if a.cmd == "prep": prep(a)
    elif a.cmd == "words": show_words(load(ROOT / "work" / a.name / "words.json"))
    elif a.cmd == "build": build(a)
    else:
        args = ["node", SKILL / "scripts/render.mjs", ROOT / "work" / a.name, ROOT / "out" / a.name]
        if a.stills: args += ["--stills", a.stills]
        if a.range: args += ["--range", a.range]
        sh(*args)


if __name__ == "__main__":
    main()
