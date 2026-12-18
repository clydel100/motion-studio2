"""Build an ASS caption file (hook title + word-synced captions + scripture card)
from a words.json transcript: [[start, end, word], ...]. Usage:
  python3 scripts/make-captions.py words.json out.ass [W H]"""
import json, sys

words = json.load(open(sys.argv[1]))
W, H = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (1280, 720)
DUR = 29.04
GOLD, IVORY, BLUE = "&H0062DFFF", "&H00EFF6F8", "&H00703F12"
s = H / 720  # scale factor

def ts(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); sec = t % 60
    return f"{h}:{m:02d}:{sec:05.2f}"

hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Lato Black,{int(46*s)},{IVORY},{GOLD},&H00000000,&H96000000,0,0,0,0,100,100,1,0,1,{4*s:.1f},{2*s:.1f},2,60,60,{int(48*s)},1
Style: Hook,Lato Black,{int(38*s)},{IVORY},{GOLD},{BLUE},&H00000000,0,0,0,0,100,100,1.5,0,3,{14*s:.1f},0,8,40,40,{int(26*s)},1
Style: Sub,Lato Black,{int(20*s)},{GOLD},{GOLD},&H00000000,&H00000000,0,0,0,0,100,100,2,0,1,{2.5*s:.1f},{1*s:.1f},8,40,40,{int(94*s)},1
Style: Verse,Lato,{int(25*s)},{IVORY},{IVORY},&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: Ref,Lato Black,{int(20*s)},{GOLD},{GOLD},&H00000000,&H00000000,0,0,0,0,100,100,2,0,1,0,0,7,0,0,0,1
Style: Box,Lato,10,{BLUE},{BLUE},&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ev = []
fade = r"{\fad(300,300)}"
# Caption 1: the hook title, top of frame, whole video
ev.append(f"Dialogue: 2,{ts(0)},{ts(DUR)},Hook,,0,0,0,,{fade}YOUR WILL {{\\c{GOLD}}}BEFORE{{\\c{IVORY}}} YOUR WANTS")
ev.append(f"Dialogue: 2,{ts(0.3)},{ts(DUR)},Sub,,0,0,0,,{fade}WHY THE LORD'S PRAYER HAS AN ORDER")

# Scripture card: shown when he quotes the prayer and again at "That's the order"
verse = r"“Your kingdom come.\NYour will be done\Non earth as it is in heaven.\NGive us this day\Nour daily bread.”"
bx, by, bw, bh = W - 390*s, 150*s, 350*s, 215*s
def rect(x, y, w, h): return f"m 0 0 l {w:.0f} 0 l {w:.0f} {h:.0f} l 0 {h:.0f}"
for a, b in [(3.1, 9.6), (21.7, DUR)]:
    ev.append(f"Dialogue: 1,{ts(a)},{ts(b)},Box,,0,0,0,,{fade}{{\\pos({bx:.0f},{by:.0f})\\alpha&H28&\\p1}}{rect(0,0,bw,bh)}")
    ev.append(f"Dialogue: 1,{ts(a)},{ts(b)},Box,,0,0,0,,{fade}{{\\pos({bx:.0f},{by:.0f})\\c{GOLD}\\p1}}{rect(0,0,6*s,bh)}")
    ev.append(f"Dialogue: 2,{ts(a)},{ts(b)},Verse,,0,0,0,,{fade}{{\\pos({bx+26*s:.0f},{by+18*s:.0f})}}{verse}")
    ev.append(f"Dialogue: 2,{ts(a)},{ts(b)},Ref,,0,0,0,,{fade}{{\\pos({bx+26*s:.0f},{by+bh-40*s:.0f})}}MATTHEW 6:10–11 (NKJV)")

# Caption 2: spoken words, max 4 per line, current word lit in gold
chunks, cur = [], []
for w in words:
    cur.append(w)
    if len(cur) == 4 or w[2][-1] in ".,?!":
        chunks.append(cur); cur = []
if cur: chunks.append(cur)
for k, c in enumerate(chunks):
    nxt = chunks[k + 1][0][0] if k + 1 < len(chunks) else DUR
    for i, (a, b, _) in enumerate(c):
        start = a
        end = c[i + 1][0] if i + 1 < len(c) else min(b + 0.25, nxt)
        txt = " ".join((f"{{\\c{GOLD}\\fscx108\\fscy108}}{x[2].upper()}{{\\c{IVORY}\\fscx100\\fscy100}}" if j == i else x[2].upper()) for j, x in enumerate(c))
        ev.append(f"Dialogue: 0,{ts(start)},{ts(end)},Cap,,0,0,0,,{txt}")

open(sys.argv[2], "w").write(hdr + "\n".join(ev) + "\n")
