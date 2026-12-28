# Pop-up reference

Every pop-up takes `type`, `at` (when it lands) and optional `until` (full-screen types only). `*word*` colors a word in the accent.
Items can each have their own `at`; without one they follow 0.3s apart.

Icons: any name from lucide.dev/icons (`"calendar-check"`), an app logo as `"brand:gmail"` (simple-icons slugs), or an image file (`"assets/slack.png"`). Some logos, including Slack and OpenAI, are not in simple-icons: use an image file.

## Split scenes: animated card on top, speaker below

Scene fields: `title`, `step` (fills the progress bar and shows "Step 2 of 5"), or `chip` for your own label.

| type | shows | fields |
|---|---|---|
| `hero` | icon + headline panel | `icon`, `eyebrow`, `title`, `sub` |
| `tile` | one big glowing word | `eyebrow`, `title`, `sub` |
| `pills` | words that light up as spoken | `items: [{text, at}]` |
| `rows` | comparison, old way struck out | `items: [{text, value, icon, off: true, at}]` |
| `progress` | loading bar that completes | `title`, `label`, `done` (when), `doneLabel` |
| `checklist` | rows that tick off | `items: [{text, icon, tag, at, check}]`, up to 6 |
| `chat` | message bubbles | `name`, `icon`, `eyebrow`, `items: [{text, me: true, at}]`, up to 4 |
| `notifications` | phone alerts dropping in | `items: [{app, icon, text, at}]`, up to 4 |
| `hub` | glowing orb wiring up to apps | `items: [{text, icon, at}]`, 2 to 4 |
| `flip` | airport-board word | `title`, up to 8 letters |
| `stat` | number counting up | `value`, `prefix`, `suffix`, `sub` |
| `media` | screenshot or screen recording | `src`, `from` (seconds into the video) |

## Full scenes: speaker fills the screen

| type | shows | fields |
|---|---|---|
| `title` | giant words behind the speaker's head | `lines: ["Word", {text, small, accent}]`, `y` |
| `carousel` | app cards spinning behind the head | `items: [{text, icon, tag, at}]` |
| `orbit` | pictures or clips circling the speaker | `items: [{src}]`, 4 to 7 |
| `broll` | full-screen footage, voice continues | `src`, `from`, `until` |
| `comment` | comment box typing the keyword | `word` |
| `button` | call-to-action button | `text`, `icon` |
