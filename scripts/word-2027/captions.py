#!/usr/bin/env python3
"""Step 2: time the hand-checked caption text to the edited voice.
usage: captions.py chars.json out.js   (chars.json = [[seconds, letter], ...] from a CTC speech model)
Each line is one caption; "2026=twentytwentysix" gives the spoken form of a written word.
"""
import json, re, sys
from difflib import SequenceMatcher
TEXT = """
Hey my friends!
I hope you had
an amazing holiday,
Christmas,
and as we get ready
to approach
the new year,
this is the
last Sunday for
2026=twentytwentysix
and I want to
personally
invite you
January 9th=ninth
up at Crestview.
We're going to be
doing a night
of worship,
impartation,
and I'm going to be
releasing the
Word of the Lord
for 2027.=twentytwentyseven
I believe it's
going to bless
your life.
And I normally
do this livestream
but I just feel like
the Lord's saying
do it in person.
And it's a time
of worship,
so I want you
to be in the room.
It's going to
be amazing.
Again, it's going
to be in Corbett,
Oregon, at the
Crestview
Retreat Center.
You do not
want to miss it.
It's going to
be exciting.
It's going to
be epic.
It's going to be
a time of
refreshing,
a time of vision
and a time to hear
what God
has for you.
Now I'll personally
be ministering
prophetically
to individuals,
giving them
direction for
the new year,
for your business,
for your family,
for you
individually.
We want you
to come out
and invite anyone
who wants to come.
It's free of charge.
It is going to
be amazing.
We're going to worship.
We're going to hear
the Word of the Lord
I'm going to release
and then we're going
to do a
time of ministry.
Now the doors
will open at
6:30.=sixthirty
So I want you
to be in the room.
You do not
want to miss this.
Don't sleep on this.
Don't sleep on this
because you want
to experience
a fresh revelation,
a fresh word
for 2027.=twentytwentyseven
I don't know about you
but I'm excited
to hear what
God has to say
for me and
my family
and for the things
I'm doing in
2027.=twentytwentyseven
I want to hear
what He has to say
and I want you
to hear the
same thing.
So join me again
January 9th=ninth
at 6:30=sixthirty
at the Crestview
Retreat Center
in Corbett, Oregon.
Take care.
God bless you
and I look forward
to seeing you
January 9th.=ninth
God bless.
""".strip().splitlines()
chars = json.load(open(sys.argv[1])); 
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
    if c["end"] - c["w"][0][0] < .35: print("short:", c)
open(sys.argv[2], "w").write("window.CAPTIONS = " + json.dumps(caps) + ";\n")
