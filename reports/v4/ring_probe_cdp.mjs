// Ring interaction probe over headless Chrome CDP.
// Requires Vite at 127.0.0.1:5173, backend at 127.0.0.1:8000 and Chrome CDP at 9222.
//
//   node reports/v4/ring_probe_cdp.mjs --tag v4
//
// Measures what a click on a ring segment costs: how long until the ring stops
// moving, how many frames were drawn while it moved, and the longest gap
// between two frames. Also checks that a burst of clicks on four different
// segments ends on the last one clicked.
//
// Real mouse events are dispatched through Input.dispatchMouseEvent at a point
// found by hit-testing the segment itself, so the probe clicks what a user
// would click. The point is looked up again before every click, because the
// ring turns and slides: the segment a user aims at is where it is now, not
// where it was when the page loaded.
import fs from 'node:fs'
import path from 'node:path'

const args = Object.fromEntries(process.argv.slice(2).map((a, i, all) => (a.startsWith('--') ? [a.slice(2), all[i + 1]] : null)).filter(Boolean))
const tag = args.tag ?? 'run'
const outFile = args.out ?? `reports/v4/evidence/${tag}_ring.json`
const base = args.base ?? 'http://127.0.0.1:5173'
const sliceSelector = args.slice ?? '.ring-hit'

const pages = await (await fetch('http://127.0.0.1:9222/json/list')).json()
const page = pages.find((p) => p.type === 'page')
const ws = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject })
let id = 1
const pending = new Map()
const exceptions = []
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id && pending.has(msg.id)) {
    const p = pending.get(msg.id)
    pending.delete(msg.id)
    msg.error ? p.reject(new Error(JSON.stringify(msg.error))) : p.resolve(msg.result)
  } else if (msg.method === 'Runtime.exceptionThrown') exceptions.push(msg.params.exceptionDetails?.text ?? 'exception')
}
function send(method, params = {}) { return new Promise((resolve, reject) => { const i = id++; pending.set(i, { resolve, reject }); ws.send(JSON.stringify({ id: i, method, params })) }) }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
async function ev(expression) { const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails)); return r.result.value }

await send('Page.enable'); await send('Runtime.enable')
/* A headless page can report visibilityState "hidden". In that state CSS
   transitions do not advance and computed style jumps straight to the end
   value, so anything timed from a transition would be fiction. Focus
   emulation makes the page visible; the check below refuses to measure
   without it. */
await send('Emulation.setFocusEmulationEnabled', { enabled: true })
await send('Page.bringToFront')
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false })
await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'no-preference' }] })

/* A point inside segment i that really hits it: the segment's whole box is
   scanned with the browser's own hit testing, and the hit point nearest the
   middle of everything that hits is used. The middle of a curved band can
   fall outside the band, hence the nearest point rather than the average. */
const HIT = `(function (i, selector) {
  var el = document.querySelectorAll(selector)[i];
  if (!el) return null;
  var b = el.getBoundingClientRect();
  var pts = [];
  for (var y = b.top + 2; y <= b.bottom - 2; y += 4) {
    for (var x = b.left + 2; x <= b.right - 2; x += 4) {
      if (document.elementFromPoint(x, y) === el) pts.push([x, y]);
    }
  }
  if (!pts.length) return null;
  var cx = 0, cy = 0;
  pts.forEach(function (p) { cx += p[0]; cy += p[1]; });
  cx /= pts.length; cy /= pts.length;
  var best = pts[0], bestD = Infinity;
  pts.forEach(function (p) { var d = (p[0] - cx) * (p[0] - cx) + (p[1] - cy) * (p[1] - cy); if (d < bestD) { bestD = d; best = p; } });
  return { x: Math.round(best[0]), y: Math.round(best[1]), name: el.getAttribute('aria-label') || el.getAttribute('data-segment') || String(i), samples: pts.length };
})`

/* what is under a point, by the same hit testing the browser uses */
const UNDER = `(function (x, y, selector) {
  var el = document.elementFromPoint(x, y);
  if (!el) return -1;
  var all = Array.from(document.querySelectorAll(selector));
  var i = all.indexOf(el);
  return i < 0 ? -1 : i;
})`

/* installed before the click: counts frames and watches the ring's motion for
   the moment it stops changing. The paths never change, so the signature is
   the computed transforms: the slide on the ring, the turn on the drawing, the
   emphasis on each segment. */
const WATCH = `(function () {
  window.__ring = { frames: 0, gaps: [], last: 0, settledAt: null, changed: 0, started: performance.now() };
  var ring = document.querySelector('.ring');
  var turn = document.querySelector('.ring-turn');
  var segments = Array.from(document.querySelectorAll('.ring-segment'));
  var sig = function () {
    return [getComputedStyle(ring).transform, getComputedStyle(turn).transform]
      .concat(segments.map(function (s) { return getComputedStyle(s).transform; }))
      .join('|');
  };
  var previous = sig();
  var tick = function (now) {
    var r = window.__ring;
    r.frames += 1;
    if (r.last) r.gaps.push(now - r.last);
    r.last = now;
    var now_sig = sig();
    if (now_sig !== previous) { previous = now_sig; r.changed += 1; r.settledAt = null; } else if (r.settledAt === null && r.changed > 0) { r.settledAt = Math.round((now - r.started) * 10) / 10; }
    if (now - r.started < 1600) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
})()`

async function clickAt(point) {
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: point.x, y: point.y, button: 'none', buttons: 0 })
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: point.x, y: point.y, button: 'left', buttons: 1, clickCount: 1 })
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: point.x, y: point.y, button: 'left', buttons: 0, clickCount: 1 })
}
const state = async () => JSON.parse(await ev(`JSON.stringify({ picked: Array.from(document.querySelectorAll(${JSON.stringify(sliceSelector)})).findIndex((el) => el.getAttribute('aria-pressed') === 'true' || el.getAttribute('data-picked') === 'true'), count: document.querySelectorAll(${JSON.stringify(sliceSelector)}).length })`))
const hit = async (i) => ev(`${HIT}(${i}, ${JSON.stringify(sliceSelector)})`)

await send('Page.navigate', { url: 'about:blank' }); await sleep(300)
await send('Page.navigate', { url: `${base}/#/dashboard` })
for (let k = 0; k < 120; k++) { await sleep(150); if ((await ev(`document.querySelectorAll(${JSON.stringify(sliceSelector)}).length`)) > 0) break }
await sleep(1200) /* let the entrance animation finish */
const visibility = await ev('document.visibilityState')
if (visibility !== 'visible') throw new Error(`page is ${visibility}: CSS transitions do not advance, timings would be fiction`)

const count = (await state()).count
const picks = []
for (let i = 0; i < count; i++) {
  const point = await hit(i)
  if (!point) { picks.push({ index: i, error: 'no hit point' }); continue }
  await ev(WATCH)
  const t0 = Date.now()
  await clickAt(point)
  await sleep(1700)
  const ring = JSON.parse(await ev('JSON.stringify(window.__ring)'))
  const after = await state()
  const gaps = ring.gaps.slice().sort((a, b) => a - b)
  picks.push({
    index: i, name: point.name, pickedAfter: after.picked,
    settleMs: ring.settledAt, frames: ring.frames, geometryChanges: ring.changed,
    avgFps: ring.gaps.length ? Math.round((ring.gaps.length / (ring.gaps.reduce((a, b) => a + b, 0) / 1000)) * 10) / 10 : null,
    worstGapMs: gaps.length ? Math.round(gaps[gaps.length - 1] * 10) / 10 : null,
    p95GapMs: gaps.length ? Math.round(gaps[Math.floor(gaps.length * 0.95)] * 10) / 10 : null,
    driverMs: Date.now() - t0,
  })
  console.log('pick', i, point.name, '→ picked', after.picked, 'settle', ring.settledAt, 'ms', 'frames', ring.frames, 'worst gap', picks.at(-1).worstGapMs, 'ms')
  /* reset by clicking the same segment again, so every pick starts from the
     default state. The ring has turned, so the segment is looked up again. */
  const back = await hit(i)
  if (back) await clickAt(back)
  await sleep(900)
  const reset = await state()
  if (reset.picked !== -1) picks.at(-1).resetFailed = reset.picked
}

/* a burst on four different segments, 110 ms apart: the ring must end on the
   last one clicked. Each point is looked up at the moment of its click, the
   way a person aims at what is on screen. */
const burst = []
await ev(WATCH)
let lastUnder = -1
for (let i = 0; i < count; i++) {
  const p = await hit(i)
  if (!p) continue
  lastUnder = await ev(`${UNDER}(${p.x}, ${p.y}, ${JSON.stringify(sliceSelector)})`)
  await clickAt(p)
  burst.push({ ...p, intended: i, under: lastUnder })
  await sleep(110)
}
await sleep(1700)
const burstState = await state()
const burstRing = JSON.parse(await ev('JSON.stringify(window.__ring)'))
const burstGaps = burstRing.gaps.slice().sort((a, b) => a - b)
const burstResult = {
  order: burst.map((p) => p.name), intended: burst.map((p) => p.intended), under: burst.map((p) => p.under),
  picked: burstState.picked, expected: count - 1,
  ok: burstState.picked === count - 1,
  settleMs: burstRing.settledAt, frames: burstRing.frames,
  worstGapMs: burstGaps.length ? Math.round(burstGaps[burstGaps.length - 1] * 10) / 10 : null,
}
console.log('burst', JSON.stringify(burstResult))

const summary = { tag, sliceSelector, segmentCount: count, picks, burst: burstResult, exceptions }
fs.mkdirSync(path.dirname(outFile), { recursive: true })
fs.writeFileSync(outFile, `${JSON.stringify(summary, null, 1)}\n`)
console.log('EXCEPTIONS', JSON.stringify(exceptions)); console.log('OUT', outFile)
ws.close()
