# Christmas "Wholeness" talking-head edit

Source for `out/christmas-wholeness-vertical.mp4` (1080x1920, 24 fps, 60 s).

Run in a work folder holding these files plus `raw.mp4` (original clip, not committed), `a.wav` (its audio, 16 kHz mono), `bgB.png` (`assets/christmas-room.png`), `mB.mp3` (`audio/christmas-wholeness-music.mp3`) and `models/rvm.onnx` (RobustVideoMatting mobilenetv3 fp32).

1. `cuts.py` - removes pauses and the false start, writes `segs.json`
2. `matte.py 0 882` and `matte.py 882 1763` - cut the speaker out
3. `comp.py START END` - render frames (0-1440, any split). `comp.py 0 0 still 680` renders one frame
4. `mix.py`, then `mix.sh` - voice clean-up and ducked music
5. Concatenate the parts and mux `mix.wav` with ffmpeg

Caption wording and red key words are in `TXT` in `caps.py`.
