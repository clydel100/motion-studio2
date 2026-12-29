---
name: popup-reels
description: Turn a talking-head video into a vertical reel with animated pop-ups, split screens, titles behind the speaker's head, word-by-word captions and sound effects, like the reels AI creators post. Use this whenever the user wants a reel, short, TikTok or talking video edited with pop-ups, cards, split screen, captions, b-roll or motion graphics, shares a reel and says "make mine like this", or asks to edit a clip of themselves for Catalyst Creative AI, Be Made Whole or Identity Works, even if they never say "skill" or "pop-up".
---

# Pop-up reels

The user records themselves talking. You read the transcript, decide what should pop up on which word, write that as a JSON plan, and the scripts render the MP4. The user is not a developer: do the technical work yourself and talk to them in plain language.

## 1. Set up and get the clip

```bash
S=.claude/skills/popup-reels/scripts
$S/setup.sh                                   # once per machine or cloud session
python3 $S/reel.py prep CLIP.mp4 --name NAME  # transcript, frames, head position
```

Run from the project folder. Ways to get the clip: a file the user attached or put in the project; a Riverside recording (list edits, list the edit's exports, get the export with its download link, then `curl`); Google Drive. If there is no clip yet, write a script (see `references/script-guide.md`) and ask the user to record it. Never make up footage of the user.

`prep` prints the transcript with times. If Whisper misheard a name or product, map it in the plan's `fix`.

## 2. Write the plan: `reels/NAME.json`

Read `references/popups.md` for every pop-up type and its fields. `reels/false-identity.json` is a complete working example.

```json
{
  "brand": "catalyst",
  "steps": 3,
  "fix": { "Cloud": "Claude" },
  "scenes": [
    { "layout": "full", "popups": [ { "type": "title", "at": "ten hours", "lines": [{"text": "Get back", "small": true}, {"text": "10 hours", "accent": true}] } ] },
    { "start": "Step one", "layout": "split", "step": 1, "title": "Pick *one* tool", "popups": [ ... ] }
  ]
}
```

**Timing is by spoken words.** `"at": "ten hours"` lands the pop-up as those words are said. That is what makes these reels feel professional, so use words, not seconds, wherever you can. Quote the transcript exactly as `prep` printed it (before `fix`). `"+1.5"` means 1.5 seconds after the scene starts; a plain number is seconds in the video.

What makes it work:
- **Hook first.** A `full` scene with a `title` within 2.5 seconds. Two to four huge words.
- **Alternate.** `split` to explain, `full` to hit an emotional or key line. Return to `full` at least every 20 seconds.
- **Something new every 1.5 to 3 seconds**, but one idea on screen at a time. One or two pop-ups per split scene.
- **Show, don't transcribe.** Captions already carry the words. A pop-up should picture the idea: an app logo, a crossed-out habit, a checklist filling in.
- **Card titles** are 2 to 5 words with one word in `*accent*`.
- **End on one action**: `comment` if they say "comment WORD", otherwise `button`. Only show an action they actually say.
- **Stay truthful.** Never put a number, result, testimonial or app on screen that the user did not say or confirm. Real screenshots and screen recordings beat drawn ones: ask if they have one.

Brands are in `brands/`. `catalyst` is business voice: plain, no hype words, no sermon or scripture language. `be-made-whole` is for ministry and Identity Works. Do not mix them. The Catalyst hex colors are provisional until the user confirms official ones; edit `brands/catalyst.json` when they do.

## 3. Build, look, fix

```bash
python3 $S/reel.py build NAME                       # checks timing, cuts out speaker, mixes sound
python3 $S/reel.py render NAME --stills 1.8,6,12.5  # one per scene, after its pop-ups land
python3 $S/reel.py render NAME --range 0-8          # short preview with sound
```

`build` fails with the words actually spoken if a phrase does not match. **Open the stills and look** before rendering everything. Check that:
- every pop-up is fully inside its card and readable at phone size
- titles tuck behind the head but can still be read (short words hide: put a wide word on the last line, or set `"y"`)
- nothing sits on the face, and captions are not covered
- the cut-out has no pieces of background in it. If it does, use a `split` scene there instead

Rebuilds reuse the cut-out, so changes are quick.

## 4. Render and hand over

```bash
python3 $S/reel.py render NAME    # out/NAME.mp4, 1080x1920, 30 fps
```

A one-minute reel takes several minutes, so run it in the background. Look at the last second of the result: some apps end a clip with blank white or black frames. Trim them with `ffmpeg -i in.mp4 -t SECONDS`, after the last word. Send the user the MP4, and offer a caption. Do not post it anywhere unless they ask. `work/` holds the footage and is not committed; never commit videos of people to a public repository, and ask first for a private one. Add finished reels to `.gitignore`.

Options in the plan: `"music": "audio/track.wav"` with `"musicVolume": 0.12` (ducks under the voice; only use music the user has rights to), `"sfx": 0` to silence effects, `"captionY"` to move full-screen captions, `"head": {"cx": 540}` to correct framing. If the head is near the top of the frame, the picture is moved down and the background extended upward so titles fit; set `"headroom"` (pixels, 0 to turn off) if that looks wrong. `fix` also takes phrases, such as `"chat GPT": "ChatGPT"`.

## Copying a reel the user shares

If TopicFinder is connected, `why_it_worked` returns the transcript and a video link. Pull a frame every 2 seconds into a contact sheet with ffmpeg, study the structure, and rebuild the *techniques* with the user's own words, brand and footage. Do not reuse the creator's footage, script, logo or likeness.
