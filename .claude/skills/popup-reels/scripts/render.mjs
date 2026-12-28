// render.mjs WORKDIR OUTBASE [--stills 1.5,8] [--range 0-10]
// Screenshots every frame of WORKDIR/index.html in parallel browsers, then encodes with the mixed sound.
import { createRequire } from "node:module";
import { spawnSync } from "node:child_process";
import { mkdirSync, rmSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
const cache = process.env.POPUP_REELS_CACHE ?? path.join(os.homedir(), ".cache/popup-reels");
let chromium;
for (const base of [import.meta.url, path.join(cache, "x.js"), path.join(process.cwd(), "x.js")]) {
  try { ({ chromium } = createRequire(base)("playwright")); break; } catch {}
}
if (!chromium) { console.error("Playwright not found. Run scripts/setup.sh first."); process.exit(1); }

const [work, out, ...rest] = process.argv.slice(2);
const opt = (k) => { const i = rest.indexOf(k); return i < 0 ? null : rest[i + 1]; };
const url = pathToFileURL(path.join(work, "index.html")).href;
mkdirSync(path.dirname(out), { recursive: true });

async function open() {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  page.on("pageerror", (e) => { console.error("Page error:", e.message); process.exitCode = 1; });
  await page.goto(url);
  await page.evaluate(() => window.READY);
  return { browser, page };
}
const shot = async (page, t, file) => {
  await page.evaluate(async (t) => { await window.render(t); await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))); }, t);
  await page.screenshot(file.endsWith("png") ? { path: file } : { path: file, type: "jpeg", quality: 95 });
};

const first = await open();
const { D, FPS } = await first.page.evaluate(() => ({ D: window.DURATION, FPS: window.REEL.fps }));
if (opt("--stills")) {
  for (const s of opt("--stills").split(",")) {
    const file = `${out}-still-${s}.png`;
    await shot(first.page, Number(s), file);
    console.log(file);
  }
  await first.browser.close();
} else {
  const [a, b] = (opt("--range") ?? `0-${D}`).split("-").map(Number);
  const f0 = Math.round(a * FPS), f1 = Math.min(Math.round(b * FPS), Math.round(D * FPS));
  const dir = path.join(work, "render");
  rmSync(dir, { recursive: true, force: true }); mkdirSync(dir);
  let next = f0, done = 0;
  const n = Math.max(1, Math.min(6, os.availableParallelism()));
  const pages = [first, ...(await Promise.all(Array.from({ length: n - 1 }, open)))];
  await Promise.all(pages.map(async ({ browser, page }) => {
    while (next < f1) {
      const f = next++;
      await shot(page, f / FPS, path.join(dir, `${String(f - f0).padStart(5, "0")}.jpg`));
      if (++done % 150 === 0) console.log(`frame ${done}/${f1 - f0}`);
    }
    await browser.close();
  }));
  const file = opt("--range") ? `${out}-preview.mp4` : `${out}.mp4`;
  const r = spawnSync("ffmpeg", ["-y", "-loglevel", "error", "-framerate", String(FPS), "-i", path.join(dir, "%05d.jpg"),
    "-ss", String(f0 / FPS), "-i", path.join(work, "final.wav"), "-t", String((f1 - f0) / FPS),
    "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
    "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", file], { stdio: "inherit" });
  if (r.status !== 0) process.exit(1);
  rmSync(dir, { recursive: true, force: true });
  console.log(`Wrote ${file}`);
}
