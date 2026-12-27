#!/usr/bin/env node
// Step 3: screenshot the transparent overlay. usage: overlay.mjs captionsFile outDir totalFrames [frame,frame,...]
// Writes one PNG per distinct frame plus index.json mapping frame -> PNG.
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
const { chromium } = createRequire(import.meta.url)("playwright");
const [caps, dir, total, only] = process.argv.slice(2), N = +total, W = 4;
const frames = only ? only.split(",").map(Number) : [...Array(N).keys()];
mkdirSync(dir, { recursive: true });
const url = new URL("../../videos/word-2027-overlay.html", import.meta.url).href + "?" + caps;
const browser = await chromium.launch(), index = {};
await Promise.all([...Array(W).keys()].map(async (w) => {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  await page.goto(url); await page.evaluate(() => Promise.all([document.fonts.ready, window.READY]));
  const size = Math.ceil(frames.length / W); let last = null, name;
  for (const f of frames.slice(w * size, (w + 1) * size)) {
    const key = await page.evaluate((t) => window.render(t), f / 30);
    if (key !== last) { name = `${f}.png`; last = key; await page.screenshot({ path: `${dir}/${name}`, omitBackground: true }); }
    index[f] = name;
  }
}));
writeFileSync(`${dir}/index.json`, JSON.stringify(index));
console.log(new Set(Object.values(index)).size, "distinct overlays for", frames.length, "frames");
await browser.close();
