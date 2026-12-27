#!/usr/bin/env python3
"""Step 2: time the hand-checked caption text to the edited voice.
usage: captions.py edits/NAME.json chars.json out.js   (chars.json = [[seconds, letter], ...] from a CTC speech model)
Each line is one caption; "2026=twentytwentysix" gives the spoken form of a written word.
"""
import json, re, sys
from difflib import SequenceMatcher
edit = json.load(open(sys.argv[1])); TEXT = edit["text"]
chars = json.load(open(sys.argv[2]))
ctc = [(t, c) for t, c in chars if c.isalpha()]
words, letters = [], []
for li, line in enumerate(TEXT):
    for tok in line.split():
        shown, _, said = tok.partition("=")
        words.append([li, shown, len(letters)])
        letters += re.sub("[^A-Z]", "", (said or shown).upper())
t = {}
for a, b, n in SequenceMatcher(None, letters, [c for _, c in ctc], autojunk=False).get_matching_blocks():
    for k in range(n): t[a + k] = ctc[b + k][0]
ks = sorted(t); print("matched", round(len(t) / len(letters), 3))
def at(i):
    if i in t: return t[i]
    lo = max([k for k in ks if k < i], default=ks[0]); hi = min([k for k in ks if k > i], default=ks[-1])
    return t[lo] + (t[hi] - t[lo]) * (i - lo) / max(1, hi - lo)
caps = []
for li, w, i in words:
    s = round(max(0, at(i) - .04), 2)
    if not caps or caps[-1]["li"] != li: caps.append({"li": li, "w": []})
    caps[-1]["w"].append([s, w])
    caps[-1]["last"] = at((words[words.index([li, w, i]) + 1][2] if words.index([li, w, i]) + 1 < len(words) else len(letters)) - 1)
for i, c in enumerate(caps):
    nxt = caps[i + 1]["w"][0][0] if i + 1 < len(caps) else 99
    c["end"] = round(nxt if nxt - c["last"] < .7 else c["last"] + .5, 2); del c["li"], c["last"]
    if c["end"] - c["w"][0][0] < .5: print("short:", c)
open(sys.argv[3], "w").write("window.CAPTIONS = " + json.dumps(caps) + ";\nwindow.FLYER = " + json.dumps(edit["flyer"]) + ";\nwindow.ENDCARD = " + json.dumps(edit["endcard"]) + ";\n")
