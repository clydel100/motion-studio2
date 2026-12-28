// Every frame is a pure function of time: render(t) sets everything from scratch.
const { plan, brand, icons, captions, head, duration, frames, fps, mattes, room, strip } = window.REEL;
window.DURATION = duration; window.SIZE = [1080, 1920];
for (const [k, v] of Object.entries(brand)) if (typeof v === "string" && v[0] === "#") document.documentElement.style.setProperty("--" + k, v);

const $ = (s) => document.querySelector(s);
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, p) => a + (b - a) * p;
const out = (x) => 1 - (1 - clamp(x)) ** 4;
const inOut = (x) => { x = clamp(x); return x < .5 ? 8 * x ** 4 : 1 - (-2 * x + 2) ** 4 / 2; };
const pop = (x) => { x = clamp(x); return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2; }; // small overshoot
const esc = (s) => String(s ?? "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
const rich = (s) => esc(s).replace(/\*(.+?)\*/g, "<em>$1</em>").replace(/\n/g, "<br>");
const el = (cls, html = "", tag = "div") => { const e = document.createElement(tag); e.className = cls; e.innerHTML = html; return e; };
const CHECK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5 10 17.5 19 7"/></svg>';
const TICK = `<div class="tick"><i>${CHECK}</i></div>`;
function icon(name) {
  if (!name) return "";
  const d = icons[name];
  if (d.src) return `<div class="ico brand"><img src="${d.src}"></div>`;
  if (d.color) return `<div class="ico brand">${d.svg.replace("<svg", `<svg fill="${d.color}"`)}</div>`;
  return `<div class="ico">${d.svg}</div>`;
}
const enter = (e, t, t0, { dy = 44, from = .9, d = .42 } = {}) => {
  const p = (t - t0) / d;
  e.style.opacity = clamp(p * 2.2);
  e.style.transform = `translateY(${(1 - out(p)) * dy}px) scale(${lerp(from, 1, pop(p))})`;
};
const tickAt = (e, t, t0) => { const p = (t - t0) / .32; const i = e.querySelector(".tick i"); i.style.opacity = clamp(p * 3); i.style.transform = `scale(${pop(p)})`; };

// ---- image cache for things that change per frame ----
const cache = new Map();
function img(src) {
  if (!cache.has(src)) {
    const im = new Image(); im.src = src;
    cache.set(src, im.decode().then(() => im));
    if (cache.size > 60) cache.delete(cache.keys().next().value);
  }
  return cache.get(src);
}
const pad = (n) => String(n).padStart(5, "0");
async function setMedia(im, c, t) { // still image or video b-roll
  const src = c.frames ? `${c.frames}/${pad(clamp(Math.floor((t - c.t) * fps) + 1, 1, c.count))}.jpg` : c.url;
  if (im.getAttribute("src") !== src) { im.src = src; await im.decode(); }
}

// ---- geometry: size the speaker window to the speaker's head ----
const headH = head.bottom - head.top;
const zoom = clamp((900 / 1080) * 1.0, 0, 1);
const winH = Math.round(clamp(headH * zoom * 1.22, 500, 660));
const WIN = { x: 90, w: 900, h: winH, y: 1700 - winH };
const CARD = { y: 170, h: WIN.y - 170 - 112 };
const splitScale = clamp((winH * .84) / headH, 900 / 1080, 1.25);
const SPLIT = { s: splitScale,
  x: clamp(450 - head.cx * splitScale, 900 - 1080 * splitScale, 0),
  y: clamp(winH * .55 - (head.top + headH / 2) * splitScale, winH - 1920 * splitScale, 0) };

// ---- split-screen pop-ups: each returns a function that draws time t ----
const C = {
  hero(c, e) {
    e.className = "box hero"; e.innerHTML = `${icon(c.icon)}<div><div class="eyebrow">${esc(c.eyebrow)}</div><div class="t">${rich(c.title)}</div><div class="s">${esc(c.sub)}</div></div>`;
    const i = e.querySelector(".ico"), s = e.querySelector(".s");
    return (t) => { enter(e, t, c.t); if (i) i.style.transform = `scale(${pop((t - c.t - .15) / .4)})`; s.style.opacity = clamp((t - c.t - .45) / .25); };
  },
  pills(c, e) {
    e.className = "pills"; if (c.items.length < 4) e.style.flexWrap = "nowrap"; const ps = c.items.map((it) => e.appendChild(el("pill", `${esc(it.text)}<i>${esc(it.text)}</i>`)));
    return (t) => ps.forEach((p, k) => { enter(p, t, c.t + k * .07, { dy: 24 }); const q = (t - c.items[k].t) / .22; p.lastChild.style.opacity = clamp(q);
      if (q > 0 && q < 2) p.style.transform += ` scale(${1 + .09 * Math.sin(clamp(q / 2) * Math.PI)})`; });
  },
  rows(c, e) {
    e.className = "fit"; const rs = c.items.map((it) => e.appendChild(el("box row" + (it.off ? " off" : ""), `${icon(it.icon)}<div class="g"><span>${rich(it.text)}${it.off ? "<i></i>" : ""}</span></div><div class="val">${esc(it.value)}</div>`)));
    return (t) => rs.forEach((r, k) => { const it = c.items[k]; enter(r, t, it.t); const s = r.querySelector(".g i"); if (s) s.style.transform = `scaleX(${inOut((t - it.t - .45) / .4)})`; });
  },
  progress(c, e) {
    e.className = "box prog"; e.innerHTML = `<div class="eyebrow"></div><div class="t">${rich(c.title)}</div><div class="bar"><i></i></div>`;
    const done = c.tDone ?? c.t + 1.6;
    return (t) => { enter(e, t, c.t); e.firstChild.textContent = t < done ? c.label ?? "Working" : c.doneLabel ?? "Done"; e.querySelector("i").style.transform = `scaleX(${inOut((t - c.t - .2) / (done - c.t - .2))})`; };
  },
  tile(c, e) {
    e.className = "box tile"; e.innerHTML = `<div class="eyebrow">${esc(c.eyebrow)}</div><div class="t">${rich(c.title)}</div><div class="eyebrow">${esc(c.sub)}</div>`;
    return (t) => enter(e, t, c.t, { from: .7 });
  },
  chat(c, e) {
    e.className = "chat"; const who = e.appendChild(el("who", `${icon(c.icon ?? "")}<div>${esc(c.name)}<div class="eyebrow">${esc(c.eyebrow)}</div></div>`));
    const ms = c.items.map((it) => e.appendChild(el("msg" + (it.me ? " me" : ""), rich(it.text))));
    return (t) => { enter(who, t, c.t); ms.forEach((m, k) => { m.style.transformOrigin = c.items[k].me ? "100% 0" : "0 0"; enter(m, t, c.items[k].t, { from: .6, dy: 20 }); }); };
  },
  flip(c, e) {
    e.className = "flip"; const w = c.title.toUpperCase(), bs = [...w].map(() => e.appendChild(el("", "", "b"))); const A = "ABCDEFGHJKLMNPRSTUVXYZ";
    return (t) => { enter(e, t, c.t); bs.forEach((b, k) => { const stop = c.t + .45 + k * .09; b.textContent = t >= stop ? w[k] : A[(Math.floor(t * 18) * 7 + k * 5) % A.length]; b.style.opacity = t >= stop ? 1 : .55; }); };
  },
  checklist(c, e) {
    e.className = "fit"; e.style.gap = c.items.length > 5 ? "14px" : "20px";
    const rs = c.items.map((it) => e.appendChild(el("box row", `${icon(it.icon)}<div class="g">${rich(it.text)}</div>${it.tag ? `<div class="tag">${esc(it.tag)}</div>` : ""}${TICK}`)));
    return (t) => rs.forEach((r, k) => { const it = c.items[k]; enter(r, t, it.t); tickAt(r, t, it.tCheck ?? it.t + .35); });
  },
  hub(c, e) {
    e.className = "hub"; const n = c.items.length, w = Math.min(230, (780 - (n - 1) * 24) / n), gap = n > 1 ? (780 - n * w) / (n - 1) : 0;
    const xs = c.items.map((_, k) => n > 1 ? k * (w + gap) : 390 - w / 2);
    e.innerHTML = `<svg class="w" width="780" height="400" fill="none" stroke="var(--accent)" stroke-width="5">${xs.map((x) => `<path pathLength="1" stroke-dasharray="1" d="M390 100 C390 170 ${x + w / 2} 130 ${x + w / 2} 210"/>`).join("")}</svg><div class="orb"></div>`;
    const ps = [...e.querySelectorAll("path")], orb = e.querySelector(".orb");
    const ns = c.items.map((it, k) => { const d = e.appendChild(el("box node", `${icon(it.icon)}<div>${esc(it.text)}</div>`)); d.style.left = xs[k] + "px"; d.style.width = w + "px"; return d; });
    return (t) => { const p = (t - c.t) / .4; orb.style.opacity = clamp(p * 2); orb.style.transform = `scale(${pop(p) * (1 + .05 * Math.sin(t * 4))})`;
      ns.forEach((d, k) => { const on = clamp((t - c.items[k].t) / .3); enter(d, t, c.t + .15 + k * .08); d.style.opacity *= lerp(.4, 1, on); d.style.borderColor = on > .5 ? "var(--accent)" : ""; ps[k].style.strokeDashoffset = 1 - inOut((t - c.items[k].t) / .4); ps[k].style.opacity = on > 0 ? 1 : 0; }); };
  },
  notifications(c, e) {
    e.className = "fit"; e.style.gap = "18px";
    const rs = c.items.map((it) => e.appendChild(el("box note", `${icon(it.icon)}<div><div class="eyebrow">${esc(it.app)} · now</div><div class="t">${rich(it.text)}</div></div>`)));
    return (t) => rs.forEach((r, k) => { enter(r, t, c.items[k].t, { dy: -40 }); const nxt = c.items[k + 1]; const old = nxt ? clamp((t - nxt.t) / .3) : 0; r.style.opacity *= 1 - .4 * old; r.style.borderColor = old < .5 ? "var(--accent)" : ""; });
  },
  media(c, e) {
    e.className = "media"; const im = e.appendChild(document.createElement("img"));
    return async (t) => { enter(e, t, c.t); im.style.transform = `scale(${1.02 + .1 * clamp((t - c.t) / (c.tEnd - c.t))})`; await setMedia(im, c, t); };
  },
  stat(c, e) {
    e.className = "stat"; e.innerHTML = `<div class="t"></div><div class="s">${rich(c.sub)}</div>`; const v = Number(c.value), dp = (String(c.value).split(".")[1] ?? "").length;
    return (t) => { enter(e, t, c.t); e.firstChild.textContent = (c.prefix ?? "") + (v * out((t - c.t) / 1)).toLocaleString("en-US", { minimumFractionDigits: dp, maximumFractionDigits: dp }) + (c.suffix ?? ""); };
  },
};

// ---- full-screen pop-ups: draw into `back` (behind the speaker) or `front` ----
const fade = (t, c) => clamp((c.tEnd - t) / .22);
const F = {
  title(c, back) {
    const e = back.appendChild(el("title")); const lines = c.lines.map((l) => { l = typeof l === "string" ? { text: l } : l; const d = e.appendChild(el(l.small ? "small" : "", `<span>${rich(l.text)}</span>`)); d.style.fontSize = "100px"; const w = d.firstChild.getBoundingClientRect().width; d.style.fontSize = (l.small ? Math.min(62, 100 * 900 / w) : Math.min(250, 100 * 930 / w)) + "px"; if (l.accent) d.style.color = "var(--accent)"; return d; });
    // Lower edge tucks behind the head by about a third of the last line.
    const h = e.getBoundingClientRect().height, last = lines.at(-1).getBoundingClientRect().height;
    e.style.top = (c.y ?? Math.max(190, head.top + last * .24 - h)) + "px";
    const at = c.lines.map((l, k) => c.items?.[k]?.t ?? c.t + k * .16);
    return (t) => { e.style.opacity = fade(t, c); lines.forEach((d, k) => { const p = (t - at[k]) / .38; d.style.opacity = clamp(p * 2.5); d.style.transform = `translateY(${(1 - out(p)) * 70}px) scale(${lerp(1.25, 1, out(p)) + .012 * clamp(t - at[k], 0, 5)})`; }); };
  },
  carousel(c, back) {
    const e = back.appendChild(el("ring")); e.style.top = (c.y ?? Math.max(190, head.top - 385)) + "px";
    const n = c.items.length, m = n * Math.ceil(6 / n); // repeat short lists so the ring always looks full
    const ds = Array.from({ length: m }, (_, k) => { const it = c.items[k % n]; return e.appendChild(el("", `${icon(it.icon)}<div>${esc(it.text)}</div>${it.tag ? `<div class="tag">${esc(it.tag)}</div>` : ""}`)); });
    return (t) => { let pos = 0; c.items.forEach((it, k) => { if (k) pos += inOut((t - it.t + .15) / .5); }); const p = pop((t - c.t) / .5);
      e.style.opacity = clamp((t - c.t) * 5) * fade(t, c); e.style.transform = `scale(${p})`;
      ds.forEach((d, k) => { let q = k - pos; q -= m * Math.round(q / m); const u = Math.abs(q), on = clamp(1 - u), x = Math.sign(q) * (330 * Math.min(u, 1) + 190 * Math.max(0, u - 1));
        d.style.transform = `translate3d(${x}px,0,${-190 * Math.min(u, 3)}px) rotateY(${-clamp(q, -1, 1) * 42}deg)`; d.style.zIndex = 100 - Math.round(u * 10); d.style.opacity = clamp(3 - u); d.style.filter = `brightness(${lerp(.55, 1, on)})`; d.style.borderColor = on > .5 ? "var(--accent)" : ""; }); };
  },
  orbit(c, back, front) {
    const n = c.items.length, cy = c.y ?? Math.min(1330, head.bottom + 90);
    const mk = (l) => c.items.map((it) => { const d = l.appendChild(el("orbit")); const im = d.appendChild(document.createElement("img")); return [d, im, it]; });
    const A = mk(back), B = mk(front);
    return async (t) => { const o = clamp((t - c.t) * 4) * fade(t, c), p = out((t - c.t) / .8);
      for (const [set, isFront] of [[A, false], [B, true]]) for (const [k, [d, im, it]] of set.entries()) { await setMedia(im, { ...it, t: c.t }, t); const a = (k / n) * Math.PI * 2 + (t - c.t) * .9 + (1 - p) * 2, z = Math.sin(a);
        d.style.left = 540 + Math.cos(a) * 430 * p + "px"; d.style.top = cy + z * 95 + "px"; d.style.transform = `scale(${lerp(.62, 1, (z + 1) / 2)}) rotateY(${-Math.cos(a) * 28}deg)`; d.style.zIndex = Math.round(z * 50) + 50; d.style.opacity = (z >= 0) === isFront ? o * lerp(.6, 1, (z + 1) / 2) : 0; } };
  },
  comment(c, back, front) {
    const y = c.y ?? 200, w = c.word, e = front.appendChild(el("cbox", `<div class="av"></div><div class="g"></div><div class="post"></div>${TICK}`)); e.style.top = y + "px";
    const big = F.title({ ...c, lines: [{ text: w, accent: true }], t: c.t + .75, y: undefined, items: undefined }, back); const g = e.querySelector(".g"), ps = e.querySelector(".post");
    return (t) => { enter(e, t, c.t - .25, { dy: -60 }); e.style.opacity *= fade(t, c); const k = Math.floor(clamp((t - c.t) / .6) * w.length); g.textContent = k ? w.slice(0, k) : ""; const posted = t > c.t + .85; ps.textContent = posted ? "Posted" : "Post"; e.style.borderColor = posted ? "var(--accent)" : ""; tickAt(e, t, c.t + .85); big(t); };
  },
  button(c, back, front) {
    const e = front.appendChild(el("btn", `${icon(c.icon)}<div>${esc(c.text)}</div>`)); e.style.top = (c.y ?? 1350) + "px";
    return (t) => { const q = t - c.t, p = q / .45, pulse = q > 1 ? .025 * Math.max(0, Math.sin((q - 1) * 5)) : 0; e.style.opacity = clamp(p * 2.5) * fade(t, c); e.style.transform = `translate(-50%, ${(1 - out(p)) * 80}px) scale(${lerp(.8, 1, pop(p)) + pulse})`; };
  },
  broll(c, back, front) {
    const e = front.appendChild(el("broll")), im = e.appendChild(document.createElement("img")); e.style.zIndex = -1;
    return async (t) => { const on = t >= c.t && t < c.tEnd; e.style.opacity = on ? out((t - c.t) / .18) : 0; if (on) { im.style.transform = `scale(${1.02 + .08 * (t - c.t) / (c.tEnd - c.t)})`; await setMedia(im, c, t); } };
  },
};

// ---- build scenes ----
let views = [];
window.READY = (async () => {
  await Promise.all(["500", "600", "700", "800"].map((w) => document.fonts.load(`${w} 40px Reel`)));
  views = plan.scenes.map((s) => {
    const back = $("#back").appendChild(el("layer")), front = $("#front").appendChild(el("layer")), draws = [];
    if (s.layout === "full") { for (const c of s.popups ?? []) draws.push(F[c.type](c, back, front)); return { s, back, front, draws }; }
    const card = front.appendChild(el("card")); card.style.top = CARD.y + "px"; card.style.height = CARD.h + "px";
    if (plan.steps) card.appendChild(el("steps", Array.from({ length: plan.steps }, () => "<b><i></i></b>").join("")));
    const h2 = card.appendChild(el("", rich(s.title), "h2"));
    for (let z = 58; z > 38 && h2.getBoundingClientRect().height > 70; z -= 2) h2.style.fontSize = z + "px";
    const body = card.appendChild(el("body")), fit = body.appendChild(el("fit"));
    for (const c of s.popups ?? []) draws.push(C[c.type](c, fit.appendChild(el(""))));
    const text = s.chip ?? (s.step ? `Step ${s.step} of ${plan.steps}` : ""); const chip = text ? card.appendChild(el("chip", rich(text))) : null;
    body.style.top = h2.offsetTop + h2.offsetHeight + 26 + "px"; if (!chip) body.style.bottom = "40px";
    // Biggest size at which everything fits: large type reads better on a phone.
    const rigid = fit.querySelector(".hub,.media"); let k = rigid ? 1 : fit.querySelector(".hero") ? 1.2 : 1.45;
    for (; k > .5; k -= .05) { fit.style.width = 780 / k + "px"; if (fit.offsetHeight * k <= body.clientHeight * .96 && ![fit, ...fit.querySelectorAll("div:not(.tick):not(.ico)")].some((n) => n.scrollWidth > n.clientWidth + 2 && n.clientWidth)) break; }
    if (rigid) fit.style.width = "780px"; fit.style.transform = `translate(-50%,-50%) scale(${k})`;
    return { s, back, front, draws, card, h2, chip };
  });
  // Stills inside pop-ups (logos) must be decoded before the first screenshot.
  await Promise.all([...document.images].filter((i) => i.getAttribute("src")).map((i) => i.decode()));
})();

const hasMatte = new Set(mattes);
async function drawSpeaker(t, needCut) {
  const f = clamp(Math.floor(t * fps + 1e-4), 0, frames - 1);
  const im = await img(`frames/${pad(f + 1)}.jpg`);
  const v = $("#spk canvas").getContext("2d"); v.drawImage(im, 0, room, 1080, 1920);
  if (room) { // mirror the strip above the head upward and stretch it: it meets the real picture without a seam
    const src = strip * im.height / 1920;
    v.save(); v.beginPath(); v.rect(0, 0, 1080, room); v.clip(); v.translate(0, room); v.scale(1, -1);
    v.drawImage(im, 0, 0, im.width, src, 0, 0, 1080, room);
    v.filter = "blur(5px)"; v.drawImage(im, 0, 0, im.width, src, 0, 0, 1080, room); v.restore();
  }
  const show = needCut && hasMatte.has(f), x = $("#cut canvas").getContext("2d");
  x.globalCompositeOperation = "source-over"; x.clearRect(0, 0, 1080, 1920);
  if (show) { x.drawImage(await img(`mattes/${pad(f + 1)}.png`), 0, room, 1080, 1920); x.globalCompositeOperation = "source-in"; x.drawImage(im, 0, room, 1080, 1920); }
}

const TR = .5; // seconds a layout change takes, centered on the scene start
window.render = async (t) => {
  let i = 0; while (i + 1 < views.length && t >= views[i + 1].s.t0) i++;
  const s = views[i].s, nxt = views[i + 1]?.s, prv = views[i - 1]?.s;
  let p = s.layout === "split" ? 1 : 0;
  if (nxt && nxt.layout !== s.layout && t > nxt.t0 - TR / 2) p = lerp(p, 1 - p, inOut((t - nxt.t0 + TR / 2) / TR));
  else if (prv && prv.layout !== s.layout && t < s.t0 + TR / 2) p = lerp(1 - p, p, inOut((t - s.t0 + TR / 2) / TR));

  // speaker: a slow push-in while full screen, a rounded window while split
  const push = 1 + (s.layout === "full" ? .05 * clamp((t - s.t0) / Math.max(4, s.t1 - s.t0)) : 0);
  const fx = head.cx * (1 - push), fy = (head.top + headH / 2) * (1 - push);
  const r = { x: lerp(0, WIN.x, p), y: lerp(0, WIN.y, p), w: lerp(1080, WIN.w, p), h: lerp(1920, WIN.h, p), rad: lerp(0, 36, p) };
  const k = lerp(push, SPLIT.s, p), ox = lerp(fx, SPLIT.x, p), oy = lerp(fy, SPLIT.y, p);
  for (const id of ["#spk", "#cut"]) { const w = $(id); Object.assign(w.style, { left: r.x + "px", top: r.y + "px", width: r.w + "px", height: r.h + "px", borderRadius: r.rad + "px" }); w.firstChild.style.transform = `translate(${ox}px,${oy}px) scale(${k})`; }

  const cur = views[i], dimming = s.layout === "full" && (s.popups ?? []).some((c) => ["title", "carousel", "comment"].includes(c.type) && t >= c.t - .2 && t < c.tEnd);
  const c0 = (s.popups ?? []).filter((c) => ["title", "carousel", "comment"].includes(c.type));
  const dim = dimming ? Math.max(...c0.map((c) => Math.min(clamp((t - c.t + .2) / .35), clamp((c.tEnd - t) / .25)))) : 0;
  $("#shade").style.opacity = (1 - p) * dim;

  for (const v of views) {
    const on = v === cur || (v.s === nxt && v.card && t > nxt.t0 - TR / 2) || (v.s === prv && v.card && t < s.t0 + TR / 2);
    v.back.style.display = v.front.style.display = on ? "" : "none";
    if (!on) continue;
    if (v.card) {
      const same = (o) => o && o.layout === "split";
      const a = v.s.t0, b = v.s.t1, before = views[views.indexOf(v) - 1]?.s, after = views[views.indexOf(v) + 1]?.s;
      const inn = same(before) ? 1 : inOut((t - a + TR / 2) / TR), outt = !after || same(after) ? 1 : 1 - inOut((t - b + TR / 2) / TR);
      if (same(before) && t < a || same(after) && t >= b) { v.front.style.display = "none"; continue; }
      const q = Math.min(inn, outt); v.card.style.opacity = clamp(q * 1.6); v.card.style.transform = `translateY(${(1 - q) * -120}px) scale(${lerp(.92, 1, q)})`;
      const e = same(before) ? (t - a) / .35 : 1; v.h2.style.opacity = clamp(e * 2); v.h2.style.transform = `translateY(${(1 - out(e)) * 26}px)`;
      if (v.chip) { v.chip.style.opacity = clamp(e * 2); v.chip.style.transform = "translateX(-50%)"; }
      const step = v.s.step ?? Math.max(0, ...plan.scenes.filter((x) => x.t0 <= v.s.t0).map((x) => x.step ?? 0));
      v.card.querySelectorAll(".steps i").forEach((x, n) => { x.style.transform = `scaleX(${n + 1 < step ? 1 : n + 1 === step ? (v.s.step ? inOut((t - a) / .5) : 1) : 0})`; });
    }
    for (const d of v.draws) await d(t);
  }

  // captions: words already spoken are bright, upcoming words are dim
  const cap = $("#caption"), g = captions.find((c) => t >= c.start - .05 && t < c.end);
  cap.innerHTML = g ? "<div>" + g.words.map((w) => `<span style="opacity:${t >= w.start - .05 ? 1 : .45}">${esc(w.text)}</span>`).join(" ") + "</div>" : "";
  cap.className = p < .5 ? "over" : "";
  cap.style.opacity = clamp(Math.abs(2 * p - 1) * 2 - 1);
  cap.style.top = lerp(plan.captionY ?? 1530, CARD.y + CARD.h + 30, p) + "px";
  await drawSpeaker(t, p < .6);
};
